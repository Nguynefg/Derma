"""Huấn luyện lại toàn bộ ResNet-18 (không khóa mạng) trên GPU để tăng độ chính xác.

So với train_frozen.py / train.py:
- Mở khóa toàn bộ mạng, lớp phân loại học nhanh hơn phần thân (hai mức learning rate).
- Tăng cường ảnh mạnh hơn: cắt ngẫu nhiên rộng, lật, xoay, đổi màu, xóa ô ngẫu nhiên.
- Label smoothing + trọng số lớp (căn bậc hai nghịch đảo tần suất) cho nhóm ít ảnh.
- Khởi động 1 lượt rồi giảm learning rate theo đường cos; dừng sớm khi validation không tiến bộ.
- Dùng GPU với mixed precision (AMP) để nhanh và vừa 4 GB VRAM.

Chỉ chọn mô hình theo tập validation; KHÔNG đọc tập test. Đánh giá test do package_model.py làm.
Tiền xử lý lúc đánh giá giống hệt lúc web chạy: Resize((224, 224)) + chuẩn hóa ImageNet.

Chạy: python train_v2.py --manifest artifacts/folder-audit-v1/manifest.csv --out artifacts/folder-run-v2
"""

# Script cũ, giữ lại để tái lập kết quả v2 (ResNet-18 tinh chỉnh toàn bộ, GPU) (xem research/README.md). Script đang dùng: research/train_v3.py.
# Cho phép `from train import Images` khi tệp nằm trong research/legacy/.
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))


import argparse
import hashlib
import json
import math
import random
import time
from pathlib import Path


def main(args):
    import numpy as np
    import pandas as pd
    import torch
    from sklearn.metrics import balanced_accuracy_score, f1_score
    from torch import nn
    from torch.utils.data import DataLoader
    from torchvision import models, transforms

    from train import Images

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.backends.cudnn.benchmark = True

    manifest = Path(args.manifest).resolve()
    frame = pd.read_csv(manifest)
    required = {"path", "dx", "split", "group_by", "sha256"}
    if not required <= set(frame.columns):
        raise ValueError("Manifest thiếu cột; tạo lại bằng prepare_folders.py / prepare_split.py.")
    group = frame.group_by.iloc[0]
    if (
        frame.groupby(group).split.nunique().max() > 1
        or frame.groupby("sha256").split.nunique().max() > 1
    ):
        raise ValueError("Phát hiện rò rỉ dữ liệu giữa các tập.")
    labels = sorted(frame.dx.unique().tolist())
    manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    out = Path(args.out).resolve()
    if (out / "best.pt").exists():
        raise FileExistsError("Thư mục đã có best.pt; dùng --out khác để giữ lại kết quả cũ.")
    out.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type != "cuda" and not args.allow_cpu:
        raise SystemExit(
            "Không thấy GPU (torch.cuda.is_available() = False). Cài PyTorch bản CUDA trước,"
            " hoặc thêm --allow-cpu nếu chấp nhận chạy rất chậm."
        )
    use_amp = device.type == "cuda"
    print(
        "Thiết bị:",
        torch.cuda.get_device_name(0) if device.type == "cuda" else "CPU",
        "| Số nhóm:",
        len(labels),
        flush=True,
    )

    mean, std = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
    eval_transform = transforms.Compose(
        [transforms.Resize((224, 224)), transforms.ToTensor(), transforms.Normalize(mean, std)]
    )
    train_transform = transforms.Compose(
        [
            transforms.RandomResizedCrop(224, scale=(0.45, 1.0), ratio=(0.75, 1.33)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomVerticalFlip(),
            transforms.RandomRotation(20),
            transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2, hue=0.03),
            transforms.ToTensor(),
            transforms.Normalize(mean, std),
            transforms.RandomErasing(p=0.25, scale=(0.02, 0.12)),
        ]
    )

    def loader(split, training=False):
        return DataLoader(
            Images(frame[frame.split == split], labels, train_transform if training else eval_transform),
            batch_size=args.batch_size,
            shuffle=training,
            num_workers=args.workers,
            pin_memory=device.type == "cuda",
            persistent_workers=args.workers > 0,
            drop_last=training,
        )

    train_loader, validation_loader = loader("train", True), loader("validation")

    model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    model.fc = nn.Sequential(nn.Dropout(0.3), nn.Linear(model.fc.in_features, len(labels)))
    model = model.to(device).to(memory_format=torch.channels_last)

    train_frame = frame[frame.split == "train"]
    counts = train_frame.dx.value_counts()
    weights = torch.tensor([1 / math.sqrt(counts[label]) for label in labels], dtype=torch.float32)
    weights = (weights / weights.mean()).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, label_smoothing=0.1)

    head = list(model.fc.parameters())
    head_ids = {id(p) for p in head}
    body = [p for p in model.parameters() if id(p) not in head_ids]
    optimizer = torch.optim.AdamW(
        [{"params": body, "lr": args.learning_rate}, {"params": head, "lr": args.learning_rate * 5}],
        weight_decay=0.05,
    )
    steps = args.epochs * len(train_loader)
    warmup = len(train_loader)

    def lr_factor(step):
        if step < warmup:
            return (step + 1) / warmup
        progress = (step - warmup) / max(1, steps - warmup)
        return 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    def evaluate():
        model.eval()
        targets, predictions, top3 = [], [], 0
        with torch.inference_mode(), torch.autocast(device.type, enabled=use_amp):
            for x, y in validation_loader:
                logits = model(x.to(device, non_blocking=True).to(memory_format=torch.channels_last)).float().cpu()
                predictions.extend(logits.argmax(1).tolist())
                targets.extend(y.tolist())
                top3 += (logits.topk(3, dim=1).indices == y[:, None]).any(1).sum().item()
        targets_np, predictions_np = np.array(targets), np.array(predictions)
        return {
            "macro_f1": float(f1_score(targets, predictions, average="macro", zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(targets, predictions)),
            "accuracy": float((targets_np == predictions_np).mean()),
            "top3_accuracy": top3 / len(targets),
        }

    best, best_epoch, logs = -1.0, 0, []
    started_all = time.monotonic()
    for epoch in range(1, args.epochs + 1):
        model.train()
        total, seen, started = 0.0, 0, time.monotonic()
        for batch, (x, y) in enumerate(train_loader, 1):
            x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            y = y.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device.type, enabled=use_amp):
                loss = criterion(model(x), y)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            total += loss.item() * len(y)
            seen += len(y)
            if batch % 50 == 0:
                print(
                    f"  Lượt {epoch}/{args.epochs}: lô {batch}/{len(train_loader)},"
                    f" {time.monotonic() - started:.0f}s",
                    flush=True,
                )
        metrics = evaluate()
        logs.append({"epoch": epoch, "train_loss": total / seen, "validation": metrics})
        improved = metrics["macro_f1"] > best
        if improved:
            best, best_epoch = metrics["macro_f1"], epoch
            # Lưu đúng định dạng mà package_model.py và web đọc (state_dict của ResNet-18 chuẩn).
            state = {k: v.float().contiguous() for k, v in model.state_dict().items()}
            state = {("fc." + k.split(".", 2)[2] if k.startswith("fc.1.") else k): v for k, v in state.items()}
            torch.save(
                {
                    "state_dict": state,
                    "labels": labels,
                    "manifest_sha256": manifest_hash,
                    "architecture": "resnet18",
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
                    "script": "train_v2.py",
                    "seed": args.seed,
                    "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
                    "torch_version": torch.__version__,
                    "architecture": "resnet18",
                    "frozen_backbone": False,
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
    minutes = (time.monotonic() - started_all) / 60
    print(f"Xong sau {minutes:.0f} phút. Tốt nhất ở lượt {best_epoch}, validation macro-F1 {best:.3f}.")
    print("Bước tiếp theo: package_model.py đánh giá trên tập test và đóng gói (xem scripts/archive/train-gpu.cmd).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--patience", type=int, default=7)
    parser.add_argument("--batch-size", type=int, default=48)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--workers", type=int, default=2)  # 4 luồng từng làm Windows hết bộ nhớ ảo (lỗi 1455)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--allow-cpu", action="store_true")
    main(parser.parse_args())
