"""Generate legally free, high-resolution textbook diagram samples for Localize Learn AI."""

from __future__ import annotations

from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = True):
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_arrow(draw: ImageDraw.ImageDraw, p1: tuple[int, int], p2: tuple[int, int], color, width=5):
    draw.line([p1, p2], fill=color, width=width)
    angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    head_len = 16
    a1 = angle + math.radians(150)
    a2 = angle - math.radians(150)
    h1 = (p2[0] + head_len * math.cos(a1), p2[1] + head_len * math.sin(a1))
    h2 = (p2[0] + head_len * math.cos(a2), p2[1] + head_len * math.sin(a2))
    draw.polygon([p2, h1, h2], fill=color)


def _draw_label(draw, xy, text, font, text_color=(18, 28, 45), bg_pill=None):
    if bg_pill:
        bbox = draw.textbbox(xy, text, font=font, anchor="mm")
        pad_x, pad_y = 12, 7
        draw.rounded_rectangle(
            [bbox[0] - pad_x, bbox[1] - pad_y, bbox[2] + pad_x, bbox[3] + pad_y],
            radius=8,
            fill=bg_pill,
            outline=(203, 213, 225),
            width=2,
        )
    draw.text(xy, text, font=font, fill=text_color, anchor="mm")


def make_water_cycle(out_paths: list[Path]) -> None:
    w, h = 1200, 800
    img = Image.new("RGB", (w, h), (235, 246, 255))
    draw = ImageDraw.Draw(img)

    # Sky gradient bands
    for y in range(0, 520):
        t = y / 520.0
        r = int(202 + 42 * t)
        g = int(232 + 20 * t)
        b = int(255)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Title
    title_font = _load_font(34, bold=True)
    lbl_font = _load_font(24, bold=True)
    _draw_label(draw, (600, 46), "THE WATER CYCLE", title_font, text_color=(15, 45, 92))

    # Sun
    draw.ellipse([930, 85, 1080, 235], fill=(253, 224, 71), outline=(234, 179, 8), width=4)
    _draw_label(draw, (1005, 160), "Sun", lbl_font, text_color=(120, 53, 15))

    # Cloud
    for cx, cy, rx, ry in [(340, 170, 95, 58), (430, 155, 105, 65), (520, 175, 85, 52)]:
        draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(255, 255, 255))
    _draw_label(draw, (430, 168), "Condensation", lbl_font, text_color=(30, 58, 138))

    # Raindrops
    for rx in range(320, 520, 36):
        for ry in range(250, 390, 42):
            draw.ellipse([rx - 4, ry - 9, rx + 4, ry + 9], fill=(59, 130, 246))

    # Mountains & Land
    draw.polygon([(0, 560), (210, 290), (410, 560)], fill=(120, 113, 108))
    draw.polygon([(145, 374), (210, 290), (275, 374)], fill=(248, 250, 252))
    draw.polygon([(260, 560), (470, 365), (670, 560)], fill=(134, 169, 115))
    draw.rectangle([0, 560, 620, 800], fill=(101, 163, 13))

    # Ocean / Collection
    draw.rectangle([580, 560, 1200, 800], fill=(14, 165, 233))
    draw.polygon([(520, 560), (620, 560), (620, 800), (450, 800)], fill=(2, 132, 199))
    _draw_label(draw, (910, 675), "Collection", lbl_font, text_color=(255, 255, 255))

    # Surface runoff / River
    draw.line([(360, 505), (490, 575), (620, 615)], fill=(56, 189, 248), width=14)
    _draw_label(draw, (315, 625), "Surface Runoff", lbl_font, text_color=(255, 255, 255), bg_pill=(21, 128, 61))

    # Arrows & labels
    _draw_arrow(draw, (425, 235), (425, 355), (37, 99, 235), width=6)
    _draw_label(draw, (255, 315), "Precipitation", lbl_font, bg_pill=(255, 255, 255))

    _draw_arrow(draw, (860, 535), (860, 310), (234, 88, 12), width=6)
    _draw_arrow(draw, (930, 535), (930, 310), (234, 88, 12), width=6)
    _draw_label(draw, (895, 425), "Evaporation", lbl_font, text_color=(154, 52, 18), bg_pill=(255, 247, 237))

    _draw_arrow(draw, (780, 210), (610, 175), (14, 116, 144), width=5)
    _draw_label(draw, (695, 245), "Water Vapor", lbl_font, bg_pill=(255, 255, 255))

    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, format="PNG")


def make_plant_cell(out_paths: list[Path]) -> None:
    w, h = 1200, 800
    img = Image.new("RGB", (w, h), (250, 252, 248))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(34, bold=True)
    lbl_font = _load_font(23, bold=True)
    _draw_label(draw, (600, 48), "PLANT CELL STRUCTURE", title_font, text_color=(20, 83, 45))

    # Outer Cell Wall (hexagonal rounded shape)
    wall_pts = [(330, 155), (870, 155), (980, 410), (870, 665), (330, 665), (220, 410)]
    draw.polygon(wall_pts, fill=(34, 197, 94), outline=(21, 128, 61), width=8)
    # Cell Membrane
    mem_pts = [(350, 180), (850, 180), (950, 410), (850, 640), (350, 640), (250, 410)]
    draw.polygon(mem_pts, fill=(220, 252, 231), outline=(22, 163, 74), width=5)

    # Large Central Vacuole
    draw.rounded_rectangle([420, 250, 740, 540], radius=70, fill=(186, 230, 253), outline=(14, 165, 233), width=4)

    # Nucleus
    draw.ellipse([700, 390, 865, 555], fill=(192, 132, 252), outline=(126, 34, 206), width=4)
    draw.ellipse([755, 445, 810, 500], fill=(107, 33, 168))

    # Chloroplasts
    for cx, cy in [(335, 270), (320, 515), (795, 260)]:
        draw.ellipse([cx - 52, cy - 26, cx + 52, cy + 26], fill=(22, 163, 74), outline=(20, 83, 45), width=3)

    # Mitochondria
    for mx, my in [(545, 585), (415, 215)]:
        draw.ellipse([mx - 45, my - 22, mx + 45, my + 22], fill=(251, 146, 60), outline=(194, 65, 12), width=3)

    # Leader lines & crisp labels in clean margins
    callouts = [
        ((270, 200), (120, 160), "Cell Wall"),
        ((290, 345), (115, 315), "Cell Membrane"),
        ((335, 270), (120, 460), "Chloroplast"),
        ((470, 405), (120, 595), "Vacuole"),
        ((835, 470), (1070, 300), "Nucleus"),
        ((585, 585), (1065, 545), "Mitochondria"),
        ((660, 215), (1065, 175), "Cytoplasm"),
    ]
    for target, pos, text in callouts:
        draw.line([target, pos], fill=(51, 65, 85), width=3)
        draw.ellipse([target[0] - 5, target[1] - 5, target[0] + 5, target[1] + 5], fill=(15, 23, 42))
        _draw_label(draw, pos, text, lbl_font, bg_pill=(255, 255, 255))

    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, format="PNG")


def make_solar_system(out_paths: list[Path]) -> None:
    w, h = 1200, 800
    img = Image.new("RGB", (w, h), (10, 15, 34))
    draw = ImageDraw.Draw(img)

    # Subtle background stars (kept away from label regions)
    for sx, sy in [(95, 95), (210, 680), (450, 110), (770, 95), (1090, 130), (980, 710), (540, 720)]:
        draw.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(226, 232, 240))

    title_font = _load_font(34, bold=True)
    lbl_font = _load_font(22, bold=True)
    _draw_label(draw, (600, 50), "THE SOLAR SYSTEM", title_font, text_color=(248, 250, 252))

    # Sun on left
    draw.ellipse([-120, 210, 180, 590], fill=(251, 191, 36), outline=(245, 158, 11), width=6)
    _draw_label(draw, (75, 400), "Sun", lbl_font, text_color=(120, 53, 15))

    # Orbits & planets
    planets = [
        (230, 400, 14, (156, 163, 175), "Mercury", 310),
        (315, 400, 22, (253, 186, 116), "Venus", 490),
        (415, 400, 25, (59, 130, 246), "Earth", 300),
        (515, 400, 18, (239, 68, 68), "Mars", 500),
        (650, 400, 52, (217, 119, 6), "Jupiter", 265),
        (815, 400, 42, (234, 179, 8), "Saturn", 525),
        (965, 400, 28, (56, 189, 248), "Uranus", 295),
        (1090, 400, 27, (37, 99, 235), "Neptune", 505),
    ]
    for px, py, rad, col, name, lbl_y in planets:
        # Orbit arc
        draw.arc([30 - (px - 30), py - int((px - 30) * 0.55), px, py + int((px - 30) * 0.55)], 290, 70, fill=(51, 65, 85), width=2)
        if name == "Saturn":
            draw.ellipse([px - 68, py - 15, px + 68, py + 15], outline=(253, 224, 71), width=5)
        draw.ellipse([px - rad, py - rad, px + rad, py + rad], fill=col)
        draw.line([(px, py + (rad + 6 if lbl_y > py else -(rad + 6))), (px, lbl_y - (22 if lbl_y > py else -22))], fill=(148, 163, 184), width=2)
        _draw_label(draw, (px, lbl_y), name, lbl_font, text_color=(248, 250, 252))

    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, format="PNG")


def make_respiratory_system(out_paths: list[Path]) -> None:
    w, h = 1200, 800
    img = Image.new("RGB", (w, h), (255, 251, 247))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(34, bold=True)
    lbl_font = _load_font(23, bold=True)
    _draw_label(draw, (600, 48), "HUMAN RESPIRATORY SYSTEM", title_font, text_color=(127, 29, 29))

    # Nasal cavity & Pharynx stylized head/neck silhouette
    draw.rounded_rectangle([545, 115, 655, 220], radius=30, fill=(254, 215, 170), outline=(234, 88, 12), width=3)
    # Trachea
    draw.rectangle([582, 215, 618, 375], fill=(253, 186, 116), outline=(194, 65, 12), width=3)
    for ry in range(230, 365, 20):
        draw.line([(584, ry), (616, ry)], fill=(194, 65, 12), width=2)

    # Bronchi
    draw.line([(600, 375), (495, 455)], fill=(234, 88, 12), width=14)
    draw.line([(600, 375), (705, 455)], fill=(234, 88, 12), width=14)

    # Right Lung (viewer left) & Left Lung (viewer right)
    draw.pieslice([340, 325, 575, 645], 90, 295, fill=(251, 113, 133), outline=(190, 18, 60), width=4)
    draw.ellipse([365, 340, 565, 635], fill=(251, 113, 133), outline=(190, 18, 60), width=4)
    draw.ellipse([635, 340, 835, 635], fill=(251, 113, 133), outline=(190, 18, 60), width=4)

    # Bronchioles inside lungs
    draw.line([(495, 455), (430, 515)], fill=(190, 18, 60), width=5)
    draw.line([(495, 455), (475, 555)], fill=(190, 18, 60), width=5)
    draw.line([(705, 455), (770, 515)], fill=(190, 18, 60), width=5)
    draw.line([(705, 455), (725, 555)], fill=(190, 18, 60), width=5)

    # Diaphragm
    draw.arc([345, 615, 855, 745], 190, 350, fill=(153, 27, 27), width=14)

    callouts = [
        ((560, 155), (210, 155), "Nasal Cavity"),
        ((580, 200), (210, 250), "Pharynx"),
        ((585, 300), (210, 350), "Trachea"),
        ((430, 480), (195, 500), "Right Lung"),
        ((705, 445), (995, 370), "Bronchi"),
        ((775, 495), (995, 500), "Left Lung"),
        ((600, 622), (985, 665), "Diaphragm"),
    ]
    for target, pos, text in callouts:
        draw.line([target, pos], fill=(51, 65, 85), width=3)
        draw.ellipse([target[0] - 5, target[1] - 5, target[0] + 5, target[1] + 5], fill=(15, 23, 42))
        _draw_label(draw, pos, text, lbl_font, bg_pill=(255, 255, 255))

    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, format="PNG")


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    sample_dir = root / "sample_images"
    fe_sample_dir = root / "frontend" / "public" / "samples"

    make_water_cycle([sample_dir / "water_cycle.png", fe_sample_dir / "water_cycle.png"])
    make_plant_cell([sample_dir / "plant_cell.png", fe_sample_dir / "plant_cell.png"])
    make_solar_system([sample_dir / "solar_system.png", fe_sample_dir / "solar_system.png"])
    make_respiratory_system([sample_dir / "respiratory_system.png", fe_sample_dir / "respiratory_system.png"])
    print("Generated 4 sample textbook diagrams in sample_images/ and frontend/public/samples/")


if __name__ == "__main__":
    main()
