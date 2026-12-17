"""Huấn luyện v4: ConvNeXt-Tiny ảnh lớn hơn, học thêm kiểu ảnh người dùng tự chụp bằng điện thoại.

Khác train_v3.py:
- Khởi đầu từ trọng số ImageNet-22k (tệp chính thức của Meta, tải riêng, xem research/README.md).
- Ảnh vào lớn hơn (mặc định 320), thêm MixUp/CutMix và stochastic depth 0,2 để bớt học thuộc.
- Thêm ảnh giả lập tự chụp: chụp xa, nền lộn xộn, ánh sáng vàng/tối, mờ, nén (phone_augment.py).
- Chọn lượt tốt nhất theo trung bình macro-F1 của validation gốc và validation giả lập tự chụp.
- Chạy tiếp được nếu bị dừng giữa chừng (last.pt); chạy lại đúng lệnh cũ là đủ.

KHÔNG đọc tập test.
Chạy: python legacy/train_v4.py --manifest artifacts/data/folder-audit-v1/manifest.csv --out artifacts/v4/run
"""

import argparse
import copy
import hashlib
import json
import math
import os
import random
import time
from pathlib import Path

from torch.utils.data import Dataset

from train_v3 import build_cache  # cũng thêm research/ vào sys.path

from architectures import MEAN, STD, meta_to_torchvision
from phone_augment import CONDITIONS, PhoneAugment, mix, phone_view


class TrainImages(Dataset):
    def __init__(self, paths, targets, size):
        from torchvision import transforms as T

        self.paths, self.targets, self.phone = paths, targets, PhoneAugment()
        self.crop = T.RandomResizedCrop(size, scale=(0.4, 1.0), ratio=(0.75, 1.33))
        self.whole = T.Resize((size, size))
        self.rest = T.Compose([
            T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.RandomRotation(25),
            T.ColorJitter(brightness=0.2, contrast=0.25, saturation=0.2, hue=0.03),
            T.ToTensor(), T.Normalize(MEAN, STD), T.RandomErasing(p=0.2, scale=(0.02, 0.1)),
        ])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image

        with Image.open(self.paths[i]) as source:
            image, zoomed = self.phone(source.convert("RGB"))
        return self.rest((self.whole if zoomed else self.crop)(image)), self.targets[i]


class ValidationImages(Dataset):
    """phone=True: mỗi ảnh nhận một kiểu tự chụp cố định theo thứ tự."""

    def __init__(self, paths, targets, size, phone):
        from torchvision import transforms as T

        self.paths, self.targets, self.phone = paths, targets, phone
        self.transform = T.Compose([T.Resize((size, size)), T.ToTensor(), T.Normalize(MEAN, STD)])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image

        with Image.open(self.paths[i]) as source:
            image = source.convert("RGB")
        if self.phone:
            image = phone_view(image, CONDITIONS[i % len(CONDITIONS)])
        return self.transform(image), self.targets[i]


def build_pretrained(weights, classes, drop_path):
    import torch
    from torchvision import models

    model = models.convnext_tiny(weights=None, stochastic_depth_prob=drop_path)
    state = torch.load(weights, map_location="cpu", weights_only=True)["model"]
    model.load_state_dict(meta_to_torchvision(state), strict=True)
    model.classifier[2] = torch.nn.Linear(model.classifier[2].in_features, classes)
    return model


def main(args):
    import numpy as np
    import pandas as pd
    import torch
    from sklearn.metrics import balanced_accuracy_score, f1_score
    from torch import nn
    from torch.utils.data import DataLoader

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.backends.cudnn.benchmark = True
    if not torch.cuda.is_available():
        raise SystemExit("Không thấy GPU. Chạy scripts\\archive\\train-gpu.cmd một lần để cài PyTorch bản CUDA.")
    device = torch.device("cuda")

    manifest = Path(args.manifest).resolve()
    frame = pd.read_csv(manifest)
    group = frame.group_by.iloc[0]
    if frame.groupby(group).split.nunique().max() > 1 or frame.groupby("sha256").split.nunique().max() > 1:
        raise ValueError("Phát hiện rò rỉ dữ liệu giữa các tập.")
    labels = sorted(frame.dx.unique().tolist())
    index = {label: i for i, label in enumerate(labels)}
    manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    out = Path(args.out).resolve()
    if (out / "done.txt").exists():
        raise FileExistsError("Lần chạy này đã xong; dùng --out khác để giữ lại kết quả cũ.")
    out.mkdir(parents=True, exist_ok=True)
    gpu = torch.cuda.get_device_name(0)
    print(f"Thiết bị: {gpu} | ConvNeXt-Tiny 22k | Cỡ ảnh: {args.size} | Số nhóm: {len(labels)}", flush=True)

    used = frame[frame.split.isin(["train", "validation"])].reset_index(drop=True)
    short = round(args.size * 1.25)
    used["cached"] = build_cache(used, Path(args.cache).resolve() / f"short{short}", short)
    train, valid = used[used.split == "train"], used[used.split == "validation"]

    def loader(data, batch, training=False):
        return DataLoader(data, batch_size=batch, shuffle=training, num_workers=args.workers, pin_memory=True,
                          persistent_workers=training and args.workers > 0, drop_last=training)

    def ids(part):
        return [index[d] for d in part.dx]

    train_loader = loader(TrainImages(train.cached.tolist(), ids(train), args.size), args.batch_size, True)
    checks = {
        name: loader(ValidationImages(valid.cached.tolist(), ids(valid), args.size, phone), 32)
        for name, phone in (("clean", False), ("phone", True))
    }

    model = build_pretrained(args.weights, len(labels), args.drop_path).to(device).to(memory_format=torch.channels_last)
    ema = copy.deepcopy(model).eval()
    for p in ema.parameters():
        p.requires_grad_(False)

    counts = train.dx.value_counts()
    weights = torch.tensor([1 / math.sqrt(counts[label]) for label in labels], dtype=torch.float32)
    criterion = nn.CrossEntropyLoss(weight=(weights / weights.mean()).to(device), label_smoothing=0.1)
    head = list(model.classifier.parameters())
    head_ids = {id(p) for p in head}
    optimizer = torch.optim.AdamW(
        [{"params": [p for p in model.parameters() if id(p) not in head_ids], "lr": args.learning_rate},
         {"params": head, "lr": args.learning_rate * 5}],
        weight_decay=0.05,
    )
    per_epoch = len(train_loader) // args.accum
    steps = args.epochs * per_epoch

    def lr_factor(step):
        if step < per_epoch:
            return (step + 1) / per_epoch
        progress = (step - per_epoch) / max(1, steps - per_epoch)
        return 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    scaler = torch.amp.GradScaler("cuda")

    @torch.no_grad()
    def update_ema(step):
        decay = min(args.ema, (1 + step) / (10 + step))
        for e, m in zip(ema.state_dict().values(), model.state_dict().values()):
            e.mul_(decay).add_(m.detach(), alpha=1 - decay)

    def evaluate(data):
        targets, predictions, top3 = [], [], 0
        with torch.inference_mode(), torch.autocast("cuda"):
            for x, y in data:
                logits = ema(x.to(device, non_blocking=True).to(memory_format=torch.channels_last)).float().cpu()
                predictions.extend(logits.argmax(1).tolist())
                targets.extend(y.tolist())
                top3 += (logits.topk(3, dim=1).indices == y[:, None]).any(1).sum().item()
        return {
            "macro_f1": float(f1_score(targets, predictions, average="macro", zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(targets, predictions)),
            "accuracy": float((np.array(targets) == np.array(predictions)).mean()),
            "top3_accuracy": top3 / len(targets),
        }

    best, best_epoch, logs, step, first = -1.0, 0, [], 0, 1
    last = out / "last.pt"
    if last.exists():
        state = torch.load(last, map_location="cpu", weights_only=True)
        if state["manifest_sha256"] != manifest_hash or state["settings"] != json.dumps(vars(args), sort_keys=True):
            raise ValueError("last.pt thuộc lần chạy có thiết lập khác; dùng --out khác.")
        model.load_state_dict(state["model"])
        ema.load_state_dict(state["ema"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        best, best_epoch, step, first = state["best"], state["best_epoch"], state["step"], state["epoch"] + 1
        logs = json.loads((out / "training.json").read_text(encoding="utf-8"))["epochs"][: first - 1]
        torch.manual_seed(args.seed + first)
        random.seed(args.seed + first)
        print(f"Chạy tiếp từ lượt {first}.", flush=True)

    def save(value, name):
        # Ghi tệp tạm rồi đổi tên để mất điện giữa chừng không làm hỏng bản đang có.
        torch.save(value, out / (name + ".tmp"))
        os.replace(out / (name + ".tmp"), out / name)

    for epoch in range(first, args.epochs + 1):
        if epoch - 1 - best_epoch >= args.patience and best_epoch:
            break
        model.train()
        total, seen, started = 0.0, 0, time.monotonic()
        optimizer.zero_grad(set_to_none=True)
        for batch, (x, y) in enumerate(train_loader, 1):
            x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            x, ya, yb, lam = mix(x, y.to(device, non_blocking=True))
            with torch.autocast("cuda"):
                logits = model(x)
                loss = lam * criterion(logits, ya) + (1 - lam) * criterion(logits, yb)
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
                print(f"  {epoch}/{args.epochs}: lô {batch}/{len(train_loader)}, {time.monotonic() - started:.0f}s,"
                      f" VRAM {torch.cuda.max_memory_allocated() / 2**30:.2f} GB", flush=True)
            if args.limit_batches and batch >= args.limit_batches:
                break
        metrics = {name: evaluate(data) for name, data in checks.items()}
        score = (metrics["clean"]["macro_f1"] + metrics["phone"]["macro_f1"]) / 2
        logs.append({"epoch": epoch, "train_loss": total / seen, "selection_score": score, "validation_ema": metrics})
        improved = score > best
        if improved:
            best, best_epoch = score, epoch
            save({
                "state_dict": {k: (v.half() if v.is_floating_point() else v).contiguous().cpu()
                               for k, v in ema.state_dict().items()},
                "labels": labels, "manifest_sha256": manifest_hash, "architecture": "convnext_tiny",
                "input_size": args.size, "epoch": epoch,
            }, "best.pt")
        c, f = metrics["clean"], metrics["phone"]
        print(f"Lượt {epoch}: loss {total / seen:.3f} | gốc: đúng {c['accuracy']:.1%}, top-3 {c['top3_accuracy']:.1%},"
              f" F1 {c['macro_f1']:.3f} | tự chụp: đúng {f['accuracy']:.1%}, F1 {f['macro_f1']:.3f}"
              f"{'  <- tốt nhất' if improved else ''} | {time.monotonic() - started:.0f}s", flush=True)
        (out / "training.json").write_text(json.dumps({
            "script": "train_v4.py", "device": gpu, "torch_version": torch.__version__,
            "architecture": "convnext_tiny", "pretrained": Path(args.weights).name,
            "pretrained_sha256": hashlib.sha256(Path(args.weights).read_bytes()).hexdigest(),
            "input_size": args.size, "frozen_backbone": False, "ema": args.ema, "manifest_sha256": manifest_hash,
            "settings": vars(args), "selection": "trung bình macro-F1 của validation gốc và validation giả lập tự chụp",
            "best_epoch": best_epoch, "best_selection_score": best, "epochs": logs,
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        save({"model": model.state_dict(), "ema": ema.state_dict(), "optimizer": optimizer.state_dict(),
              "scheduler": scheduler.state_dict(), "scaler": scaler.state_dict(), "best": best,
              "best_epoch": best_epoch, "step": step, "epoch": epoch, "manifest_sha256": manifest_hash,
              "settings": json.dumps(vars(args), sort_keys=True)}, "last.pt")
    (out / "done.txt").write_text(f"best_epoch={best_epoch} score={best:.4f}\n", encoding="utf-8")
    print(f"XONG. Tốt nhất ở lượt {best_epoch}, điểm {best:.3f}.", flush=True)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--weights", default=str(here / "cache" / "weights" / "convnext_tiny_22k_1k_224.pth"))
    parser.add_argument("--size", type=int, default=320, choices=(224, 256, 288, 320))
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--patience", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--accum", type=int, default=2)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--drop-path", type=float, default=0.2)
    parser.add_argument("--ema", type=float, default=0.998)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--cache", default=str(here / "cache"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit-batches", type=int, default=0, help="Chỉ để chạy thử")
    main(parser.parse_args())
