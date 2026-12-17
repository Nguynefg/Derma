"""Bảng so sánh v1–v6 trên cùng ảnh test, kèm khoảng tin cậy và tỉ lệ dám khẳng định.

Bước 1 (--choose): chọn nhiệt độ, ngưỡng trả lời, ngưỡng gợi ý và ngưỡng cảnh báo ung thư của v6, CHỈ trên validation.
Bước 2: đọc điểm test (score_models.py --split test) một lần và lập bảng.

v1–v4 từng học một phần ảnh test DermNet của v2, nên cột "Ảnh rõ" chỉ lấy ảnh mà không bản nào từng thấy.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from score_models import CANCER, DOMAINS

PACKAGES = Path("artifacts")
HEALTHY = "Healthy or Unclear"


def softmax(z, t=1.0):
    z = z / t
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def load(manifest, scores, split):
    import pandas as pd

    frame = pd.read_csv(manifest, dtype=str).fillna("")
    frame = frame[frame.split == split].reset_index(drop=True)
    s = np.load(scores)
    assert s["sha256"].tolist() == frame.sha256.tolist()
    return frame, s


def cancer_score(s, name, G):
    diseases = s[name + ":diseases"].tolist()
    return softmax(s[name][:, G:])[:, [diseases.index(c) for c in CANCER if c in diseases]].sum(1)


def choose(args):
    from scipy.optimize import minimize_scalar

    frame, s = load(args.manifest, args.validation, "validation")
    labels = s["v6:labels"].tolist()
    G = len(labels)
    z, y = s["v6"][:, :G].astype(float), np.array([labels.index(d) for d in frame.dx])
    nll = lambda t: -np.log(softmax(z, t)[np.arange(len(y)), y] + 1e-12).mean()
    t = float(minimize_scalar(nll, bounds=(0.3, 5), method="bounded").x)
    p = softmax(z, t)
    top, hit = p.max(1), p.argmax(1) == y
    user = (frame.source == "scin").to_numpy()
    policy = {"temperature": round(t, 3)}
    # Ngưỡng thấp nhất mà từ đó trở lên đúng ≥ mục tiêu, cả trên mọi ảnh lẫn riêng ảnh người dùng chụp.
    for floor in np.arange(0.3, 0.995, 0.01):
        a, u = top >= floor, (top >= floor) & user
        if a.sum() >= 50 and hit[a].mean() >= args.precision and (u.sum() < 15 or hit[u].mean() >= args.user_precision):
            policy["minimum_score"] = round(float(floor), 2)
            break
    bands = [(lo, hit[(top >= lo) & (top < lo + 0.05)]) for lo in np.arange(0.05, 0.95, 0.05)]
    policy["minimum_hint_score"] = round(float(next((lo for lo, h in bands if len(h) >= 20 and h.mean() >= 0.4), 0.3)), 2)
    c, ill = cancer_score(s, "v6", G), frame.disease.isin(CANCER).to_numpy()
    policy["cancer_warning"] = round(float(np.quantile(c[ill], 1 - args.cancer_recall)), 3)
    policy["cancer_false_alarm_validation"] = float((c[~ill] >= policy["cancer_warning"]).mean())
    a = top >= policy.get("minimum_score", 1)
    policy["validation"] = {"trả lời": float(a.mean()), "đúng khi trả lời": float(hit[a].mean()) if a.any() else None,
                            "người dùng chụp: trả lời": float(a[user].mean()),
                            "người dùng chụp: đúng khi trả lời": float(hit[a & user].mean()) if (a & user).any() else None}
    Path(args.policy).write_text(json.dumps(policy, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(policy, indent=2, ensure_ascii=False))


def unseen(frame):
    """Ảnh DermNet mà cả v1–v4 (cách chia cũ) lẫn v5, v6 đều chưa học, và không gần giống ảnh v1–v4 đã học."""
    import pandas as pd

    v1, v2 = (pd.read_csv(f"artifacts/data/folder-audit-{v}/manifest.csv") for v in ("v1", "v2"))
    emb = np.load("artifacts/data/folder-audit-v2/embeddings.npy").astype("float32")
    old_split = dict(zip(v1.sha256, v1.split))
    place = {h: i for i, h in enumerate(v1.sha256)}
    train = emb[(v1.split == "train").to_numpy()]
    v2["was"] = v2.original_sha256.map(old_split)
    taught = set(v2[v2.was == "train"].similarity_group)
    rows = v2[(v2.split == "test") & (v2.was == "test") & ~v2.similarity_group.isin(taught)]
    near = (emb[rows.original_sha256.map(place)] @ train.T).max(1)
    return frame.sha256.isin(set(rows.sha256[near < 0.88])).to_numpy() | (frame.source == "dermnet_extra").to_numpy()


def report(args):
    from sklearn.metrics import f1_score

    frame, s = load(args.manifest, args.test, "test")
    policy = json.loads(Path(args.policy).read_text(encoding="utf-8"))
    fresh, dermnet = unseen(frame), frame.source.isin(DOMAINS["Ảnh rõ (DermNet)"]).to_numpy()
    ill = frame.disease.isin(CANCER).to_numpy()
    healthy = (frame.dx == HEALTHY).to_numpy()
    masks = {n: frame.source.isin(v).to_numpy() & ~healthy & (fresh | ~dermnet) for n, v in DOMAINS.items()}
    masks["Ung thư/tiền ung thư"] = ill & (fresh | ~dermnet)
    masks["Trung bình các loại ảnh"] = None
    names = [n for n in ("v1", "v2", "v3", "v3.1", "v4", "v5", "v6") if n in s.files]
    groups = frame.group.to_numpy()
    rng = np.random.default_rng(0)
    result = {"policy_v6": policy, "models": {}}
    for name in names:
        labels = s[name + ":labels"].tolist()
        at = {g: i for i, g in enumerate(labels)}
        y = np.array([at.get(d, -1) for d in frame.dx])
        if name == "v6":
            rule = {"temperature": policy["temperature"], "minimum_score": policy.get("minimum_score", 1.0), "minimum_margin": 0.0}
        else:
            rule = json.loads((PACKAGES / name / "package" / "model-card.json").read_text(encoding="utf-8"))
        p = softmax(s[name][:, : len(labels)].astype(float), rule["temperature"])
        order = np.argsort(-p, 1)
        first, second = np.take_along_axis(p, order[:, :2], 1).T
        answers = (first >= rule["minimum_score"]) & (first - second >= rule["minimum_margin"])
        hit, hit3 = order[:, 0] == y, (order[:, :3] == y[:, None]).any(1)
        rows = {}
        for domain, m in masks.items():
            if m is None:
                part = [rows[d] for d in DOMAINS]
                rows[domain] = {k: float(np.mean([r[k] for r in part])) for k in ("top1", "top3", "macro_f1")}
                continue
            told = m & answers
            idx = np.flatnonzero(m)
            _, g = np.unique(groups[idx], return_inverse=True)
            n, k = np.bincount(g), np.bincount(g, hit[idx])
            pick = rng.integers(0, len(n), (1000, len(n)))
            boot = k[pick].sum(1) / n[pick].sum(1)
            rows[domain] = {"n": int(m.sum()), "top1": float(hit[m].mean()), "ci95": np.quantile(boot, [0.025, 0.975]).tolist(),
                            "top3": float(hit3[m].mean()),
                            "macro_f1": float(f1_score(y[m], order[m, 0], average="macro", zero_division=0, labels=np.unique(y[m]))),
                            "answers": float(answers[m].mean()), "right_when_answers": float(hit[told].mean()) if told.any() else None}
        entry = {"domains": rows, "healthy": {"n": int(healthy.sum()), "named_a_disease": float((answers & (order[:, 0] != at.get(HEALTHY, -1)))[healthy].mean()),
                                              "top1_disease": float((order[healthy, 0] != at.get(HEALTHY, -1)).mean())}}
        if name == "v6":
            G = len(labels)
            diseases = s["v6:diseases"].tolist()
            has = frame.fine.isin(diseases).to_numpy()
            fo = np.argsort(-s["v6"][:, G:], 1)
            fy = np.array([diseases.index(d) if d in diseases else -1 for d in frame.fine])
            entry["fine"] = {d: {"n": int((m & has).sum()), "top1": float((fo[m & has, 0] == fy[m & has]).mean()),
                                 "top3": float((fo[m & has, :3] == fy[m & has, None]).any(1).mean())}
                             for d, m in {**{k: v for k, v in masks.items() if v is not None}, "Tất cả": np.ones(len(frame), bool)}.items() if (m & has).any()}
            alarm = cancer_score(s, "v6", G) >= policy["cancer_warning"]
            sick = ~ill & ~healthy
            entry["cancer_warning"] = {"caught": float(alarm[ill].mean()), "false_alarm": float(alarm[sick].mean()),
                                       "caught_user_photos": float(alarm[ill & (frame.source == "scin").to_numpy()].mean())}
            entry["false_healthy"] = float((order[~healthy, 0] == at[HEALTHY]).mean())
            entry["per_group"] = {g: {"n": int((y == i).sum()), "top1": float(hit[y == i].mean()), "top3": float(hit3[y == i].mean())} for g, i in at.items()}
        result["models"][name] = entry
    Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    for domain in masks:
        print("\n" + domain, "" if masks[domain] is None else f"(n={int(masks[domain].sum())})")
        for name in names:
            r = result["models"][name]["domains"][domain]
            extra = f" ±[{r['ci95'][0]:.1%}–{r['ci95'][1]:.1%}] | trả lời {r['answers']:.1%}, đúng {r['right_when_answers'] or 0:.1%}" if "ci95" in r else ""
            print(f"  {name:5} top-1 {r['top1']:.1%} top-3 {r['top3']:.1%} F1 {r['macro_f1']:.3f}{extra}")
    print("\nDa bình thường:", {n: result["models"][n]["healthy"] for n in names})
    if "v6" in names:
        print(json.dumps({k: result["models"]["v6"][k] for k in ("fine", "cancer_warning", "false_healthy", "per_group")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="F:/Dowloads/Data-v6/manifest.csv")
    parser.add_argument("--validation", default="artifacts/results/scores-v6-validation.npz")
    parser.add_argument("--test", default="artifacts/results/scores-v6-test.npz")
    parser.add_argument("--policy", default="artifacts/results/policy-v6.json")
    parser.add_argument("--out", default="artifacts/results/compare-v6.json")
    parser.add_argument("--choose", action="store_true")
    parser.add_argument("--precision", type=float, default=0.92)
    parser.add_argument("--user-precision", type=float, default=0.85)
    parser.add_argument("--cancer-recall", type=float, default=0.93)
    a = parser.parse_args()
    (choose if a.choose else report)(a)
