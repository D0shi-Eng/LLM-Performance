"""أيقونة التطبيق مرسومة برمجيًا: مربع زجاجي متدرج (مرجاني ← بنفسجي) وعليه عدّاد أداء.

الرسم يتم بدقة 1024 ثم يُصغّر بفلتر LANCZOS، فتبقى الحواف ناعمة في كل الأحجام
(شريط المهام 16px وحتى 256px) دون ملفات ثنائية في المستودع.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

_CANVAS = 1024
_CORAL = (255, 125, 107)
_ROSE = (233, 80, 91)
_VIOLET = (124, 92, 246)
_WHITE = (255, 255, 255)
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

# قوس العدّاد: من 210° إلى -30° (مقاس عكس عقارب الساعة)، والإبرة عند ثلاثة أرباعه
_ARC_START, _ARC_END = 150, 390
_NEEDLE_FRACTION = 0.78


def draw_icon(size: int) -> Image.Image:
    canvas = Image.new("RGBA", (_CANVAS, _CANVAS), (0, 0, 0, 0))
    canvas.alpha_composite(_gradient_squircle())
    canvas.alpha_composite(_glass_highlight())
    _draw_gauge(ImageDraw.Draw(canvas))
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def write_ico(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    draw_icon(256).save(path, format="ICO", sizes=ICO_SIZES)
    return path


def _gradient_squircle() -> Image.Image:
    gradient = Image.new("RGBA", (_CANVAS, _CANVAS))
    pixels = gradient.load()
    for y in range(_CANVAS):
        for x in range(0, _CANVAS, 4):
            # تدرج قطري ثلاثي: مرجاني أعلى اليسار ← وردي ← بنفسجي أسفل اليمين
            t = (x + y) / (2 * _CANVAS)
            color = _mix(_CORAL, _ROSE, t * 2) if t < 0.5 else _mix(_ROSE, _VIOLET, (t - 0.5) * 2)
            for dx in range(4):
                pixels[x + dx, y] = (*color, 255)
    mask = Image.new("L", (_CANVAS, _CANVAS), 0)
    ImageDraw.Draw(mask).rounded_rectangle((40, 40, 984, 984), radius=230, fill=255)
    gradient.putalpha(mask)
    return gradient


def _glass_highlight() -> Image.Image:
    layer = Image.new("RGBA", (_CANVAS, _CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.ellipse((-120, -420, 1000, 470), fill=(255, 255, 255, 46))
    clip = Image.new("L", (_CANVAS, _CANVAS), 0)
    ImageDraw.Draw(clip).rounded_rectangle((40, 40, 984, 984), radius=230, fill=255)
    layer.putalpha(Image.composite(layer.getchannel("A"), clip, clip))
    return layer.filter(ImageFilter.GaussianBlur(6))


def _draw_gauge(draw: ImageDraw.ImageDraw) -> None:
    box = (212, 232, 812, 832)
    # المسار الكامل باهت، والجزء المنجز أبيض صلب
    draw.arc(box, _ARC_START, _ARC_END, fill=(255, 255, 255, 90), width=70)
    done = _ARC_START + (_ARC_END - _ARC_START) * _NEEDLE_FRACTION
    draw.arc(box, _ARC_START, done, fill=(*_WHITE, 255), width=70)
    for end in (_ARC_START, done):
        _round_cap(draw, box, end, 35)

    center = (512, 532)
    angle = math.radians(done)
    tip = (center[0] + 230 * math.cos(angle), center[1] + 230 * math.sin(angle))
    draw.line((center, tip), fill=(*_WHITE, 255), width=44)
    draw.ellipse(
        (center[0] - 62, center[1] - 62, center[0] + 62, center[1] + 62), fill=(*_WHITE, 255)
    )
    draw.ellipse(
        (center[0] - 26, center[1] - 26, center[0] + 26, center[1] + 26), fill=(*_ROSE, 255)
    )

    # ثلاثة أعمدة صغيرة أسفل العدّاد ترمز لقياس الأداء
    for index, height in enumerate((70, 110, 150)):
        left = 402 + index * 82
        draw.rounded_rectangle((left, 850 - height, left + 56, 850), radius=18, fill=(*_WHITE, 235))


def _round_cap(
    draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], degrees: float, r: int
) -> None:
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    radius = (box[2] - box[0]) / 2 - 35
    x = cx + radius * math.cos(math.radians(degrees))
    y = cy + radius * math.sin(math.radians(degrees))
    draw.ellipse((x - r, y - r, x + r, y + r), fill=(*_WHITE, 255))


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )
