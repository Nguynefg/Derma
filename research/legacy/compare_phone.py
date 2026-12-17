"""So sánh các mô hình trên validation: ảnh gốc và ảnh giả lập tự chụp, đúng cách chấm của web (TTA 4 góc nhìn).

KHÔNG đọc tập test. Mọi mô hình nhận đúng cùng một ảnh đã biến đổi (tính trên ảnh gốc, chưa thu nhỏ).
Chạy: python legacy/compare_phone.py --manifest artifacts/data/folder-audit-v1/manifest.csv --out artifacts/results/compare-v4.json \
          v3.1=../backend/models/active/best.pt v4=artifacts/v4/run/best.pt
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # các mô-đun dùng chung ở research/

from torch.utils.data import Dataset

from phone_augment import CONDITIONS, phone_view


class Views(Dataset):
    """Trả về ảnh ở mọi cỡ đầu vào cần dùng, để mỗi ảnh chỉ phải biến đổi một lần."""

    def __init__(self, paths, targets, sizes, condition):
        from torchvision import transforms as T

        self.paths, self.targets, self.condition = paths, targets, condition
        self.transforms = {
            s: T.Compose([T.Resize((s, s)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
            for s in sizes
        }

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image, ImageOps

        with Image.open(self.paths[i]) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
        if self.condition != "original":
            image = phone_view(image, self.condition)
        return {s: t(image) for s, t in self.transforms.items()}, self.targets[i]


def main(args):
    import numpy as np
    import pandas as pd
    import torch
    from sklearn.metrics import f1_score
    from torch.utils.data import DataLoader

    from architectures import build_model

    models = {}
    for item in args.models:
        name, path = item.split("=", 1)
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        net = build_model(checkpoint["architecture"], len(checkpoint["labels"]))
        net.load_state_dict(checkpoint["state_dict"])
        models[name] = (net.eval().cuda(), int(checkpoint.get("input_size", 224)), checkpoint["labels"])
    labels = next(iter(models.values()))[2]
    if any(m[2] != labels for m in models.values()):
        raise ValueError("Các mô hình khác bộ nhãn")
    frame = pd.read_csv(args.manifest)
    frame = frame[frame.split == "validation"]
    targets = [labels.index(d) for d in frame.dx]
    sizes = sorted({m[1] for m in models.values()})
    report = {"split": "validation", "n": len(targets), "tta": "flip4", "results": {}}
    for condition in ("original", *CONDITIONS):
        logits = {name: [] for name in models}
        data = Views(frame.path.tolist(), targets, sizes, condition)
        with torch.inference_mode(), torch.autocast("cuda"):
            for images, _ in DataLoader(data, batch_size=24, num_workers=3):
                for name, (net, size, _) in models.items():
                    x = images[size].cuda()
                    views = (x, x.flip(3), x.flip(2), x.flip(2).flip(3))
                    logits[name].append((sum(net(v).float() for v in views) / 4).cpu().numpy())
        for name in models:
            scores = np.concatenate(logits[name])
            order = np.argsort(-scores, 1)
            row = {
                "accuracy": float((order[:, 0] == targets).mean()),
                "top3": float((order[:, :3] == np.array(targets)[:, None]).any(1).mean()),
                "macro_f1": float(f1_score(targets, order[:, 0], average="macro", zero_division=0)),
            }
            report["results"].setdefault(name, {})[condition] = row
            print(f"{condition:10} {name:6} đúng {row['accuracy']:.1%} | top-3 {row['top3']:.1%} | F1 {row['macro_f1']:.3f}",
                  flush=True)
    Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("models", nargs="+", help="tên=đường-dẫn-best.pt")
    main(parser.parse_args())
