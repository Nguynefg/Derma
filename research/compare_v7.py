"""So v6, v7 và v6+v7 đoán chung. Chọn bản và mọi ngưỡng CHỈ trên validation, rồi mới đọc điểm test.

Quy tắc đặt trước khi v7 train xong (13/12/2026):
- Đoán chung = trung bình xác suất đã hiệu chỉnh, trọng số v7 chọn trong 0; 0,25; 0,5; 0,75; 1.
- Chọn trọng số có điểm cao nhất = trung bình (top-1, top-3) lấy đều trên 5 loại ảnh.
- Ngưỡng khẳng định = mức thấp nhất mà validation đúng ≥ 96% (cùng quy tắc với ngưỡng 0,92 của v6).
v7 được đọc test lần đầu, nhưng tập test này đã dùng để chấm v6, phải ghi rõ khi báo cáo.

Chạy: python compare_v7.py --choose   rồi   python compare_v7.py
"""

import argparse
import json
from pathlib import Path

import numpy as np

from compare_v6 import CANCER, DOMAINS, HEALTHY, load, softmax, unseen

MANIFEST = "F:/Dowloads/Data-v6/manifest.csv"
POLICY = Path("artifacts/results/policy-v7.json")
WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)


def scores(split):
    frame, a = load(MANIFEST, f"artifacts/results/scores-v6-{split}.npz", split)
    _, b = load(MANIFEST, f"artifacts/results/scores-v7-{split}.npz", split)
    labels, diseases = a["v6:labels"].tolist(), a["v6:diseases"].tolist()
    assert labels == b["v7:labels"].tolist() and diseases == b["v7:diseases"].tolist()
    return frame, labels, diseases, {"v6": a["v6"].astype(float), "v7": b["v7"].astype(float)}


def blend(z, G, temperature, w):
    """(xác suất nhóm, xác suất bệnh) của v6 và v7 trộn theo trọng số w của v7."""
    group = sum(k * softmax(z[n][:, :G], temperature[n]) for n, k in (("v6", 1 - w), ("v7", w)))
    fine = sum(k * softmax(z[n][:, G:]) for n, k in (("v6", 1 - w), ("v7", w)))
    return group, fine


def hits(p, y):
    order = np.argsort(-p, 1)
    return order[:, 0] == y, (order[:, :3] == y[:, None]).any(1)


def choose():
    from scipy.optimize import minimize_scalar

    frame, labels, diseases, z = scores("validation")
    G, y = len(labels), np.array([labels.index(d) for d in frame.dx])
    temperature = {n: float(minimize_scalar(lambda t, s=s: -np.log(softmax(s[:, :G], t)[np.arange(len(y)), y] + 1e-12).mean(),
                                            bounds=(0.3, 5), method="bounded").x) for n, s in z.items()}
    healthy, ill = (frame.dx == HEALTHY).to_numpy(), frame.disease.isin(CANCER).to_numpy()
    masks = {n: frame.source.isin(v).to_numpy() & ~healthy for n, v in DOMAINS.items()}
    rows = {}
    for w in WEIGHTS:
        p, fine = blend(z, G, temperature, w)
        top, (hit, hit3) = p.max(1), hits(p, y)
        floor = next(float(f) for f in np.arange(0.3, 0.995, 0.01) if (top >= f).sum() >= 50 and hit[top >= f].mean() >= 0.96)
        cancer = fine[:, [diseases.index(c) for c in CANCER if c in diseases]].sum(1)
        rows[w] = {"score": float(np.mean([(hit[m].mean() + hit3[m].mean()) / 2 for m in masks.values()])),
                   "top1": float(hit.mean()), "top3": float(hit3.mean()),
                   "domains": {n: [float(hit[m].mean()), float(hit3[m].mean())] for n, m in masks.items()},
                   "minimum_score": round(floor, 2), "answers": float((top >= floor).mean()),
                   "cancer_warning": float(np.quantile(cancer[ill], 0.07))}
        print(f"v7×{w}: điểm {rows[w]['score']:.4f} top-1 {hit.mean():.1%} top-3 {hit3.mean():.1%} ngưỡng {floor:.2f} khẳng định {(top >= floor).mean():.1%} | "
              + " | ".join(f"{n.split('(')[0].strip()} {a:.1%}/{b:.1%}" for n, (a, b) in rows[w]["domains"].items()))
    best = max(WEIGHTS, key=lambda w: rows[w]["score"])
    POLICY.write_text(json.dumps({"temperature": temperature, "weight_v7": best, "validation": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Chọn trọng số v7 =", best)


def report():
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    frame, labels, diseases, z = scores("test")
    G, y = len(labels), np.array([labels.index(d) for d in frame.dx])
    healthy, ill = (frame.dx == HEALTHY).to_numpy(), frame.disease.isin(CANCER).to_numpy()
    keep = unseen(frame) | ~frame.source.isin(DOMAINS["Ảnh rõ (DermNet)"]).to_numpy()
    scin = (frame.source == "scin").to_numpy()
    masks = {"Tất cả": keep, **{n: frame.source.isin(v).to_numpy() & ~healthy & keep for n, v in DOMAINS.items()}, "Ung thư/tiền ung thư": ill & keep}
    fy = np.array([diseases.index(d) if d in diseases else -1 for d in frame.fine])
    groups, rng = frame.group.to_numpy(), np.random.default_rng(0)
    base, result = None, {"policy": policy, "models": {}}
    names = {"v6": 0.0, "v7": 1.0, "v6+v7": 0.5} | ({"chọn": policy["weight_v7"]} if policy["weight_v7"] not in (0.0, 0.5, 1.0) else {})
    for name, w in names.items():
        rule = policy["validation"][str(w)]
        p, fine = blend(z, G, policy["temperature"], w)
        (hit, hit3), (fh, fh3) = hits(p, y), hits(fine, fy)
        base = base if base is not None else (hit, hit3)
        told = p.max(1) >= rule["minimum_score"]
        alarm = fine[:, [diseases.index(c) for c in CANCER if c in diseases]].sum(1) >= rule["cancer_warning"]
        rows = {}
        for d, m in masks.items():
            idx = np.flatnonzero(m)
            _, g = np.unique(groups[idx], return_inverse=True)
            pick = rng.integers(0, g.max() + 1, (1000, g.max() + 1))
            n = np.bincount(g)
            gain = [np.quantile(np.bincount(g, new[idx].astype(float) - old[idx])[pick].sum(1) / n[pick].sum(1), [0.025, 0.975]).tolist()
                    for new, old in ((hit, base[0]), (hit3, base[1]))]
            has = m & (fy >= 0)
            rows[d] = {"n": int(m.sum()), "top1": float(hit[m].mean()), "top3": float(hit3[m].mean()), "gain95_vs_v6": gain,
                       "answers": float(told[m].mean()), "right_when_answers": float(hit[m & told].mean()) if (m & told).any() else None,
                       "fine_top1": float(fh[has].mean()), "fine_top3": float(fh3[has].mean())}
            r = rows[d]
            print(f"{name:6} {d:30} n={r['n']:5} top-1 {r['top1']:.1%} top-3 {r['top3']:.1%} (hơn v6 [{gain[0][0]:+.1%},{gain[0][1]:+.1%}] / [{gain[1][0]:+.1%},{gain[1][1]:+.1%}])"
                  f" | khẳng định {r['answers']:.1%} ({int((m & told).sum())}), đúng {r['right_when_answers'] or 0:.1%} | bệnh {r['fine_top1']:.1%}/{r['fine_top3']:.1%}")
        safety = {"healthy_called_ill": float((p.argmax(1) != labels.index(HEALTHY))[healthy].mean()), "cancer_caught": float(alarm[ill].mean()),
                  "cancer_false_alarm": float(alarm[~ill & ~healthy].mean()), "cancer_caught_user": [int(alarm[ill & scin].sum()), int((ill & scin).sum())]}
        print("       ", safety)
        result["models"][name] = {"domains": rows, "safety": safety}
    Path("artifacts/results/compare-v7.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--choose", action="store_true")
    choose() if parser.parse_args().choose else report()
