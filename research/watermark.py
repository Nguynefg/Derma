"""Xoá logo "©Dermnet.com" in giữa ảnh DermNet.

Logo luôn cùng cỡ điểm ảnh và nằm giữa ảnh. Mặt nạ watermark-mask.png (85x380) được lấy từ trung bình
phần chi tiết của 1.500 ảnh train cỡ 720x472: 255 = nét logo sáng hơn nền, 128 = viền tối, 0 = ngoài logo.
Ảnh có logo thì điểm khớp (score) cao; ảnh không có logo giữ nguyên.
"""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

_raw = np.asarray(Image.open(Path(__file__).with_name("watermark-mask.png")))
MASK = _raw > 0
SIGN = np.where(_raw == 255, 1.0, np.where(_raw == 128, -1.0, 0.0))
H, W = MASK.shape
MIN_SCORE = 2.0


def _origin(height, width):
    # Tâm logo nằm thấp hơn tâm ảnh 6 điểm ảnh (đo trên ảnh 720x472).
    return height // 2 + 6 - H // 2, width // 2 - W // 2


def score(image):
    gray = np.asarray(image.convert("L"), dtype=float)
    y, x = _origin(*gray.shape)
    if y < 0 or x < 0 or y + H > gray.shape[0] or x + W > gray.shape[1]:
        return 0.0
    patch = gray[y : y + H, x : x + W]
    return float(((patch - gaussian_filter(patch, 4)) * SIGN).sum() / MASK.sum())


def remove(image):
    """Trả về (ảnh, đã xoá hay chưa). Điểm ảnh của logo được lấp bằng trung bình mờ của vùng da xung quanh."""
    image = image.convert("RGB")
    if score(image) < MIN_SCORE:
        return image, False
    pixels = np.asarray(image, dtype=float)
    y, x = _origin(*pixels.shape[:2])
    mask = np.zeros(pixels.shape[:2])
    mask[y : y + H, x : x + W] = MASK
    keep = 1 - mask
    weight = gaussian_filter(keep, 5)[..., None] + 1e-6
    blurred = np.stack([gaussian_filter(pixels[..., c] * keep, 5) for c in range(3)], -1) / weight
    result = np.where(mask[..., None] > 0, blurred, pixels)
    return Image.fromarray(result.clip(0, 255).astype("uint8")), True
