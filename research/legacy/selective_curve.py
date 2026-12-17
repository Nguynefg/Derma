"""Đo đường cong đánh đổi "tỉ lệ trả lời / độ đúng" của mô hình đang dùng, có và không có TTA.

Không train lại, không sửa mô hình. Bước 1 tính logits cho tập validation và test trên 4 góc nhìn
(gốc, lật ngang, lật dọc, lật cả hai) rồi lưu vào logits.npz. Bước 2 chọn ngưỡng CHỈ trên validation
cho từng mức độ đúng mục tiêu, rồi báo kết quả trên test với ngưỡng đã cố định.

Chạy: python legacy/selective_curve.py --manifest artifacts/data/folder-audit-v1/manifest.csv \
          --card ../backend/models/active/model-card.json --out artifacts/v3/selective-curve
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # các mô-đun dùng chung ở research/

import numpy as np

VIEWS = ["original", "hflip", "vflip", "hvflip"]


def compute_logits(args, out):
    import pandas as pd
    import torch
    from torch.utils.data import DataLoader
    from torchvision import transforms
    from architectures import build_model
    from train import Images

    card = json.loads(Path(args.card).read_text(encoding="utf-8"))
    checkpoint = torch.load(Path(args.card).parent / card["checkpoint"], map_location="cpu", weights_only=True)
    labels = checkpoint["labels"]
    frame = pd.read_csv(args.manifest)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_model(checkpoint["architecture"], len(labels))
    model.load_state_dict(checkpoint["state_dict"], strict=True)
    model.to(device).eval()
    size = int(checkpoint.get("input_size", 224))
    transform = transforms.Compose(
        [transforms.Resize((size, size)), transforms.ToTensor(),
         transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])]
    )
    result = {"labels": np.array(labels)}
    for part in ["validation", "test"]:
        loader = DataLoader(Images(frame[frame.split == part], labels, transform),
                            batch_size=32, shuffle=False, num_workers=2)
        views, targets = [], []
        with torch.inference_mode():
            for x, y in loader:
                x = x.to(device)
                batch = [model(x), model(x.flip(3)), model(x.flip(2)), model(x.flip(2).flip(3))]
                views.append(torch.stack(batch, 1).float().cpu().numpy())
                targets.append(y.numpy())
        result[f"{part}_logits"] = np.concatenate(views)  # (n, 4 views, classes)
        result[f"{part}_targets"] = np.concatenate(targets)
        print(f"  {part}: {len(result[f'{part}_targets'])} ảnh", flush=True)
    np.savez_compressed(out / "logits.npz", **result)


def softmax(logits, temperature):
    z = logits / temperature
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def stats(probs, targets, score, margin):
    top2 = np.sort(probs, 1)[:, -2:]
    accepted = (top2[:, 1] >= score) & (top2[:, 1] - top2[:, 0] >= margin)
    correct = probs.argmax(1) == targets
    n = int(accepted.sum())
    return {"coverage": n / len(targets), "accuracy": float(correct[accepted].mean()) if n else None, "accepted": n}


def curve(data, mode):
    pick = (lambda l: l[:, 0]) if mode == "none" else (lambda l: l.mean(1))
    val_l, test_l = pick(data["validation_logits"]), pick(data["test_logits"])
    val_t, test_t = data["validation_targets"], data["test_targets"]
    grid = []
    for t in [0.75, 1.0, 1.5, 2.0]:
        vp, tp = softmax(val_l, t), softmax(test_l, t)
        for s in np.round(np.arange(0.30, 0.96, 0.05), 2):
            for m in np.round(np.arange(0.0, 0.51, 0.05), 2):
                v = stats(vp, val_t, s, m)
                if v["accepted"] >= 30:
                    grid.append(({"temperature": t, "minimum_score": float(s), "minimum_margin": float(m)}, v, tp))
    rows = []
    for target in [0.95, 0.90, 0.85, 0.80, 0.75]:
        ok = [g for g in grid if g[1]["accuracy"] >= target]
        if not ok:
            continue
        policy, v, tp = max(ok, key=lambda g: (g[1]["coverage"], g[1]["accuracy"]))
        rows.append({"target_validation_accuracy": target, "policy": policy, "validation": v,
                     "test": stats(tp, test_t, policy["minimum_score"], policy["minimum_margin"])})
    probs = softmax(test_l, 1.0)
    top3 = (np.argsort(-probs, 1)[:, :3] == test_t[:, None]).any(1).mean()
    return {"tta": mode, "test_top1": float((probs.argmax(1) == test_t).mean()),
            "test_top3": float(top3), "curve": rows}


def main(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "logits.npz").exists():
        compute_logits(args, out)
    data = np.load(out / "logits.npz")
    report = {"selected_on": "validation", "reported_on": "test",
              "results": [curve(data, "none"), curve(data, "flip4")]}
    (out / "curve.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for r in report["results"]:
        print(f"\nTTA={r['tta']}  top1={r['test_top1']:.3f}  top3={r['test_top3']:.3f}")
        for row in r["curve"]:
            p, v, t = row["policy"], row["validation"], row["test"]
            print(f"  mục tiêu {row['target_validation_accuracy']:.0%}: T={p['temperature']} s>={p['minimum_score']} "
                  f"m>={p['minimum_margin']} | val {v['coverage']:.1%}/{v['accuracy']:.1%} | "
                  f"test trả lời {t['coverage']:.1%}, đúng {t['accuracy']:.1%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--card", required=True)
    parser.add_argument("--out", required=True)
    main(parser.parse_args())
