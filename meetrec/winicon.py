"""윈도우 트레이·설치 파일 아이콘 (마이크 모양). PIL로 그린다 — 이미지 파일 없이."""

from __future__ import annotations

IDLE = (52, 58, 64, 255)       # 대기: 진회색
REC = (220, 53, 69, 255)       # 녹음 중: 빨강
BUSY = (13, 110, 253, 255)     # 처리 중: 파랑


def draw(size: int = 64, color: tuple = IDLE):
    from PIL import Image, ImageDraw

    s = size / 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((1 * s, 1 * s, 63 * s, 63 * s), fill=color)
    w = max(1, round(4 * s))
    d.rounded_rectangle((24 * s, 11 * s, 40 * s, 37 * s), radius=8 * s, fill="white")
    d.arc((17 * s, 20 * s, 47 * s, 45 * s), start=0, end=180, fill="white", width=w)
    d.line((32 * s, 45 * s, 32 * s, 52 * s), fill="white", width=w)
    d.line((24 * s, 52 * s, 40 * s, 52 * s), fill="white", width=w)
    return img


def save_ico(path: str) -> None:
    """설치 파일·실행 파일용 .ico (여러 크기)."""
    img = draw(256)
    img.save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
