"""Huấn luyện v6: một mạng trả lời hai tầng, nhóm bệnh (23 nhóm + da bình thường) và bệnh cụ thể.

Khác train_v4.py:
- Dữ liệu gộp nhiều nguồn (build_v6.py), gồm ảnh điện thoại thật; lấy mẫu cân bằng để nhóm ít ảnh không bị lấn.
- Lớp cuối có (số nhóm + số bệnh) đầu ra. Ảnh không rõ bệnh cụ thể chỉ tính lỗi ở tầng nhóm.
- Nhãn mềm cho SCIN: bác sĩ phân vân giữa vài bệnh thì nhãn chia theo đúng tỉ lệ đó.
- Giảm độ phân giải ngẫu nhiên cho MỌI ảnh, để mô hình không học mẹo "ảnh mờ là da lành".
- Chọn lượt theo trung bình macro-F1: nhóm trên DermNet, nhóm trên nguồn mới, và bệnh cụ thể.

KHÔNG đọc tập test. Dừng giữa chừng thì chạy lại đúng lệnh cũ để tiếp tục.
Chạy: python train_v6.py --manifest F:/Dowloads/Data-v6/manifest.csv --out artifacts/v6/run --arch convnext_small \
          --weights cache/weights/convnext_small_22k_1k_384.pth
"""

import argparse
import hashlib
import json
import math
import os
import random
import time
from pathlib import Path

from torch.utils.data import Dataset

from architectures import MEAN, STD, meta_to_torchvision
from disease_map import GROUP, disease_of
from phone_augment import PhoneAugment, mix

REAL = ("scin", "dermacon", "skindisnet", "scabies", "bd", "dermoped")  # ảnh chụp thực tế, không phải sách/atlas


def soft_targets(frame, groups, diseases):
    """Ma trận nhãn (n, nhóm + bệnh) và cột cho biết ảnh có nhãn bệnh cụ thể hay không."""
    import numpy as np

    gi, di = {g: i for i, g in enumerate(groups)}, {d: i + len(groups) for i, d in enumerate(diseases)}
    target = np.zeros((len(frame), len(groups) + len(diseases)), "float32")
    for i, r in enumerate(frame.itertuples()):
        weights = {}
        if r.source == "scin":
            for name, w in json.loads(r.extra).get("weights", {}).items():
                if code := disease_of(name):
                    weights[code] = weights.get(code, 0) + w
        weights = weights or {r.disease: 1.0}
        total = sum(weights.values())
        for code, w in weights.items():
            # DermNet có nhãn nhóm riêng (theo thư mục); nguồn khác suy nhóm từ bệnh.
            target[i, gi[r.dx if r.source == "dermnet" else GROUP[code]]] += w / total
            if code in di:
                target[i, di[code]] += w / total
        if target[i, len(groups) :].sum() < 0.5:
            target[i, len(groups) :] = 0
        else:
            target[i, len(groups) :] /= target[i, len(groups) :].sum()
    return target


class Photos(Dataset):
    def __init__(self, paths, size, training, strong=False):
        from torchvision import transforms as T

        self.paths, self.size, self.training = paths, size, training
        # strong (v7): giả ảnh người dùng chụp nhiều hơn, vì v6 học vẹt loại ảnh này sau lượt 13.
        self.phone = PhoneAugment(0.35, 0.45, 0.35) if strong else PhoneAugment(far_p=0.25, light_p=0.3, blur_p=0.2)
        self.crop = T.RandomResizedCrop(size, scale=(0.4, 1.0), ratio=(0.75, 1.33))
        self.whole = T.Resize((size, size))
        self.rest = T.Compose([
            T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.RandomApply([T.RandomRotation(180)], p=0.5),
            T.ColorJitter(brightness=0.2, contrast=0.25, saturation=0.2, hue=0.03),
            T.ToTensor(), T.Normalize(MEAN, STD), T.RandomErasing(p=0.35 if strong else 0.2, scale=(0.02, 0.1)),
        ])
        self.plain = T.Compose([self.whole, T.ToTensor(), T.Normalize(MEAN, STD)])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image

        with Image.open(self.paths[i]) as source:
            if self.training:
                source.draft("RGB", (round(self.size * 1.3),) * 2)
            image = source.convert("RGB")
        if not self.training:
            return self.plain(image), i
        k = self.size * 1.25 / min(image.size)
        if k < 1:
            image = image.resize((round(image.width * k), round(image.height * k)), Image.BILINEAR)
        if random.random() < 0.3:
            k = random.uniform(130, 260) / min(image.size)
            if k < 1:
                image = image.resize((round(image.width * k), round(image.height * k)), Image.BILINEAR)
        image, zoomed = self.phone(image)
        return self.rest((self.whole if zoomed else self.crop)(image)), i


def build(arch, outputs, weights=None, drop_path=0.2, checkpointing=False):
    import torch
    from torch.utils.checkpoint import checkpoint
    from torchvision import models

    net = getattr(models, arch)(weights=None, stochastic_depth_prob=drop_path)
    if weights:
        state = torch.load(weights, map_location="cpu", weights_only=True)["model"]
        net.load_state_dict(meta_to_torchvision(state))
    net.classifier[2] = torch.nn.Linear(net.classifier[2].in_features, outputs)
    if checkpointing:
        for k in (1, 3, 5, 7):
            for block in net.features[k]:
                inner = block.forward
                block.forward = lambda x, f=inner: checkpoint(f, x, use_reentrant=False) if x.requires_grad else f(x)
    return net


def main(args):
    import numpy as np
    import pandas as pd
    import torch
    from sklearn.metrics import f1_score
    from torch import nn
    from torch.nn import functional as F
    from torch.utils.data import DataLoader, WeightedRandomSampler

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.backends.cudnn.benchmark = True
    device = torch.device("cuda")
    manifest = Path(args.manifest)
    manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    frame = pd.read_csv(manifest, dtype=str).fillna("")
    if frame.groupby("group").split.nunique().max() > 1 or frame.sha256.duplicated().any():
        raise ValueError("Phát hiện rò rỉ dữ liệu giữa các tập.")
    groups, diseases = sorted(frame.dx.unique()), sorted(d for d in frame.fine.unique() if d)
    G = len(groups)
    train = frame[frame.split == "train"].reset_index(drop=True)
    valid = frame[frame.split == "validation"].reset_index(drop=True)
    out = Path(args.out).resolve()
    if (out / "done.txt").exists():
        raise FileExistsError("Lần chạy này đã xong; dùng --out khác.")
    out.mkdir(parents=True, exist_ok=True)
    print(f"{torch.cuda.get_device_name(0)} | {args.arch} | {args.size}px | {G} nhóm, {len(diseases)} bệnh | "
          f"train {len(train)}, validation {len(valid)}", flush=True)

    target = torch.from_numpy(soft_targets(train, groups, diseases))
    # Xác suất lấy mẫu ~ 1/căn(số ảnh cùng bệnh); trọng số lỗi ~ 1/căn bậc bốn để không sửa quá tay.
    key = np.where(train.fine != "", train.fine, train.dx)
    count = pd.Series(key).map(pd.Series(key).value_counts()).to_numpy()
    sample_weight = 1 / np.sqrt(count)
    sample_weight[(train.source == "scin").to_numpy()] *= args.user_photo_weight
    if args.epoch_images <= 0:
        args.epoch_images = len(train)
    class_sum = (target * torch.from_numpy(sample_weight).float()[:, None]).sum(0).clamp(min=1e-6)
    weight = class_sum.pow(-0.25)
    weight[:G] /= weight[:G].mean()
    weight[G:] /= weight[G:].mean()
    weight = weight.to(device)

    def part_loss(logits, y, w):
        y = y * 0.9 + 0.1 * y.sum(1, keepdim=True) / y.shape[1]
        return -(y * w * F.log_softmax(logits, 1)).sum(1)

    def criterion(logits, y):
        logits = logits.float()
        loss = part_loss(logits[:, :G], y[:, :G], weight[:G])
        fine = part_loss(logits[:, G:], y[:, G:], weight[G:])
        return loss.mean() + args.fine_weight * fine.sum() / y[:, G:].sum().clamp(min=1)

    train_set = Photos(train.path.tolist(), args.size, True, args.strong_augment)
    valid_loader = DataLoader(Photos(valid.path.tolist(), args.size, False), 24, num_workers=2, pin_memory=True)
    vy = np.array([groups.index(d) for d in valid.dx])
    vd = np.array([diseases.index(d) if d else -1 for d in valid.fine])
    real, user = valid.source.isin(REAL).to_numpy(), (valid.source == "scin").to_numpy()
    dermnet = (valid.source == "dermnet").to_numpy()

    model = build(args.arch, G + len(diseases), args.weights, args.drop_path, args.checkpointing)
    if args.init:  # train nối từ một bản đã xong (trọng số EMA), tốc độ học bắt đầu lại từ --learning-rate
        c = torch.load(args.init, map_location="cpu", weights_only=True)
        assert c["labels"] == groups and c["diseases"] == diseases and c["manifest_sha256"] == manifest_hash
        model.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in c["state_dict"].items()})
    model = model.to(device).to(memory_format=torch.channels_last)
    ema = build(args.arch, G + len(diseases), None, args.drop_path).to(device).to(memory_format=torch.channels_last).eval()
    ema.load_state_dict(model.state_dict())
    for p in ema.parameters():
        p.requires_grad_(False)
    # Tầng gần đầu vào học chậm hơn: kiến thức chung ở đó cần giữ lại.
    stages = [[], [], [], []]
    for name, p in model.named_parameters():
        stage = 4 if name.startswith("classifier") else int(name.split(".")[1]) // 2
        if stage < 4:
            stages[stage].append(p)
    groups_lr = [{"params": ps, "lr": args.learning_rate * 0.6 ** (3 - i)} for i, ps in enumerate(stages)]
    optimizer = torch.optim.AdamW(
        groups_lr + [{"params": list(model.classifier.parameters()), "lr": args.learning_rate * 5}], weight_decay=0.05)
    per_epoch = args.epoch_images // args.batch_size // args.accum
    steps = args.epochs * per_epoch

    def lr_factor(step):
        if step < per_epoch:
            return (step + 1) / per_epoch
        return 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * (step - per_epoch) / max(1, steps - per_epoch)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    scaler = torch.amp.GradScaler("cuda")

    @torch.no_grad()
    def update_ema(step):
        decay = min(args.ema, (1 + step) / (10 + step))
        for e, m in zip(ema.state_dict().values(), model.state_dict().values()):
            e.mul_(decay).add_(m.detach(), alpha=1 - decay)

    def evaluate():
        chunks = []
        with torch.inference_mode(), torch.autocast("cuda"):
            for x, _ in valid_loader:
                chunks.append(ema(x.to(device, non_blocking=True).to(memory_format=torch.channels_last)).float().cpu())
        z = torch.cat(chunks).numpy()
        order, fine = np.argsort(-z[:, :G], 1), np.argsort(-z[:, G:], 1)

        def row(mask):
            return {"n": int(mask.sum()), "accuracy": float((order[mask, 0] == vy[mask]).mean()),
                    "top3": float((order[mask, :3] == vy[mask, None]).any(1).mean()),
                    "macro_f1": float(f1_score(vy[mask], order[mask, 0], average="macro", zero_division=0, labels=np.unique(vy[mask])))}

        has = vd >= 0
        return {"all": row(np.ones(len(vy), bool)), "dermnet": row(dermnet), "real": row(real), "user": row(user),
                "fine": {"n": int(has.sum()), "accuracy": float((fine[has, 0] == vd[has]).mean()),
                         "top3": float((fine[has, :3] == vd[has, None]).any(1).mean()),
                         "macro_f1": float(f1_score(vd[has], fine[has, 0], average="macro", zero_division=0, labels=np.unique(vd[has])))}}

    settings = json.dumps({k: v for k, v in vars(args).items() if k not in ("workers",)}, sort_keys=True)
    best, best_epoch, logs, step, first = -1.0, 0, [], 0, 1
    last = out / "last.pt"
    if last.exists():
        s = torch.load(last, map_location="cpu", weights_only=True)
        if s["manifest_sha256"] != manifest_hash or s["settings"] != settings:
            raise ValueError("last.pt thuộc lần chạy có thiết lập khác; dùng --out khác.")
        model.load_state_dict(s["model"])
        ema.load_state_dict(s["ema"])
        optimizer.load_state_dict(s["optimizer"])
        scheduler.load_state_dict(s["scheduler"])
        scaler.load_state_dict(s["scaler"])
        best, best_epoch, step, first = s["best"], s["best_epoch"], s["step"], s["epoch"] + 1
        logs = json.loads((out / "training.json").read_text(encoding="utf-8"))["epochs"][: first - 1]
        del s
        torch.cuda.empty_cache()
        print(f"Chạy tiếp từ lượt {first}.", flush=True)

    def save(value, name):
        torch.save(value, out / (name + ".tmp"))
        os.replace(out / (name + ".tmp"), out / name)

    for epoch in range(first, args.epochs + 1):
        if best_epoch and epoch - 1 - best_epoch >= args.patience:
            break
        random.seed(args.seed * 1000 + epoch)
        torch.manual_seed(args.seed * 1000 + epoch)
        sampler = WeightedRandomSampler(torch.from_numpy(sample_weight), args.epoch_images, replacement=True)
        loader = DataLoader(train_set, args.batch_size, sampler=sampler, num_workers=args.workers, pin_memory=True, drop_last=True)
        model.train()
        total, seen, started = 0.0, 0, time.monotonic()
        optimizer.zero_grad(set_to_none=True)
        for batch, (x, i) in enumerate(loader, 1):
            x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            y = target[i].to(device, non_blocking=True)
            x, ya, yb, lam = mix(x, y)
            if args.checkpointing:
                x.requires_grad_(True)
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
            total += loss.item() * len(x)
            seen += len(x)
            if batch % 200 == 0:
                print(f"  {epoch}/{args.epochs}: lô {batch}/{len(loader)}, {time.monotonic() - started:.0f}s,"
                      f" VRAM {torch.cuda.max_memory_allocated() / 2**30:.2f} GB", flush=True)
            if args.limit_batches and batch >= args.limit_batches:
                break
        del loader
        m = evaluate()
        score = (m["dermnet"]["macro_f1"] + m["real"]["macro_f1"] + m["fine"]["macro_f1"]) / 3
        logs.append({"epoch": epoch, "train_loss": total / seen, "selection_score": score, "validation_ema": m})
        improved = score > best
        if improved:
            best, best_epoch = score, epoch
            save({"state_dict": {k: (v.half() if v.is_floating_point() else v).contiguous().cpu() for k, v in ema.state_dict().items()},
                  "labels": groups, "diseases": diseases, "manifest_sha256": manifest_hash, "architecture": args.arch,
                  "input_size": args.size, "epoch": epoch}, "best.pt")
        print(f"Lượt {epoch}: loss {total / seen:.3f} | nhóm: DermNet {m['dermnet']['accuracy']:.1%}, ảnh thực tế {m['real']['accuracy']:.1%}"
              f" (top-3 {m['real']['top3']:.1%}), người dùng chụp {m['user']['accuracy']:.1%} (top-3 {m['user']['top3']:.1%}) | bệnh: {m['fine']['accuracy']:.1%} (top-3 {m['fine']['top3']:.1%}) | điểm {score:.3f}"
              f"{'  <- tốt nhất' if improved else ''} | {time.monotonic() - started:.0f}s", flush=True)
        (out / "training.json").write_text(json.dumps({
            "script": "train_v6.py", "architecture": args.arch, "input_size": args.size, "manifest_sha256": manifest_hash,
            "pretrained": Path(args.weights).name, "torch_version": torch.__version__, "settings": vars(args),
            "selection": "trung bình macro-F1: nhóm DermNet, nhóm ảnh thực tế, bệnh cụ thể",
            "best_epoch": best_epoch, "best_selection_score": best, "epochs": logs}, indent=2, ensure_ascii=False), encoding="utf-8")
        save({"model": model.state_dict(), "ema": ema.state_dict(), "optimizer": optimizer.state_dict(),
              "scheduler": scheduler.state_dict(), "scaler": scaler.state_dict(), "best": best, "best_epoch": best_epoch,
              "step": step, "epoch": epoch, "manifest_sha256": manifest_hash, "settings": settings}, "last.pt")
    (out / "done.txt").write_text(f"best_epoch={best_epoch} score={best:.4f}\n", encoding="utf-8")
    print(f"XONG. Tốt nhất ở lượt {best_epoch}, điểm {best:.3f}.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--arch", default="convnext_small", choices=("convnext_tiny", "convnext_small", "convnext_base"))
    parser.add_argument("--weights", required=True)
    parser.add_argument("--size", type=int, default=320)
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--patience", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--accum", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--fine-weight", type=float, default=0.7)
    parser.add_argument("--drop-path", type=float, default=0.3)
    parser.add_argument("--ema", type=float, default=0.999)
    parser.add_argument("--epoch-images", type=int, default=0, help="Số ảnh mỗi lượt; 0 = bằng số ảnh train")
    parser.add_argument("--user-photo-weight", type=float, default=2.0, help="Ảnh người dùng chụp (SCIN) được lấy gấp mấy lần")
    parser.add_argument("--checkpointing", action="store_true", help="Tiết kiệm VRAM, chậm hơn khoảng 30%%")
    parser.add_argument("--strong-augment", action="store_true", help="Biến đổi ảnh mạnh hơn (v7)")
    parser.add_argument("--init", default="", help="best.pt để train nối")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit-batches", type=int, default=0, help="Chỉ để chạy thử")
    main(parser.parse_args())
