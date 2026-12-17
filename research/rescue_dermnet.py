"""Lấy lại ảnh DermNet bị folder-audit-v1 bỏ vì cùng một ảnh nằm ở hai thư mục nhóm bệnh.

Thư mục mâu thuẫn nhưng tên tệp vẫn ghi rõ bệnh (molluscum-contagiosum, alopecia-areata, ...), nên v6 lấy bệnh
theo tên tệp. Ảnh được xóa logo rồi ghi vào Data-v6 như một nguồn riêng tên dermnet_extra; ảnh gốc không bị đụng tới.
Ảnh của bộ bd chép từ DermNet cũng được xóa logo để mô hình không học theo logo.

Chạy: python rescue_dermnet.py --raw F:/Dowloads/Data --data F:/Dowloads/Data-v6 --audit artifacts/data/folder-audit-v1/manifest.csv
"""

import argparse
import csv
import hashlib
from pathlib import Path

from build_v6 import dermnet_label


def main(args):
    import numpy as np
    import pandas as pd
    from PIL import Image

    from watermark import remove

    root, known = Path(args.data), set(pd.read_csv(args.audit).sha256)
    out = root / "images" / "dermnet_extra"
    out.mkdir(parents=True, exist_ok=True)
    found, paths = {}, {}
    for p in sorted(Path(args.raw).rglob("*.jpg")):
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest not in known:
            found.setdefault(digest, set()).add(dermnet_label(p))
            paths[digest] = p
    rows = [(digest, names.pop()) for digest, names in found.items() if len(names) == 1 and "" not in names]
    with open(root / "index" / "dermnet_extra.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "file", "label", "case", "extra", "width", "height"])
        for digest, label in rows:
            image, _ = remove(Image.open(paths[digest]))
            image.save(out / f"{digest[:20]}.jpg", quality=92)
            w.writerow(["dermnet_extra", f"{digest[:20]}.jpg", label, "", "{}", *image.size])
    print("Lấy lại:", len(rows), "ảnh DermNet")
    cleaned = 0
    for p in (root / "images" / "bd").glob("*.jpg"):
        with Image.open(p) as im:
            image, changed = remove(im)
        if changed:
            image.save(p, quality=92)
            cleaned += 1
    print("Xóa logo trong bộ bd:", cleaned)
    cache = root / "embeddings.npz"
    if cache.exists():
        s = np.load(cache)
        keep = np.array([not k.startswith("bd/") for k in s["key"]])
        np.savez(cache, key=s["key"][keep], emb=s["emb"][keep])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--data", required=True)
    parser.add_argument("--audit", required=True)
    main(parser.parse_args())
