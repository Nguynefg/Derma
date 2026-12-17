"""Tạo bộ dữ liệu v2: chia train / validation / test theo NHÓM ẢNH GIỐNG NHAU và xoá logo DermNet.

Vì sao: bộ v1 chỉ tách ảnh trùng y hệt (sha256). DermNet có nhiều ảnh chụp cùng một tổn thương của cùng
một người ở góc khác; ở v1 khoảng 45% ảnh test có ảnh gần như cùng người trong train, nên điểm test cao hơn
thực tế. Bộ dữ liệu không có mã người bệnh, nên ở đây gom nhóm bằng độ giống hình ảnh:

1. Vector đặc trưng của ConvNeXt-Tiny ImageNet (chưa từng học bộ ảnh này, nên không thiên vị).
2. Trong từng nhãn: gom cụm average linkage, cắt ở độ giống cosine 0,75 (không bị nối chuỗi như nối cặp).
3. Gộp thêm các nhóm có ảnh gần như y hệt (cosine >= 0,95), kể cả khác nhãn (DermNet xếp một ảnh vào 2 thư mục).
4. Chia theo nhóm, giữ tỉ lệ nhãn (StratifiedGroupKFold 5 phần: 3 train, 1 validation, 1 test).
5. Ảnh validation/test vẫn còn giống một ảnh train từ 0,88 trở lên thì bỏ khỏi bộ dữ liệu.
6. Xoá logo (watermark.py), lưu ảnh sạch vào cache/nologo; manifest trỏ tới ảnh sạch.

Chạy: python group_split.py --source artifacts/data/folder-audit-v1/manifest.csv --out artifacts/data/folder-audit-v2
"""

import argparse
import hashlib
import json
from pathlib import Path

from torch.utils.data import Dataset

GROUP_CUT, SAME_IMAGE, EVAL_PURGE = 0.75, 0.95, 0.88


class Plain(Dataset):
    def __init__(self, paths):
        from torchvision import transforms as T

        self.paths = paths
        self.t = T.Compose([T.Resize((224, 224)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        from PIL import Image, ImageOps

        with Image.open(self.paths[i]) as image:
            return self.t(ImageOps.exif_transpose(image).convert("RGB"))


def embed(paths):
    import numpy as np
    import torch
    from torch.utils.data import DataLoader
    from torchvision import models

    model = models.convnext_tiny(weights="DEFAULT")
    model.classifier[2] = torch.nn.Identity()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = model.eval().to(device)
    out = []
    with torch.inference_mode():
        for k, x in enumerate(DataLoader(Plain(paths), batch_size=64, num_workers=3)):
            out.append(torch.nn.functional.normalize(model(x.to(device)).float(), dim=1).cpu().numpy())
            if k % 50 == 0:
                print(f"  đặc trưng: {k * 64}/{len(paths)}", flush=True)
    return np.concatenate(out)


def main(args):
    import numpy as np
    import pandas as pd
    from PIL import Image
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from sklearn.model_selection import StratifiedGroupKFold

    from watermark import remove

    out = Path(args.out).resolve()
    if (out / "manifest.csv").exists():
        raise FileExistsError("Đã có manifest; dùng --out khác để giữ bộ cũ.")
    source = Path(args.source).resolve()
    frame = pd.read_csv(source)
    cache = out / "embeddings.npy"
    out.mkdir(parents=True, exist_ok=True)
    if cache.exists():
        emb = np.load(cache)
    else:
        emb = embed(frame.path.tolist())
        np.save(cache, emb)

    groups, next_id = np.zeros(len(frame), int), 0
    for _, idx in frame.groupby("dx").indices.items():
        labels = fcluster(linkage(emb[idx].astype(float), "average", metric="cosine"), 1 - GROUP_CUT, "distance")
        groups[idx] = labels + next_id
        next_id += labels.max() + 1
    rows, cols = [], []
    for start in range(0, len(emb), 2000):
        r, c = np.where(emb[start : start + 2000] @ emb.T >= SAME_IMAGE)
        rows.extend(groups[r + start])
        cols.extend(groups[c])
    _, merged = connected_components(
        coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(next_id, next_id)), directed=False
    )
    groups = merged[groups]

    folds = np.zeros(len(frame), int)
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=args.seed)
    for fold, (_, part) in enumerate(splitter.split(frame, frame.dx, groups)):
        folds[part] = fold
    split = np.where(folds == 0, "test", np.where(folds == 1, "validation", "train")).astype(object)
    train = np.where(split == "train")[0]
    drop = np.zeros(len(frame), bool)
    for part in ("validation", "test"):
        idx = np.where(split == part)[0]
        drop[idx[(emb[idx] @ emb[train].T).max(1) >= EVAL_PURGE]] = True

    result = frame.copy()
    result["original_path"], result["original_sha256"] = frame.path, frame.sha256
    result["split"], result["similarity_group"], result["group_by"] = split, groups, "similarity_group"
    result = result[~drop].reset_index(drop=True)
    assert result.groupby("similarity_group").split.nunique().max() == 1

    images = Path(args.cache).resolve() / "nologo"
    images.mkdir(parents=True, exist_ok=True)
    paths, hashes, cleaned = [], [], 0
    for k, row in enumerate(result.itertuples()):
        target = images / f"{row.original_sha256}.jpg"
        if not target.exists():
            with Image.open(row.original_path) as image:
                clean, changed = remove(image)
            clean.save(target, "JPEG", quality=95)
        else:
            changed = None
        cleaned += bool(changed)
        paths.append(str(target))
        hashes.append(hashlib.sha256(target.read_bytes()).hexdigest())
        if k % 2000 == 0:
            print(f"  xoá logo: {k}/{len(result)}", flush=True)
    result["path"], result["sha256"] = paths, hashes
    result.to_csv(out / "manifest.csv", index=False)
    summary = {
        "source_manifest_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "rule": {"group_cut": GROUP_CUT, "same_image": SAME_IMAGE, "eval_purge": EVAL_PURGE, "seed": args.seed},
        "dropped_from_evaluation": int(drop.sum()),
        "counts": result.split.value_counts().to_dict(),
        "groups": int(result.similarity_group.nunique()),
        "logo_removed_this_run": cleaned,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--cache", default=str(here / "cache"))
    parser.add_argument("--seed", type=int, default=42)
    main(parser.parse_args())
