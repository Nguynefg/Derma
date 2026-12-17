"""Chạy mọi mô hình (v1–v6) trên cùng một tập ảnh, đúng cách chấm của web, lưu điểm thô.

Mặc định chỉ chạy validation. Tập test chỉ đọc một lần, khi v6 và ngưỡng trả lời đã chốt (--split test).
Chạy: python score_models.py --manifest F:/Dowloads/Data-v6/manifest.csv --out artifacts/results/scores-v6-validation.npz \
          v1=artifacts/v1/package/best.pt ... v6=artifacts/v6/run/best.pt
"""

import argparse
import json
from pathlib import Path

from torch.utils.data import Dataset

# Cột trong bảng so sánh -> nguồn ảnh.
DOMAINS = {
    "Ảnh rõ (DermNet)": ["dermnet", "dermnet_extra"],
    "Atlas khác (F17k)": ["f17k"],
    "Ảnh người dùng chụp (SCIN)": ["scin"],
    "Ảnh phòng khám": ["dermacon", "skindisnet", "scabies", "bd", "dermoped"],
    "Nốt/khối u cận cảnh (ISIC)": ["isic"],
}
CANCER = ("bcc", "scc", "melanoma", "bowen", "actinic-keratosis", "ctcl", "kaposi", "keratoacanthoma")


class Multi(Dataset):
    def __init__(self, paths, sizes):
        from torchvision import transforms as T

        self.paths = paths
        self.t = {s: T.Compose([T.Resize((s, s)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])]) for s in sizes}

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image

        with Image.open(self.paths[i]) as im:
            im = im.convert("RGB")
        return {s: t(im) for s, t in self.t.items()}


def summary(frame, labels, scores):
    """Bảng kết quả theo nguồn ảnh. Ảnh da bình thường chỉ tính cho mô hình có nhóm đó."""
    import numpy as np
    from sklearn.metrics import f1_score

    at = {g: i for i, g in enumerate(labels)}
    known = frame.dx.isin(labels).to_numpy()
    truth = np.array([at.get(d, -1) for d in frame.dx])
    order = np.argsort(-scores[:, : len(labels)], 1)
    rows = {}
    masks = {name: frame.source.isin(s).to_numpy() & known for name, s in DOMAINS.items()}
    masks["Ung thư/tiền ung thư"] = frame.disease.isin(CANCER).to_numpy() & known
    masks["Tất cả"] = known
    for name, m in masks.items():
        if m.any():
            rows[name] = {"n": int(m.sum()), "top1": float((order[m, 0] == truth[m]).mean()),
                          "top3": float((order[m, :3] == truth[m, None]).any(1).mean()),
                          "macro_f1": float(f1_score(truth[m], order[m, 0], average="macro", zero_division=0, labels=np.unique(truth[m])))}
    return rows


def main(args):
    import numpy as np
    import pandas as pd
    import torch
    from torch.utils.data import DataLoader

    from architectures import build_model

    frame = pd.read_csv(args.manifest, dtype=str).fillna("")
    frame = frame[frame.split == args.split].reset_index(drop=True)
    out, store = Path(args.out), {}
    if args.split == "test" and out.exists():
        raise FileExistsError("Tập test đã đọc rồi; không chấm lại.")
    if out.exists():
        old = np.load(out, allow_pickle=False)
        if old["sha256"].tolist() == frame.sha256.tolist():
            store = {k: old[k] for k in old.files}
    models = {}
    for item in args.models:
        name, path = item.split("=", 1)
        if name in store:
            continue
        c = torch.load(path, map_location="cpu", weights_only=True)
        net = build_model(c["architecture"], len(c["labels"]) + len(c.get("diseases", [])))
        net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in c["state_dict"].items()})
        # v1–v3 lên web không dùng 4 góc lật; chấm đúng như card của từng bản.
        card = Path(path).with_name("model-card.json")
        flips = not card.exists() or json.loads(card.read_text(encoding="utf-8")).get("test_time_augmentation") == "flip4"
        models[name] = (net.eval().cuda(), int(c.get("input_size", 224)), flips)
        store[name + ":labels"] = np.array(c["labels"])
        store[name + ":diseases"] = np.array(c.get("diseases", []), dtype=str)
    if models:
        parts = {n: [] for n in models}
        loader = DataLoader(Multi(frame.path.tolist(), {s for _, s, _ in models.values()}), 16, num_workers=3)
        with torch.inference_mode(), torch.autocast("cuda"):
            for k, images in enumerate(loader):
                for name, (net, size, flips) in models.items():
                    x = images[size].cuda()
                    views = (x, x.flip(3), x.flip(2), x.flip(2).flip(3)) if flips else (x,)
                    parts[name].append((sum(net(v).float() for v in views) / len(views)).cpu().numpy())
                if k % 100 == 0:
                    print(f"  {k * 16}/{len(frame)}", flush=True)
        store |= {n: np.concatenate(p) for n, p in parts.items()}
    store["sha256"] = frame.sha256.to_numpy().astype(str)
    np.savez(out, **store)
    report = {n: summary(frame, store[n + ":labels"].tolist(), store[n]) for n in store if ":" not in n and n != "sha256"}
    out.with_suffix(".json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for domain in [*DOMAINS, "Ung thư/tiền ung thư", "Tất cả"]:
        for n, r in report.items():
            if domain in r:
                v = r[domain]
                print(f"{domain:30} {n:5} n={v['n']:5} top-1 {v['top1']:.1%} top-3 {v['top3']:.1%} F1 {v['macro_f1']:.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--split", default="validation", choices=("validation", "test"))
    parser.add_argument("models", nargs="+", help="tên=đường-dẫn")
    main(parser.parse_args())
