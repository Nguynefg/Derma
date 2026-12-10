"""Tạo ảnh nhỏ cho thẻ bài viết.

Ảnh minh họa gốc rộng 1672px nhưng trên thẻ chỉ hiển thị khoảng 300-480px.
Script này tạo bản rộng 640px vào thư mục w640/ cạnh ảnh gốc; giao diện dùng srcset
để trình duyệt tự chọn bản vừa đủ. Chạy lại an toàn: ảnh đã có và mới hơn gốc thì bỏ qua.

    python scripts/content/make_thumbs.py  (hoặc bấm đúp scripts\make-thumbs.cmd)
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "frontend" / "public" / "assets" / "library" / "illustrations"
OUT = SRC / "w640"
WIDTH = 640
QUALITY = 80


def main() -> int:
    OUT.mkdir(exist_ok=True)
    made = skipped = 0
    before = after = 0
    for src in sorted(SRC.glob("*.webp")):
        dst = OUT / src.name
        before += src.stat().st_size
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            skipped += 1
            after += dst.stat().st_size
            continue
        with Image.open(src) as im:
            im = im.convert("RGB")
            if im.width > WIDTH:
                im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
            im.save(dst, "WEBP", quality=QUALITY, method=6)
        made += 1
        after += dst.stat().st_size
    print(f"Tạo mới {made} ảnh, bỏ qua {skipped} ảnh đã có.")
    print(f"Tổng dung lượng: gốc {before / 1e6:.1f} MB -> bản 640px {after / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
