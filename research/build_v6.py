"""Ghép DermNet v2 với các bộ ảnh mới thành một bộ dữ liệu: bỏ trùng, gom nhóm cùng người/cùng ảnh, chia tập.

- DermNet giữ nguyên cách chia của folder-audit-v2, nên v6 vẫn so được với v5 trên cùng ảnh test.
- Ảnh mới gần như y hệt một ảnh DermNet (kể cả ảnh DermNet đã bị loại) hoặc y hệt ảnh mới khác: bỏ.
  Hai ảnh y hệt mà khác tên bệnh thì bỏ cả hai, vì không biết nhãn nào đúng.
- Ảnh cùng ca/cùng bệnh nhân, hoặc giống nhau trong cùng bệnh, luôn nằm chung một tập.
- Chia riêng từng bộ: 70% train, 12% validation, 18% test.
- Ảnh validation/test còn quá giống ảnh train thì bỏ khỏi phần đánh giá.

Chạy: python build_v6.py --data F:/Dowloads/Data-v6 --dermnet artifacts/data/folder-audit-v2/manifest.csv
"""

import argparse
import hashlib
import json
from pathlib import Path

from disease_map import GROUP, HEALTHY, disease_of

COPY, SAME_PERSON, GROUP_CUT = 0.95, 0.88, 0.75
MIN_IMAGES, MIN_GROUPS = 80, 40
# Nhãn nào của bộ nào được tin hơn khi hai ảnh trùng nhau.
PRIORITY = ["dermnet_extra", "dermacon", "isic", "scin", "skindisnet", "skindiseasebd", "dermoped", "healthy", "scabies", "f17k", "bd", "mcsi", "viral"]


def dermnet_label(path):
    import re

    name = Path(str(path).replace("\\", "/")).stem.lower()
    return re.sub(r"[-_ ]*\d+.*$", "", re.sub(r"^\d+", "", name)).strip("-_ ")


def load_new(root):
    import pandas as pd

    frames = [pd.read_csv(p, dtype=str).fillna("") for p in sorted((root / "index").glob("*.csv"))]
    new = pd.concat([f for f in frames if len(f)], ignore_index=True)
    new = new.drop_duplicates(["source", "file"], ignore_index=True)
    new["path"] = [str(root / "images" / s / f) for s, f in zip(new.source, new.file)]
    if (new.source == "viral").any():
        # Bộ này nhân mỗi ảnh lên khoảng 12 bản; tên dạng CHP_02_01_7 = bệnh_ảnh gốc_mảnh_bản nhân.
        names = [json.loads(e).get("name", "") if s == "viral" else "" for s, e in zip(new.source, new.extra)]
        new["stem"] = ["_".join(n.split(".")[0].split("_")[:3]) for n in names]
        new["plain"] = [len(n.split(".")[0].split("_")) for n in names]
        viral = new[new.source == "viral"].sort_values("plain").drop_duplicates("stem")
        new = pd.concat([new[new.source != "viral"], viral], ignore_index=True)
        is_viral = new.source == "viral"
        new.loc[is_viral, "case"] = new.loc[is_viral, "stem"].str.rsplit("_", n=1).str[0]
        new = new.drop(columns=["stem", "plain"])
    if (new.source == "isic").any():
        tag = new.extra.str.extract(r'"lesion": "([^"]+)"')[0]
        new.loc[new.source == "isic", "case"] = new.case.where(new.case != "", tag.fillna(""))
    new["disease"] = [disease_of(x) or "" for x in new.label]
    return new


def main(args):
    import numpy as np
    import pandas as pd
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from sklearn.model_selection import StratifiedGroupKFold

    from group_split import embed

    root = Path(args.data)
    new = load_new(root)
    print("Ảnh mới:", len(new), "| không ghép được tên bệnh:", int((new.disease == "").sum()), flush=True)
    new = new[new.disease != ""].reset_index(drop=True)
    cache = root / "embeddings.npz"
    known = {}
    if cache.exists():
        stored = np.load(cache, allow_pickle=False)
        known = dict(zip(stored["key"].tolist(), stored["emb"]))
    keys = (new.source + "/" + new.file).tolist()
    todo = [i for i, k in enumerate(keys) if k not in known]
    if todo:
        for i, e in zip(todo, embed([new.path[i] for i in todo])):
            known[keys[i]] = e.astype("float32")
        np.savez(cache, key=np.array(list(known)), emb=np.stack(list(known.values())))
    emb = np.stack([known[k] for k in keys])

    old_emb = np.load(Path(args.dermnet).parent / "embeddings.npy").astype("float32")
    # Logo trên ảnh DermNet làm hai bản của cùng một ảnh trông khác nhau, nên so thêm với bản đã xóa logo.
    old = pd.read_csv(args.dermnet)
    clean_cache = root / "embeddings-dermnet-nologo.npy"
    if not clean_cache.exists():
        np.save(clean_cache, embed(old.path.tolist()).astype("float32"))
    old_e = np.load(clean_cache)
    assert len(old_e) == len(old)
    both = np.concatenate([old_emb, old_e])
    best = np.concatenate([(emb[i : i + 1000] @ both.T).max(1) for i in range(0, len(emb), 1000)])
    copied = (best >= args.dermnet_copy) & (new.source != "dermnet_extra").to_numpy()
    report = {"tải về": new.source.value_counts().to_dict(), "trùng DermNet": new[copied].source.value_counts().to_dict()}
    new, emb = new[~copied].reset_index(drop=True), emb[~copied]

    # Bản sao giữa các bộ mới.
    rows, cols = [], []
    for i in range(0, len(emb), 1000):
        r, c = np.where(emb[i : i + 1000] @ emb.T >= COPY)
        rows.append(r + i)
        cols.append(c)
    rows, cols = np.concatenate(rows), np.concatenate(cols)
    _, copy = connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(new),) * 2), directed=False)
    new["copy"] = copy
    rank = new.source.map({s: i for i, s in enumerate(PRIORITY)})
    keep = np.zeros(len(new), bool)
    conflict = 0
    for _, part in new.groupby("copy"):
        if len(part) == 1:
            keep[part.index] = True
        elif part.disease.nunique() == 1 or part.case.nunique() == 1 and part.case.iloc[0]:
            # Cùng một ca chụp liên tiếp thì giữ tối đa 2 ảnh; bản sao giữa các bộ thì giữ 1.
            keep[rank[part.index].sort_values(kind="stable").index[: 2 if part.source.nunique() == 1 else 1]] = True
        elif part.disease.map(GROUP).nunique() == 1:
            keep[rank[part.index].idxmin()] = True
        else:
            conflict += len(part)
    report["trùng giữa các bộ mới"] = new[~keep].source.value_counts().to_dict()
    report["bỏ vì trùng ảnh mà khác bệnh"] = conflict
    new, emb = new[keep].reset_index(drop=True), emb[keep]

    # Nhóm: cùng ca, hoặc giống nhau trong cùng bệnh.
    edges = []
    for _, idx in new[new.case != ""].groupby(["source", "case"]).indices.items():
        real = new.index[new.case != ""].to_numpy()[idx]
        edges += [(real[0], k) for k in real[1:]]
    offset = len(new)
    total = offset
    for _, idx in new.groupby("disease").indices.items():
        if len(idx) > 1:
            lab = fcluster(linkage(emb[idx].astype(float), "average", metric="cosine"), 1 - GROUP_CUT, "distance")
            edges += [(k, total + c) for k, c in zip(idx, lab)]
            total += lab.max() + 1
    a, b = np.array(edges).T
    _, joined = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(total, total)), directed=False)
    new["group"] = ["n" + str(g) for g in joined[:offset]]

    split = np.full(len(new), "train", object)
    for source, idx in new.groupby("source").indices.items():
        part = new.iloc[idx]
        folds = np.zeros(len(part), int)
        n = min(8, part.group.nunique())
        for k, (_, te) in enumerate(StratifiedGroupKFold(n, shuffle=True, random_state=args.seed).split(part, part.disease, part.group)):
            folds[te] = k
        split[idx[folds == 0]] = "validation"
        split[idx[np.isin(folds, [1, 2])]] = "test"
    # Nhóm giống nhau có thể gồm nhiều bộ: cả nhóm theo về một tập (ưu tiên train).
    new["split"] = split
    order = {"train": 0, "validation": 1, "test": 2}
    new["split"] = new.groupby("group").split.transform(lambda s: min(s, key=order.get))

    old["disease"] = [disease_of(dermnet_label(p)) or "" for p in old.original_path]
    train_e = np.concatenate([emb[(new.split == "train").to_numpy()], old_e[(old.split == "train").to_numpy()]])

    def near_train(e):
        return np.concatenate([(e[i : i + 1000] @ train_e.T).max(1) for i in range(0, len(e), 1000)])

    drop = (new.split != "train").to_numpy() & (near_train(emb) >= SAME_PERSON)
    report["bỏ khỏi đánh giá vì giống ảnh train"] = int(drop.sum())
    # Ảnh train mới có thể giống ảnh test DermNet: bỏ khỏi train để giữ đề thi DermNet sạch.
    held = old_e[(old.split != "train").to_numpy()]
    leak = np.concatenate([(emb[i : i + 1000] @ held.T).max(1) for i in range(0, len(emb), 1000)]) >= SAME_PERSON
    drop |= (new.split == "train").to_numpy() & leak
    report["bỏ khỏi train vì giống đề thi DermNet"] = int(((new.split == "train").to_numpy() & leak).sum())
    new = new[~drop].reset_index(drop=True)

    old_rows = pd.DataFrame({
        "path": old.path, "source": "dermnet", "dx": old.dx, "disease": old.disease, "split": old.split,
        "group": "d" + old.similarity_group.astype(str), "case": "", "label": [dermnet_label(p) for p in old.original_path], "extra": "{}",
    })
    new["dx"] = new.disease.map(GROUP)
    columns = old_rows.columns.tolist()
    full = pd.concat([old_rows, new[columns]], ignore_index=True)
    stats = full[full.disease != ""].groupby("disease").agg(n=("path", "size"), g=("group", "nunique"))
    enough = set(stats[(stats.n >= MIN_IMAGES) & (stats.g >= MIN_GROUPS)].index)
    report["bệnh đủ ảnh"] = len(enough)
    report["bệnh thiếu ảnh (chỉ học nhóm)"] = {k: int(v) for k, v in stats.n.items() if k not in enough}
    full["fine"] = full.disease.where(full.disease.isin(enough), "")
    full["sha256"] = [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in full.path]
    full = full.drop_duplicates("sha256").reset_index(drop=True)
    full["group_by"], full["image_type"] = "group", "clinical"
    assert full.groupby("group").split.nunique().max() == 1
    full.to_csv(root / "manifest.csv", index=False)
    report["tổng"] = full.split.value_counts().to_dict()
    report["theo bộ và tập"] = {s: g.split.value_counts().to_dict() for s, g in full.groupby("source")}
    report["nhóm bệnh"] = int(full.dx.nunique())
    report["da bình thường"] = int((full.dx == HEALTHY).sum())
    (root / "build-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True)
    parser.add_argument("--dermnet", required=True)
    parser.add_argument("--dermnet-copy", type=float, default=0.88)
    parser.add_argument("--seed", type=int, default=42)
    main(parser.parse_args())
