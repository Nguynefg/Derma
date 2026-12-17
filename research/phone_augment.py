"""Biến ảnh phòng khám thành giống ảnh người dùng tự chụp: chụp xa, nền lộn xộn, ánh sáng vàng/tối, mờ, nén.

- PhoneAugment: dùng khi train, ngẫu nhiên, nhiều kiểu nền.
- mix: MixUp/CutMix cho cả lô khi train.
- phone_view: dùng khi chấm validation, cố định theo số thứ tự ảnh để mọi mô hình gặp đúng cùng một bộ ảnh.
"""

import io
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CONDITIONS = ("far60", "far40", "warm_dim", "blur_jpeg")


def jpeg(image, quality):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=quality)
    return Image.open(buffer).convert("RGB")


def relight(image, gains, gamma=1.0):
    scale = np.arange(256) / 255.0
    table = np.concatenate([np.clip(scale**gamma * g * 255, 0, 255) for g in gains]).astype("uint8")
    return image.point(table.tolist())


def far(image, share):
    """Ảnh gốc chỉ còn chiếm `share` mỗi chiều; phần còn lại là viền ảnh kéo dài rồi làm mờ."""
    w, h = image.size
    iw, ih = max(1, round(w * share)), max(1, round(h * share))
    small = image.resize((iw, ih), Image.BICUBIC)
    x, y = (w - iw) // 2, (h - ih) // 2
    pixels = np.pad(np.asarray(small), ((y, h - ih - y), (x, w - iw - x), (0, 0)), mode="edge")
    canvas = Image.fromarray(pixels).filter(ImageFilter.GaussianBlur(max(w, h) * 0.02))
    canvas.paste(small, (x, y))
    return canvas


def phone_view(image, condition):
    if condition == "far60":
        return far(image, 0.6)
    if condition == "far40":
        return far(image, 0.4)
    if condition == "warm_dim":
        return relight(image, (0.80, 0.69, 0.53))
    if condition == "blur_jpeg":
        return jpeg(image.filter(ImageFilter.GaussianBlur(min(image.size) * 0.006)), 40)
    raise ValueError(condition)


class PhoneAugment:
    """Trả về (ảnh, đã thu nhỏ vào khung chưa). Ảnh đã thu nhỏ thì không được cắt ngẫu nhiên nữa kẻo mất tổn thương."""

    def __init__(self, far_p=0.35, light_p=0.35, blur_p=0.25):
        self.far_p, self.light_p, self.blur_p = far_p, light_p, blur_p

    @staticmethod
    def background(image, size):
        w, h = size
        kind = random.random()
        if kind < 0.35:
            # Một góc ảnh phóng to và làm mờ mạnh: giống da hoặc vải ở xa, ngoài vùng lấy nét.
            cw, ch = max(8, image.width // 4), max(8, image.height // 4)
            x = random.choice([0, image.width - cw])
            y = random.choice([0, image.height - ch])
            back = image.crop((x, y, x + cw, y + ch)).resize((w, h), Image.BILINEAR)
            return back.filter(ImageFilter.GaussianBlur(w * random.uniform(0.01, 0.05)))
        # Mặt phẳng có vân (bàn gỗ, sàn, vải) hoặc chuyển màu, kèm vài vật thể hình khối.
        base = np.array([random.randint(15, 235) for _ in range(3)], dtype=float)
        if random.random() < 0.6:
            base = base.mean() + (base - base.mean()) * 0.3
        ramp = np.linspace(-1, 1, w)[None, :, None] * random.uniform(-50, 50)
        ramp = ramp + np.linspace(-1, 1, h)[:, None, None] * random.uniform(-50, 50)
        grain = np.random.normal(0, random.uniform(2, 22), (h, 1 if random.random() < 0.4 else w, 1))
        back = Image.fromarray(np.clip(base + ramp + grain, 0, 255).astype("uint8") if grain.shape[1] == w
                               else np.clip(np.broadcast_to(base + ramp + grain, (h, w, 3)), 0, 255).astype("uint8"))
        draw = ImageDraw.Draw(back)
        for _ in range(random.randint(0, 4)):
            x, y = random.randint(-w // 4, w), random.randint(-h // 4, h)
            box = (x, y, x + random.randint(w // 8, w), y + random.randint(h // 8, h))
            color = tuple(random.randint(0, 255) for _ in range(3))
            (draw.rectangle if random.random() < 0.6 else draw.ellipse)(box, fill=color)
        back = back.rotate(random.uniform(-40, 40), resample=Image.BILINEAR, expand=False,
                           fillcolor=tuple(int(v) for v in np.clip(base, 0, 255)))
        return back.filter(ImageFilter.GaussianBlur(random.uniform(0.5, 6)))

    def zoom_out(self, image):
        w, h = image.size
        share = random.uniform(0.35, 0.85)
        iw, ih = max(1, round(w * share)), max(1, round(h * share))
        small = image.resize((iw, ih), Image.BICUBIC)
        x, y = random.randint(0, w - iw), random.randint(0, h - ih)
        if random.random() < 0.35:
            canvas = far(image, share)
            x, y = (w - iw) // 2, (h - ih) // 2
        else:
            canvas = self.background(image, (w, h))
        # Viền mềm, nhiều hình dạng, để mô hình không học mẹo "có khung chữ nhật".
        mask = Image.new("L", (iw, ih), 0)
        draw, inset = ImageDraw.Draw(mask), round(min(iw, ih) * 0.04)
        box = (inset, inset, iw - inset - 1, ih - inset - 1)
        if random.random() < 0.5:
            draw.rounded_rectangle(box, radius=round(min(iw, ih) * random.uniform(0, 0.4)), fill=255)
        else:
            draw.rectangle(box, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(inset * random.uniform(0.2, 1.0)))
        canvas.paste(small, (x, y), mask)
        return canvas

    def __call__(self, image):
        zoomed = random.random() < self.far_p
        if zoomed:
            image = self.zoom_out(image)
        if random.random() < self.light_p:
            level, warm = random.uniform(0.6, 1.15), random.uniform(-0.12, 0.38)
            gains = (level, level * (1 - 0.35 * max(warm, 0)), level * (1 - warm))
            image = relight(image, gains, random.uniform(0.75, 1.4))
        if random.random() < self.blur_p:
            image = image.filter(ImageFilter.GaussianBlur(min(image.size) * random.uniform(0.001, 0.008)))
            image = jpeg(image, random.randint(30, 85))
        return image, zoomed


def mix(x, y):
    """MixUp hoặc CutMix cho một nửa số lô. Trả về (ảnh, nhãn a, nhãn b, tỉ lệ của a)."""
    import torch

    if random.random() >= 0.5:
        return x, y, y, 1.0
    order = torch.randperm(len(x), device=x.device)
    if random.random() < 0.5:
        lam = float(np.random.beta(0.2, 0.2))
        return x * lam + x[order] * (1 - lam), y, y[order], lam
    lam = float(np.random.beta(1.0, 1.0))
    h, w = x.shape[2:]
    ch, cw = int(h * math.sqrt(1 - lam)), int(w * math.sqrt(1 - lam))
    cy, cx = random.randrange(h), random.randrange(w)
    y1, y2 = max(0, cy - ch // 2), min(h, cy + ch // 2)
    x1, x2 = max(0, cx - cw // 2), min(w, cx + cw // 2)
    x = x.clone()
    x[:, :, y1:y2, x1:x2] = x[order][:, :, y1:y2, x1:x2]
    return x, y, y[order], 1 - (y2 - y1) * (x2 - x1) / (h * w)
