"""Thử nhanh các model nền: giữ nguyên thân mạng, chỉ học một lớp tuyến tính, chấm trên validation của v6.

Không đọc tập test. Chạy: python legacy/probe_backbones.py --manifest F:/Dowloads/Data-v6/manifest.csv --out artifacts/results/probe-v6.json
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # các mô-đun dùng chung ở research/

from torch.utils.data import Dataset

HERE = Path(__file__).resolve().parent.parent
WEIGHTS = HERE / "cache" / "weights"
MODELS = {
    "v5": ("convnext_tiny", HERE / "artifacts" / "v5" / "run" / "best.pt", 320),
    "tiny-22k": ("convnext_tiny", WEIGHTS / "convnext_tiny_22k_1k_224.pth", 320),
    "small-22k": ("convnext_small", WEIGHTS / "convnext_small_22k_1k_384.pth", 320),
    "base-22k": ("convnext_base", WEIGHTS / "convnext_base_22k_1k_384.pth", 320),
    "dinov2-b": ("dinov2", WEIGHTS / "dinov2_vitb14_pretrain.pth", 322),
}


class Images(Dataset):
    def __init__(self, paths, size):
        from torchvision import transforms as T

        self.paths = paths
        self.t = T.Compose([T.Resize((size, size)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image

        with Image.open(self.paths[i]) as im:
            return self.t(im.convert("RGB"))


def backbone(kind, path):
    import torch

    from architectures import build_model, meta_to_torchvision

    if kind == "dinov2":
        import timm
        from timm.models.vision_transformer import checkpoint_filter_fn

        net = timm.create_model("vit_base_patch14_dinov2", img_size=322, num_classes=0)
        net.load_state_dict(checkpoint_filter_fn(torch.load(path, map_location="cpu", weights_only=True), net))
        return net
    state = torch.load(path, map_location="cpu", weights_only=True)
    if "state_dict" in state:
        net = build_model(kind, len(state["labels"]))
        net.load_state_dict(state["state_dict"])
        net = net.float()
    else:
        net = build_model(kind, 1000)
        net.load_state_dict(meta_to_torchvision(state["model"]))
    net.classifier[2] = torch.nn.Identity()
    return net


def main(args):
    import pandas as pd
    import torch
    from sklearn.metrics import f1_score
    from torch.utils.data import DataLoader

    frame = pd.read_csv(args.manifest, dtype=str).fillna("")
    frame = frame[frame.split != "test"]
    train = frame[frame.split == "train"].groupby(["dx", "source"], group_keys=False).apply(
        lambda g: g.sample(min(len(g), args.per_cell), random_state=0))
    part = pd.concat([train, frame[frame.split == "validation"]]).reset_index(drop=True)
    labels = sorted(part.dx.unique())
    y = torch.tensor([labels.index(d) for d in part.dx])
    is_train = (part.split == "train").to_numpy()
    phone = part.source.isin(["scin", "dermacon", "skindisnet", "skindiseasebd"]).to_numpy()
    print("ảnh:", len(part), "train", int(is_train.sum()), flush=True)
    out = Path(args.out)
    report = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    for name in args.models.split(","):
        if name in report:
            continue
        kind, path, size = MODELS[name]
        net, start = backbone(kind, path).eval().cuda(), time.time()
        feats = []
        with torch.inference_mode(), torch.autocast("cuda"):
            for x in DataLoader(Images(part.path.tolist(), size), batch_size=16, num_workers=3):
                feats.append(net(x.cuda()).float().cpu())
        x = torch.cat(feats)
        del net
        torch.cuda.empty_cache()
        mean, std = x[is_train].mean(0), x[is_train].std(0) + 1e-5
        x = ((x - mean) / std).cuda()
        best = None
        counts = torch.bincount(y[is_train], minlength=len(labels)).float()
        weight = (1 / counts.clamp(min=1).sqrt())
        weight = (weight / weight.mean()).cuda()
        for decay in (1e-3, 1e-2, 1e-1, 1.0):
            torch.manual_seed(0)
            head = torch.nn.Linear(x.shape[1], len(labels)).cuda()
            opt = torch.optim.AdamW(head.parameters(), lr=2e-3, weight_decay=decay)
            xt, yt = x[is_train], y[is_train].cuda()
            for _ in range(25):
                for idx in torch.randperm(len(xt)).split(512):
                    loss = torch.nn.functional.cross_entropy(head(xt[idx]), yt[idx], weight=weight, label_smoothing=0.1)
                    opt.zero_grad()
                    loss.backward()
                    opt.step()
            with torch.inference_mode():
                order = head(x[~is_train]).argsort(1, descending=True).cpu().numpy()
            t, ph, der = y[~is_train].numpy(), phone[~is_train], (part.source[~is_train] == "dermnet").to_numpy()
            row = {"decay": decay, "macro_f1": float(f1_score(t, order[:, 0], average="macro", zero_division=0)),
                   "dermnet": float((order[:, 0] == t)[der].mean()), "dermnet_top3": float((order[:, :3] == t[:, None]).any(1)[der].mean()),
                   "phone": float((order[:, 0] == t)[ph].mean()), "phone_top3": float((order[:, :3] == t[:, None]).any(1)[ph].mean())}
            if best is None or row["macro_f1"] > best["macro_f1"]:
                best = row
        best["seconds"] = round(time.time() - start)
        report[name] = best
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(name, {k: round(v, 3) for k, v in best.items()}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--models", default=",".join(MODELS))
    parser.add_argument("--per-cell", type=int, default=400, help="Tối đa bao nhiêu ảnh train cho mỗi cặp nhóm bệnh + bộ ảnh")
    main(parser.parse_args())
