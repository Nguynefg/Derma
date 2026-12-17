"""Huấn luyện mô hình ảnh da mạnh hơn ResNet-18 (mặc định ConvNeXt-Tiny) trên GPU 4 GB.

Khác train_v2.py:
- Chọn kiến trúc: --arch convnext_tiny | efficientnet_b0 | efficientnet_b2 | resnet18.
- Chọn cỡ ảnh: --size 224 | 256 | 288 | 320.
- Cộng dồn gradient (--accum) để lô hiệu dụng lớn mà vẫn vừa 4 GB VRAM.
- Trung bình trượt trọng số (EMA): mô hình lưu ra ổn định hơn, thường thêm khoảng 1%.
- Lần đầu tạo bản ảnh thu nhỏ trong research/cache để đọc ảnh nhanh hơn nhiều ở các lượt sau.

Chỉ chọn mô hình theo validation, KHÔNG đọc tập test. package_model.py đánh giá test trên ảnh gốc
với đúng tiền xử lý của web: Resize((size, size)) + chuẩn hóa ImageNet.

Chạy: python legacy/train_v3.py --manifest artifacts/data/folder-audit-v1/manifest.csv --out artifacts/v3/run
"""

import argparse
import copy
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # các mô-đun dùng chung ở research/

from torch.utils.data import Dataset


class CachedImages(Dataset):
    """Đọc ảnh từ bản thu nhỏ trong cache (đã tạo sẵn), trả về (tensor, chỉ số nhãn)."""

    def __init__(self, paths, targets, transform):
        self.paths, self.targets, self.transform = paths, targets, transform

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        from PIL import Image

        with Image.open(self.paths[index]) as image:
            return self.transform(image.convert("RGB")), self.targets[index]


def build_cache(frame, cache_dir, short_side):
    """Lưu mỗi ảnh một bản JPEG cạnh ngắn = short_side, đặt tên theo sha256. Bỏ qua ảnh đã có."""
    from PIL import Image, ImageOps

    cache_dir.mkdir(parents=True, exist_ok=True)
    paths, todo = [], 0
    for row in frame.itertuples():
        target = cache_dir / f"{row.sha256}.jpg"
        paths.append(str(target))
        if target.exists():
            continue
        todo += 1
        with Image.open(row.path) as image:
            image = ImageOps.exif_transpose(image)
            if "A" in image.getbands() or "transparency" in image.info:
                rgba = image.convert("RGBA")
                image = Image.alpha_composite(Image.new("RGBA", rgba.size, (127, 127, 127, 255)), rgba)
            image = image.convert("RGB")
            scale = short_side / min(image.size)
            if scale < 1:
                image = image.resize(
                    (max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.BICUBIC
                )
            image.save(target, "JPEG", quality=93)
        if todo % 1000 == 0:
            print(f"  Đã thu nhỏ {todo} ảnh...", flush=True)
    if todo:
        print(f"  Thu nhỏ xong {todo} ảnh mới vào {cache_dir}", flush=True)
    return paths


def main(args):
    import numpy as np
    import pandas as pd
    import torch
    from sklearn.metrics import balanced_accuracy_score, f1_score
    from torch import nn
    from torch.utils.data import DataLoader
    from torchvision import transforms

    from architectures import INPUT_SIZES, SUPPORTED, build_model, head_parameters

    if args.arch not in SUPPORTED or args.size not in INPUT_SIZES:
        raise SystemExit(f"--arch phải thuộc {SUPPORTED}, --size thuộc {INPUT_SIZES}")
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.backends.cudnn.benchmark = True

    manifest = Path(args.manifest).resolve()
    frame = pd.read_csv(manifest)
    if not {"path", "dx", "split", "group_by", "sha256"} <= set(frame.columns):
        raise ValueError("Manifest thiếu cột; tạo lại bằng prepare_folders.py / prepare_split.py.")
    group = frame.group_by.iloc[0]
    if frame.groupby(group).split.nunique().max() > 1 or frame.groupby("sha256").split.nunique().max() > 1:
        raise ValueError("Phát hiện rò rỉ dữ liệu giữa các tập.")
    labels = sorted(frame.dx.unique().tolist())
    index = {label: i for i, label in enumerate(labels)}
    manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    out = Path(args.out).resolve()
    if (out / "best.pt").exists():
        raise FileExistsError("Thư mục đã có best.pt; dùng --out khác để giữ lại kết quả cũ.")
    out.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type != "cuda" and not args.allow_cpu:
        raise SystemExit("Không thấy GPU. Chạy scripts\\archive\\train-gpu.cmd một lần để cài PyTorch bản CUDA.")
    use_amp = device.type == "cuda"
    gpu = torch.cuda.get_device_name(0) if use_amp else "CPU"
    print(f"Thiết bị: {gpu} | Kiến trúc: {args.arch} | Cỡ ảnh: {args.size} | Số nhóm: {len(labels)}", flush=True)

    # Chỉ train và validation dùng cache; tập test không bị đọc ở đây.
    used = frame[frame.split.isin(["train", "validation"])].reset_index(drop=True)
    cache_dir = Path(args.cache).resolve() / f"short{round(args.size * 1.25)}"
    print("Chuẩn bị ảnh thu nhỏ (lần đầu mất vài phút, các lần sau bỏ qua)...", flush=True)
    used["cached"] = build_cache(used, cache_dir, round(args.size * 1.25))

    mean, std = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
    size = args.size
    eval_transform = transforms.Compose(
        [transforms.Resize((size, size)), transforms.ToTensor(), transforms.Normalize(mean, std)]
    )
    train_transform = transforms.Compose(
        [
            transforms.RandomResizedCrop(size, scale=(0.4, 1.0), ratio=(0.75, 1.33)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomVerticalFlip(),
            transforms.RandomRotation(25),
            transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2, hue=0.03),
            transforms.ToTensor(),
            transforms.Normalize(mean, std),
            transforms.RandomErasing(p=0.25, scale=(0.02, 0.12)),
        ]
    )

    def loader(split, training=False):
        part = used[used.split == split]
        return DataLoader(
            CachedImages(part.cached.tolist(), [index[d] for d in part.dx], train_transform if training else eval_transform),
            batch_size=args.batch_size,
            shuffle=training,
            num_workers=args.workers,
            pin_memory=use_amp,
            persistent_workers=args.workers > 0,
            drop_last=training,
        )

    train_loader, validation_loader = loader("train", True), loader("validation")

    # Tải trọng số ImageNet (lần đầu); mạng chập chờn thì thử lại vài lần thay vì dừng hẳn.
    for attempt in range(1, 7):
        try:
            model = build_model(args.arch, len(labels), pretrained=True)
            break
        except OSError as error:  # URLError, ConnectionResetError... đều là OSError
            if attempt == 6:
                raise SystemExit(
                    f"Không tải được trọng số {args.arch} sau 6 lần ({error}). Kiểm tra mạng rồi chạy lại;"
                    " ảnh thu nhỏ đã có sẵn nên lần sau vào train ngay."
                )
            print(f"  Tải trọng số lỗi ({error}); thử lại lần {attempt + 1}/6 sau {10 * attempt}s...", flush=True)
            time.sleep(10 * attempt)
    model = model.to(device).to(memory_format=torch.channels_last)
    ema = copy.deepcopy(model).eval()
    for p in ema.parameters():
        p.requires_grad_(False)

    counts = used[used.split == "train"].dx.value_counts()
    weights = torch.tensor([1 / math.sqrt(counts[label]) for label in labels], dtype=torch.float32)
    criterion = nn.CrossEntropyLoss(weight=(weights / weights.mean()).to(device), label_smoothing=0.1)

    head = head_parameters(model, args.arch)
    head_ids = {id(p) for p in head}
    body = [p for p in model.parameters() if id(p) not in head_ids]
    optimizer = torch.optim.AdamW(
        [{"params": body, "lr": args.learning_rate}, {"params": head, "lr": args.learning_rate * 5}],
        weight_decay=0.05,
    )
    updates_per_epoch = len(train_loader) // args.accum
    steps = args.epochs * updates_per_epoch
    warmup = updates_per_epoch

    def lr_factor(step):
        if step < warmup:
            return (step + 1) / warmup
        progress = (step - warmup) / max(1, steps - warmup)
        return 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    @torch.no_grad()
    def update_ema(step):
        # Hệ số tăng dần lúc đầu để EMA không bị kéo về trọng số khởi tạo.
        decay = min(args.ema, (1 + step) / (10 + step))
        for e, m in zip(ema.state_dict().values(), model.state_dict().values()):
            if e.dtype.is_floating_point:
                e.mul_(decay).add_(m.detach(), alpha=1 - decay)
            else:
                e.copy_(m)

    def evaluate(net):
        net.eval()
        targets, predictions, top3 = [], [], 0
        with torch.inference_mode(), torch.autocast(device.type, enabled=use_amp):
            for x, y in validation_loader:
                logits = net(x.to(device, non_blocking=True).to(memory_format=torch.channels_last)).float().cpu()
                predictions.extend(logits.argmax(1).tolist())
                targets.extend(y.tolist())
                top3 += (logits.topk(3, dim=1).indices == y[:, None]).any(1).sum().item()
        t, p = np.array(targets), np.array(predictions)
        return {
            "macro_f1": float(f1_score(targets, predictions, average="macro", zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(targets, predictions)),
            "accuracy": float((t == p).mean()),
            "top3_accuracy": top3 / len(targets),
        }

    best, best_epoch, logs, step = -1.0, 0, [], 0
    started_all = time.monotonic()
    for epoch in range(1, args.epochs + 1):
        model.train()
        total, seen, started = 0.0, 0, time.monotonic()
        optimizer.zero_grad(set_to_none=True)
        for batch, (x, y) in enumerate(train_loader, 1):
            x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            y = y.to(device, non_blocking=True)
            with torch.autocast(device.type, enabled=use_amp):
                loss = criterion(model(x), y)
            scaler.scale(loss / args.accum).backward()
            if batch % args.accum == 0:
                scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                scheduler.step()
                update_ema(step)
                step += 1
            total += loss.item() * len(y)
            seen += len(y)
            if batch % 100 == 0:
                print(f"  Lượt {epoch}/{args.epochs}: lô {batch}/{len(train_loader)}, {time.monotonic() - started:.0f}s", flush=True)
        metrics = evaluate(ema)
        logs.append({"epoch": epoch, "train_loss": total / seen, "validation_ema": metrics})
        improved = metrics["macro_f1"] > best
        if improved:
            best, best_epoch = metrics["macro_f1"], epoch
            torch.save(
                {
                    # Lưu nửa độ chính xác (float16): tệp nhỏ một nửa (ConvNeXt-Tiny ~56 MB thay vì 111 MB),
                    # độ chính xác gần như không đổi; package_model.py đánh giá đúng trên tệp này.
                    "state_dict": {
                        k: (v.half() if v.is_floating_point() else v).contiguous() for k, v in ema.state_dict().items()
                    },
                    "labels": labels,
                    "manifest_sha256": manifest_hash,
                    "architecture": args.arch,
                    "input_size": size,
                    "epoch": epoch,
                },
                out / "best.pt",
            )
        print(
            f"Lượt {epoch}: loss {total / seen:.3f} | validation: đúng {metrics['accuracy']:.1%},"
            f" top-3 {metrics['top3_accuracy']:.1%}, macro-F1 {metrics['macro_f1']:.3f}"
            f"{'  <- tốt nhất, đã lưu' if improved else ''} | {time.monotonic() - started:.0f}s",
            flush=True,
        )
        (out / "training.json").write_text(
            json.dumps(
                {
                    "script": "train_v3.py",
                    "device": gpu,
                    "torch_version": torch.__version__,
                    "architecture": args.arch,
                    "input_size": size,
                    "frozen_backbone": False,
                    "ema": args.ema,
                    "manifest_sha256": manifest_hash,
                    "settings": vars(args),
                    "best_epoch": best_epoch,
                    "best_validation_macro_f1": best,
                    "epochs": logs,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        if epoch - best_epoch >= args.patience:
            print(f"Dừng sớm: {args.patience} lượt liền validation không tốt hơn.", flush=True)
            break
    print(f"Xong sau {(time.monotonic() - started_all) / 60:.0f} phút. Tốt nhất ở lượt {best_epoch}, macro-F1 {best:.3f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--arch", default="convnext_tiny")
    parser.add_argument("--size", type=int, default=224)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--patience", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--accum", type=int, default=2, help="Cộng dồn gradient: lô hiệu dụng = batch-size x accum")
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--ema", type=float, default=0.998)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--cache", default=str(Path(__file__).resolve().parent.parent / "cache"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--allow-cpu", action="store_true")
    main(parser.parse_args())
