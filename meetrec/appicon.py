"""앱 아이콘 그리기 (AppKit, 파일 없이 코드로).

평상시: 남색 바탕에 흰 마이크 / 녹음 중: 빨간 바탕에 흰 마이크.
install.sh가 write_icns()로 .icns를 만들어 앱 번들에 넣고, 앱은 녹음 상태에 따라 image()로 Dock 아이콘을 바꾼다.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from AppKit import (
    NSBezierPath,
    NSBitmapImageRep,
    NSCalibratedRGBColorSpace,
    NSColor,
    NSCompositingOperationSourceOver,
    NSFontWeightSemibold,
    NSGradient,
    NSGraphicsContext,
    NSImage,
    NSImageSymbolConfiguration,
    NSMakeRect,
    NSZeroRect,
)

# (위쪽 색, 아래쪽 색)
PALETTES = {
    "idle": ((0.30, 0.38, 0.78), (0.12, 0.16, 0.40)),
    "recording": ((0.98, 0.36, 0.33), (0.78, 0.09, 0.14)),
}

_PNG = 4  # NSBitmapImageFileTypePNG


def _rgb(c):
    return NSColor.colorWithCalibratedRed_green_blue_alpha_(c[0], c[1], c[2], 1.0)


def render(size: int, state: str = "idle") -> NSBitmapImageRep:
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, size, size, 8, 4, True, False, NSCalibratedRGBColorSpace, 0, 0
    )
    ctx = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(ctx)
    try:
        s = float(size)
        # macOS 아이콘 격자: 1024 캔버스에 824 크기 둥근 사각형(사방 100 여백)
        inset = s * 100 / 1024
        side = s - 2 * inset
        radius = side * 0.2237
        path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(NSMakeRect(inset, inset, side, side), radius, radius)
        top, bottom = PALETTES.get(state, PALETTES["idle"])
        NSGradient.alloc().initWithStartingColor_endingColor_(_rgb(bottom), _rgb(top)).drawInBezierPath_angle_(path, 90)

        symbol = NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.fill", None)
        if symbol is not None:
            conf = NSImageSymbolConfiguration.configurationWithPointSize_weight_(side * 0.42, NSFontWeightSemibold)
            conf = conf.configurationByApplyingConfiguration_(
                NSImageSymbolConfiguration.configurationWithPaletteColors_([NSColor.whiteColor()])
            )
            symbol = symbol.imageWithSymbolConfiguration_(conf)
            w, h = symbol.size().width, symbol.size().height
            target_h = side * 0.50
            target_w = w * target_h / h
            dst = NSMakeRect((s - target_w) / 2, (s - target_h) / 2, target_w, target_h)
            symbol.drawInRect_fromRect_operation_fraction_(dst, NSZeroRect, NSCompositingOperationSourceOver, 1.0)
    finally:
        NSGraphicsContext.restoreGraphicsState()
    return rep


def image(size: int = 512, state: str = "idle") -> NSImage:
    img = NSImage.alloc().initWithSize_((size, size))
    img.addRepresentation_(render(size, state))
    return img


def write_png(path: Path, size: int = 512, state: str = "idle") -> Path:
    render(size, state).representationUsingType_properties_(_PNG, {}).writeToFile_atomically_(str(path), True)
    return Path(path)


def write_icns(path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "AppIcon.iconset"
        iconset.mkdir()
        for base in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                suffix = "@2x" if scale == 2 else ""
                write_png(iconset / f"icon_{base}x{base}{suffix}.png", base * scale)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(path)], check=True)
    return path


if __name__ == "__main__":
    import sys

    out = Path(sys.argv[1] if len(sys.argv) > 1 else "resources/AppIcon.icns")
    print(write_icns(out))
