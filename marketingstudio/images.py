"""Promotional images: key art, thumbnails, capsules, icons, logos and store screenshots.

Two content classes are kept apart and recorded on every file:
  promotional_illustration  drawn here from shapes and colours of the game; it is not a picture of the game
  gameplay_composite        a real captured frame with captions or framing added
Every size is laid out again for its shape; no image is made by stretching another one.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageStat

from . import platforms
from .common import StudioError, font, font_for, read_json, write_json

NEEDED_COLORS = ("background", "primary", "secondary", "boss", "turret", "text", "accent")


def load_brand(path: Path | str) -> dict[str, Any]:
    brand = read_json(path)
    missing = [c for c in NEEDED_COLORS if c not in brand.get("colors", {})]
    if missing or not brand.get("title"):
        raise StudioError("BAD_BRAND_PROFILE", f"the brand profile needs a title and the colours {', '.join(NEEDED_COLORS)}", "validation", missing=missing)
    return brand


def rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def luminance(color) -> float:
    channel = lambda c: c / 3294.6 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * channel(color[0]) + 0.7152 * channel(color[1]) + 0.0722 * channel(color[2])


def contrast_ratio(a, b) -> float:
    """WCAG contrast ratio, 1 to 21."""
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --- drawing ----------------------------------------------------------------------------------------------------

class Canvas:
    """An image with a note of where its text went, so that readability can be measured afterwards."""

    def __init__(self, size: tuple[int, int], brand: dict, background: str | None = None):
        self.brand = brand
        self.colors = {k: rgb(v) for k, v in brand["colors"].items()}
        self.image = Image.new("RGB", size, rgb(background) if background else self.colors["background"])
        self.texts: list[dict[str, Any]] = []
        self.w, self.h = size

    def vignette(self, center: tuple[float, float], color, strength: float = 0.5):
        """A soft pool of light behind the subject."""
        layer = Image.new("RGB", (160, 160), (0, 0, 0))
        d = ImageDraw.Draw(layer)
        for i in range(80, 0, -4):
            f = strength * (1 - i / 80) ** 1.4
            d.ellipse([80 - i, 80 - i, 80 + i, 80 + i], fill=tuple(int(c * f) for c in color))
        side = int(max(self.w, self.h) * 1.5)
        big = Image.new("RGB", self.image.size, (0, 0, 0))
        big.paste(layer.resize((side, side), Image.BICUBIC), (int(center[0] * self.w - side / 2), int(center[1] * self.h - side / 2)))
        self.image = ImageChops.screen(self.image, big)

    def glow(self, draw_fn, radius: float, color, passes: int = 2):
        """Draw a shape, then add its blurred copy as light and the sharp shape on top."""
        mask = Image.new("L", self.image.size, 0)
        draw_fn(ImageDraw.Draw(mask))
        small = (max(1, self.w // 4), max(1, self.h // 4))
        halo = mask.resize(small, Image.BILINEAR).filter(ImageFilter.GaussianBlur(max(1, radius / 4))).resize(self.image.size, Image.BILINEAR)
        light = Image.new("RGB", self.image.size, color)
        black = Image.new("RGB", self.image.size, (0, 0, 0))
        for _ in range(passes):
            self.image = ImageChops.screen(self.image, Image.composite(light, black, halo))
        self.image.paste(light, (0, 0), mask)

    def beam(self, start, end, width: float):
        """The game's laser: one straight beam from the emitter to the enemy; more beams only make it wider."""
        self.glow(lambda d: d.line([start, end], fill=255, width=max(1, int(width))), width * 1.2, self.colors["primary"], 1)
        self.glow(lambda d: d.line([start, end], fill=255, width=max(1, int(width * 0.34))), width * 0.4, (236, 253, 255), 1)

    def enemy(self, center, radius: float, boss: bool = False):
        color = self.colors["boss" if boss else "secondary"]
        x, y = center
        self.glow(lambda d: d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=255), radius * 0.5, color, 1)

    def emitter(self, center, width: float):
        """The turret of the game: a flat grey block with its muzzle."""
        x, y = center
        h = width * 0.43
        d = ImageDraw.Draw(self.image)
        d.rectangle([x - width / 2, y - h / 2, x + width / 2, y + h / 2], fill=self.colors["turret"])
        d.rectangle([x - width / 2, y - h / 2, x + width / 2, y - h / 2 + max(1, h * 0.14)], fill=tuple(min(255, c + 40) for c in self.colors["turret"]))

    def scrim(self, box, opacity: float = 0.6):
        """Darken the area behind text."""
        mask = Image.new("L", self.image.size, 0)
        ImageDraw.Draw(mask).rectangle(box, fill=int(255 * opacity))
        mask = mask.filter(ImageFilter.GaussianBlur(min(self.w, self.h) * 0.03))
        self.image = Image.composite(Image.new("RGB", self.image.size, self.colors["background"]), self.image, mask)

    def text(self, text: str, box: tuple[float, float, float, float], *, lang: str = "en", color: str = "text",
             max_lines: int = 2, align: str = "center", valign: str = "middle", role: str = "title", stroke: bool = True,
             weight: str = "bold"):
        """Fit text into a box: the largest size at which it fits in max_lines."""
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(self.image)
        low, high, best = 6, int(y1 - y0), None
        while low <= high:
            size = (low + high) // 2
            face = font_for(text, size, lang, weight)
            lines = wrap(d, text, face, x1 - x0, lang)
            line_h = size * 1.16
            if len(lines) <= max_lines and len(lines) * line_h <= y1 - y0 and all(d.textlength(l, font=face) <= x1 - x0 for l in lines):
                best, low = (size, face, lines, line_h), size + 1
            else:
                high = size - 1
        if not best:
            raise StudioError("TEXT_DOES_NOT_FIT", f"'{text}' does not fit into {int(x1 - x0)}x{int(y1 - y0)} px", "validation")
        size, face, lines, line_h = best
        total = line_h * len(lines)
        y = y0 if valign == "top" else y1 - total if valign == "bottom" else y0 + (y1 - y0 - total) / 2
        fill = self.colors[color]
        widest = max(d.textlength(l, font=face) for l in lines)
        left = x0 if align == "left" else x0 + (x1 - x0 - widest) / 2
        area = [int(left), int(y), int(min(self.w, left + widest)), int(min(self.h, y + total))]
        behind = tuple(int(v) for v in ImageStat.Stat(self.image.crop(area)).mean)
        for line in lines:
            length = d.textlength(line, font=face)
            x = x0 if align == "left" else x0 + (x1 - x0 - length) / 2
            d.text((x, y), line, font=face, fill=fill, stroke_width=max(1, size // 16) if stroke else 0, stroke_fill=(5, 6, 10))
            y += line_h
        self.texts.append({"text": text, "role": role, "font_px": size, "lines": len(lines), "box": area,
                           "contrast_ratio": round(contrast_ratio(fill, behind), 2)})

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() in (".jpg", ".jpeg"):
            self.image.save(path, quality=93, subsampling=0)
        else:
            self.image.save(path, optimize=True)
        return path


def wrap(draw: ImageDraw.ImageDraw, text: str, face, width: float, lang: str) -> list[str]:
    """Words for Latin and Korean; characters for Chinese and Japanese, which have no spaces."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        units = list(paragraph) if lang in ("zh-CN", "zh-TW", "ja") else paragraph.split(" ")
        glue = "" if lang in ("zh-CN", "zh-TW", "ja") else " "
        current = ""
        for unit in units:
            candidate = f"{current}{glue}{unit}" if current else unit
            if current and draw.textlength(candidate, font=face) > width and unit not in "，。、！？：；":
                lines.append(current)
                current = unit
            else:
                current = candidate
        lines.append(current)
    return lines


# --- compositions -------------------------------------------------------------------------------------------------

def scene(c: Canvas, turret: tuple[float, float], enemy: tuple[float, float], *, scale: float = 1.0, boss: bool = False, beam: float = 1.0):
    """Turret, beam and enemy at relative positions; scale is relative to the short side."""
    unit = min(c.w, c.h) * scale
    t, e = (turret[0] * c.w, turret[1] * c.h), (enemy[0] * c.w, enemy[1] * c.h)
    c.vignette(enemy, c.colors["boss" if boss else "secondary"], 0.42)
    muzzle = (t[0], t[1] - unit * 0.06)
    c.enemy(e, unit * 0.17, boss)
    c.beam(muzzle, e, unit * 0.035 * beam)          # the game draws a thin beam and no sparks
    c.emitter(t, unit * 0.3)


def key_art(brand: dict, size: tuple[int, int], *, title: bool = True, tagline: str | None = None, lang: str = "en",
            boss: bool = True) -> Canvas:
    """One composition per shape family."""
    c = Canvas(size, brand)
    ratio = c.w / c.h
    name = brand["title"].upper()
    if ratio >= 2.6:                                                   # hero banner: art only, the subject in the middle
        scene(c, (0.3, 0.8), (0.64, 0.34), scale=0.95, boss=boss, beam=1.2)
        return c
    if ratio >= 1.25:                                                  # landscape: subject right and above, name lower left
        scene(c, (0.68, 0.86), (0.82, 0.3), scale=1.0, boss=boss)
        if title:
            c.scrim([0, c.h * 0.24, c.w * 0.56, c.h * 0.86], 0.5)
            c.text(name, (c.w * 0.055, c.h * 0.24, c.w * 0.55, c.h * (0.68 if tagline else 0.76)), lang=lang, align="left")
            if tagline:
                c.text(tagline, (c.w * 0.055, c.h * 0.7, c.w * 0.55, c.h * 0.84), lang=lang, align="left", color="accent", role="tagline", max_lines=1)
    else:                                                              # portrait and square: subject above, name below
        scene(c, (0.3, 0.63), (0.66, 0.24), scale=0.95, boss=boss)
        if title:
            c.scrim([0, c.h * 0.68, c.w, c.h * 0.97], 0.55)
            c.text(name, (c.w * 0.07, c.h * 0.68, c.w * 0.93, c.h * (0.87 if tagline else 0.94)), lang=lang)
            if tagline:
                c.text(tagline, (c.w * 0.07, c.h * 0.88, c.w * 0.93, c.h * 0.95), lang=lang, color="accent", role="tagline", max_lines=1)
    return c


def small_capsule(brand: dict, size: tuple[int, int]) -> Canvas:
    """The name has to be readable at 120x45, so it fills the capsule and the art stays behind it."""
    c = Canvas(size, brand)
    scene(c, (0.08, 0.88), (0.9, 0.22), scale=1.0, boss=True, beam=1.3)
    c.scrim([0, 0, c.w, c.h], 0.35)
    c.text(brand["title"].upper(), (c.w * 0.05, c.h * 0.06, c.w * 0.95, c.h * 0.94))
    return c


def logo(brand: dict, size: tuple[int, int], *, variant: str = "color", stacked: bool = False) -> Image.Image:
    """Wordmark with a beam underline on a transparent background."""
    w, h = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    name = brand["title"].upper()
    text = name.replace(" ", "\n") if stacked else name
    fill = (255, 255, 255) if variant != "dark" else rgb(brand["colors"]["background"])
    size_px = h
    while size_px > 8:
        face = font(size_px)
        box = d.multiline_textbbox((0, 0), text, font=face, spacing=size_px * 0.05, align="center")
        if box[2] - box[0] <= w * 0.9 and box[3] - box[1] <= h * 0.66:
            break
        size_px -= 4
    x, y = (w - (box[2] - box[0])) / 2 - box[0], h * 0.42 - (box[3] - box[1]) / 2 - box[1]
    d.multiline_text((x, y), text, font=face, fill=fill, spacing=size_px * 0.05, align="center")
    beam_y = y + box[3] + size_px * 0.24
    beam_color = rgb(brand["colors"]["primary"]) if variant == "color" else fill
    d.rounded_rectangle([x + box[0], beam_y, x + box[2], beam_y + size_px * 0.09], radius=size_px * 0.045, fill=beam_color)
    return layer


def app_icon(brand: dict, size: int) -> Canvas:
    """No text: an icon has to read at 48 px."""
    c = Canvas((size, size), brand)
    scene(c, (0.28, 0.78), (0.66, 0.34), scale=1.45, boss=False, beam=1.5)
    return c


def thumbnails(brand: dict, out: Path, headlines: dict[str, str], frames: dict[str, Path],
               lang: str = "en", size: tuple[int, int] = (3840, 2160)) -> list[tuple[str, str, Canvas, str]]:
    """Different ideas, not different colours of one. Returns (name, concept, canvas, content class)."""
    w, h = size
    made: list[tuple[str, str, Canvas, str]] = []

    c = Canvas(size, brand)
    scene(c, (0.12, 0.88), (0.77, 0.36), scale=1.15, beam=1.8)
    c.scrim([0, 0, w * 0.6, h * 0.42], 0.55)
    c.text(headlines["power"], (w * 0.04, h * 0.04, w * 0.58, h * 0.4), lang=lang, align="left")
    made.append(("thumb_power", "power_fantasy", c, "promotional_illustration"))

    c = Canvas(size, brand)
    scene(c, (0.3, 0.92), (0.68, 0.55), scale=1.2, boss=True, beam=1.1)
    c.scrim([0, 0, w, h * 0.3], 0.5)
    c.text(headlines["challenge"], (w * 0.05, h * 0.03, w * 0.95, h * 0.28), lang=lang, max_lines=1)
    made.append(("thumb_challenge", "challenge", c, "promotional_illustration"))

    if {"early", "late"} <= frames.keys():
        c = Canvas(size, brand)
        for i, key in enumerate(("early", "late")):
            with Image.open(frames[key]) as shot:
                crop = shot.convert("RGB").crop((0, 0, int(shot.width * 0.66), shot.height))
            half = (w // 2, int(h * 0.76))
            scale = max(half[0] / crop.width, half[1] / crop.height)
            crop = crop.resize((math.ceil(crop.width * scale), math.ceil(crop.height * scale)), Image.LANCZOS)
            c.image.paste(crop.crop((0, 0, half[0], half[1])), (i * w // 2, h - half[1]))
        ImageDraw.Draw(c.image).line([(w / 2, h * 0.24), (w / 2, h)], fill=c.colors["accent"], width=max(4, w // 240))
        c.text(headlines["transformation"], (w * 0.05, h * 0.02, w * 0.95, h * 0.21), lang=lang, max_lines=1)
        made.append(("thumb_progression", "transformation", c, "gameplay_composite"))

    if "growth" in frames:
        with Image.open(frames["growth"]) as shot:
            base = shot.convert("RGB").resize(size, Image.LANCZOS)
        c = Canvas(size, brand)
        c.image = ImageEnhance.Contrast(base).enhance(1.08)
        c.scrim([0, h * 0.87, w * 0.66, h], 0.85)                 # below the emitter, so the caption covers no gameplay
        c.text(headlines["gameplay"], (w * 0.03, h * 0.87, w * 0.64, h * 0.99), lang=lang, align="left", max_lines=1)
        made.append(("thumb_gameplay", "satisfaction", c, "gameplay_composite"))

    out.mkdir(parents=True, exist_ok=True)
    return made


def store_screenshot(brand: dict, frame: Path, caption: str, size: tuple[int, int], *, lang: str = "en", crop_play: bool = False) -> Canvas:
    """A real frame under a caption. The frame is never redrawn; `crop_play` keeps only the play area (left 66%)."""
    w, h = size
    c = Canvas(size, brand)
    with Image.open(frame) as shot:
        shot = shot.convert("RGB")
    if crop_play:
        shot = shot.crop((0, 0, int(shot.width * 0.66), shot.height))
    band = int(h * (0.2 if w > h else 0.24))
    area_w, area_h = int(w * 0.94), h - band - int(h * 0.05)
    scale = min(area_w / shot.width, area_h / shot.height)
    shot = shot.resize((int(shot.width * scale), int(shot.height * scale)), Image.LANCZOS)
    x, y = (w - shot.width) // 2, band + (h - band - shot.height) // 2
    c.vignette((0.5, 0.6), c.colors["accent"], 0.16)
    c.image.paste(shot, (x, y))
    ImageDraw.Draw(c.image).rectangle([x - 3, y - 3, x + shot.width + 2, y + shot.height + 2], outline=c.colors["accent"], width=3)
    c.text(caption, (w * 0.05, h * 0.025, w * 0.95, band - h * 0.02), lang=lang, max_lines=2)
    return c


def readability(c: Canvas, display: tuple[int, int] = (168, 94)) -> dict[str, Any]:
    """How the image holds up when shown small (default: a video list thumbnail)."""
    if (c.h > c.w) != (display[1] > display[0]):                       # a tall picture is shown in a tall slot
        display = (display[1], display[0])
    scale = min(display[0] / c.w, display[1] / c.h)
    titles = [t for t in c.texts if t["role"] == "title"]
    result: dict[str, Any] = {"display_size": [round(c.w * scale), round(c.h * scale)]}
    issues = []
    if titles:
        t = titles[0]
        result["title_px_at_display"] = round(t["font_px"] * scale, 1)
        result["title_contrast_ratio"] = t["contrast_ratio"]
        if result["title_px_at_display"] < 9:
            issues.append({"state": "WARNING", "code": "SMALL_TEXT", "message": f"the title is {result['title_px_at_display']} px high at {result['display_size']}"})
        if t["contrast_ratio"] < 4.5:
            issues.append({"state": "WARNING", "code": "LOW_CONTRAST", "message": f"title contrast {t['contrast_ratio']}:1, 4.5:1 is advised"})
    gray = c.image.resize((max(1, round(c.w * scale)), max(1, round(c.h * scale))), Image.LANCZOS).convert("L")
    result["small_luminance_stddev"] = round(ImageStat.Stat(gray).stddev[0], 1)
    if result["small_luminance_stddev"] < 25:
        issues.append({"state": "WARNING", "code": "FLAT_AT_SMALL_SIZE", "message": "little light-dark separation when shown small"})
    result["issues"] = issues
    return result


def capsule_set(brand: dict, out: Path, spec_ids: list[str], tagline: str | None = None) -> list[tuple[str, Path, Canvas | None]]:
    """One file per platform specification, composed for that size."""
    made: list[tuple[str, Path, Canvas | None]] = []
    for spec_id in spec_ids:
        spec = platforms.get(spec_id)
        size = (spec["width"], spec["height"])
        if not all(size):
            raise StudioError("SIZE_UNSPECIFIED", f"'{spec_id}' has no confirmed size", "unsupported")
        kind = spec["asset_type"]
        formats = spec.get("file_formats") or ["png"]
        path = out / f"{spec_id.replace('.', '_')}.{'png' if 'png' in formats else formats[0]}"
        if kind == "library_logo":
            path.parent.mkdir(parents=True, exist_ok=True)
            logo(brand, size).save(path)
            made.append((spec_id, path, None))
            continue
        if "icon" in kind:
            c = app_icon(brand, size[0])
        elif kind == "small_capsule":
            c = small_capsule(brand, size)
        elif kind in ("library_hero", "page_background"):
            c = key_art(brand, size, title=False)
        else:
            c = key_art(brand, size, tagline=tagline if kind == "feature_graphic" else None)
        made.append((spec_id, c.save(path), c))
    return made


def logo_set(brand: dict, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for name, size, kwargs in [("logo_horizontal", (2000, 400), {}), ("logo_stacked", (1200, 900), {"stacked": True}),
                               ("logo_white", (2000, 400), {"variant": "white"}), ("logo_dark", (2000, 400), {"variant": "dark"})]:
        path = out / f"{name}.png"
        logo(brand, size, **kwargs).save(path)
        made.append(path)
    return made


def contact_sheet(paths: list[Path], out: Path, width: int = 1600, columns: int = 3) -> Path:
    """All candidates on one page, for the person who chooses."""
    cell = width // columns
    rows = math.ceil(len(paths) / columns)
    sheet = Image.new("RGB", (width, rows * cell * 2 // 3 + 4), (24, 26, 32))
    for i, path in enumerate(paths):
        with Image.open(path) as im:
            im = im.convert("RGBA")
            im.thumbnail((cell - 16, cell * 2 // 3 - 40), Image.LANCZOS)
            x, y = (i % columns) * cell, (i // columns) * cell * 2 // 3
            sheet.paste(im, (x + (cell - im.width) // 2, y + 8), im)
            ImageDraw.Draw(sheet).text((x + 8, y + cell * 2 // 3 - 26), Path(path).name, font=font(16), fill=(200, 205, 215))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def colour_present(image_file: Path, colour: str, tolerance: int = 26) -> bool:
    """Whether a colour really occurs in a picture of the game (at least a few hundred pixels of a 1080p frame)."""
    with Image.open(image_file) as im:
        small = im.convert("RGB").resize((960, 540), Image.NEAREST)
    target = rgb(colour)
    hits = sum(n for n, px in small.getcolors(960 * 540) if all(abs(p - t) <= tolerance for p, t in zip(px, target)))
    return hits >= 80


def write_render_record(path: Path, c: Canvas | None, content_class: str, extra: dict[str, Any]) -> Path:
    """Sidecar: what the file is, where its text is and how it was made."""
    return write_json(path.with_suffix(path.suffix + ".json"),
                      {"file": path.name, "content_class": content_class, "texts": c.texts if c else [], **extra})
