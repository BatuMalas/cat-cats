"""Generate crisp pixel-art cat sprite frames for the desktop pet."""

from pathlib import Path
from PIL import Image, ImageDraw

SPRITE_SIZE = 32
EXPORT_SIZE = 96  # 3x nearest-neighbor upscale for sharp pixel art

PALETTES = {
    "black": {
        "outline": (10, 10, 16, 255),
        "body": (28, 28, 38, 255),
        "shade": (18, 18, 26, 255),
        "highlight": (52, 52, 68, 255),
        "ear": (235, 138, 165, 255),
        "eye": (255, 217, 61, 255),
        "pupil": (16, 16, 24, 255),
        "nose": (255, 143, 171, 255),
        "zzz": (165, 216, 255, 255),
    },
    "orange": {
        "outline": (74, 38, 18, 255),
        "body": (244, 140, 66, 255),
        "shade": (214, 106, 39, 255),
        "highlight": (255, 186, 118, 255),
        "ear": (255, 196, 210, 255),
        "eye": (78, 205, 196, 255),
        "pupil": (24, 28, 36, 255),
        "nose": (255, 115, 145, 255),
        "zzz": (165, 216, 255, 255),
    },
    "white": {
        "outline": (110, 112, 130, 255),
        "body": (244, 245, 250, 255),
        "shade": (215, 218, 232, 255),
        "highlight": (255, 255, 255, 255),
        "ear": (255, 179, 198, 255),
        "eye": (90, 169, 230, 255),
        "pupil": (22, 26, 38, 255),
        "nose": (255, 143, 171, 255),
        "zzz": (140, 195, 255, 255),
    },
    "golden": {
        "species": "golden",
        "outline": (92, 54, 20, 255),
        "body": (235, 178, 86, 255),
        "shade": (196, 136, 52, 255),
        "highlight": (255, 215, 138, 255),
        "ear": (176, 116, 40, 255),
        "eye": (255, 255, 255, 255),
        "pupil": (38, 24, 14, 255),
        "nose": (35, 25, 22, 255),
        "zzz": (165, 216, 255, 255),
    },
    "poodle": {
        "species": "poodle",
        "outline": (122, 92, 82, 255),
        "body": (252, 236, 224, 255),
        "shade": (228, 202, 186, 255),
        "highlight": (255, 250, 246, 255),
        "ear": (238, 212, 198, 255),
        "eye": (255, 255, 255, 255),
        "pupil": (35, 25, 24, 255),
        "nose": (45, 32, 30, 255),
        "zzz": (165, 216, 255, 255),
    },
    "spike": {
        "species": "spike",
        "outline": (42, 38, 44, 255),
        "body": (146, 138, 134, 255),
        "shade": (112, 104, 100, 255),
        "highlight": (182, 174, 170, 255),
        "ear": (96, 88, 86, 255),
        "eye": (255, 255, 255, 255),
        "pupil": (22, 20, 24, 255),
        "nose": (30, 26, 28, 255),
        "zzz": (165, 216, 255, 255),
    },
}


def _new_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (SPRITE_SIZE, SPRITE_SIZE), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def _add_outline(img: Image.Image, outline_color: tuple[int, int, int, int]) -> Image.Image:
    """Add a 1px pixel-art outline around opaque pixels."""
    w, h = img.size
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] != 0:
                continue
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                    dst[x, y] = outline_color
                    break
    return out


def _draw_head(
    draw: ImageDraw.ImageDraw,
    pal: dict,
    hx: int,
    hy: int,
    blink: bool = False,
    sleeping: bool = False,
    ears_back: bool = False,
) -> None:
    """Draw a cat or dog head facing right with top-left anchor (hx, hy)."""
    species = pal.get("species", "cat")
    if species != "cat":
        # Dog head + snout
        draw.rectangle([hx + 1, hy + 1, hx + 11, hy + 9], fill=pal["body"])
        draw.rectangle([hx, hy + 2, hx + 12, hy + 8], fill=pal["body"])
        draw.rectangle([hx + 10, hy + 5, hx + 14, hy + 8], fill=pal["highlight"])
        draw.point((hx + 14, hy + 5), fill=pal["nose"])
        draw.point((hx + 13, hy + 5), fill=pal["nose"])

        if species == "golden":
            # Floppy golden ears
            ear_x = hx + 1 if not ears_back else hx
            draw.rectangle([ear_x, hy + 2, ear_x + 3, hy + 8], fill=pal["ear"])
            draw.line([hx + 3, hy + 2, hx + 8, hy + 2], fill=pal["highlight"])
        elif species == "poodle":
            # Fluffy top puff + curly ears
            draw.rectangle([hx + 2, hy - 2, hx + 10, hy + 2], fill=pal["highlight"])
            draw.rectangle([hx, hy + 2, hx + 3, hy + 8], fill=pal["ear"])
            draw.rectangle([hx + 1, hy + 3, hx + 2, hy + 7], fill=pal["highlight"])
        else:  # spike (bulldog)
            # Small folded ears + broad jowl + fangs + red spiked collar
            draw.polygon([(hx + 1, hy + 2), (hx + 2, hy - 1), (hx + 4, hy + 1)], fill=pal["ear"])
            draw.polygon([(hx + 7, hy + 1), (hx + 9, hy - 1), (hx + 10, hy + 2)], fill=pal["ear"])
            draw.rectangle([hx + 9, hy + 7, hx + 14, hy + 9], fill=pal["shade"])
            draw.point((hx + 11, hy + 7), fill=(255, 255, 255, 255))
            draw.point((hx + 13, hy + 7), fill=(255, 255, 255, 255))
            draw.line([hx + 1, hy + 10, hx + 9, hy + 10], fill=(220, 48, 60, 255))
            draw.point((hx + 3, hy + 10), fill=(235, 240, 250, 255))
            draw.point((hx + 7, hy + 10), fill=(235, 240, 250, 255))

        if sleeping or blink:
            draw.line([hx + 5, hy + 4, hx + 7, hy + 4], fill=pal["pupil"])
            draw.line([hx + 9, hy + 4, hx + 11, hy + 4], fill=pal["pupil"])
        else:
            draw.rectangle([hx + 5, hy + 3, hx + 6, hy + 5], fill=pal["eye"])
            draw.point((hx + 6, hy + 4), fill=pal["pupil"])
            draw.rectangle([hx + 9, hy + 3, hx + 10, hy + 5], fill=pal["eye"])
            draw.point((hx + 10, hy + 4), fill=pal["pupil"])
        return

    # Cat ears
    if ears_back:
        draw.polygon([(hx + 1, hy + 2), (hx + 3, hy - 2), (hx + 5, hy + 2)], fill=pal["body"])
        draw.polygon([(hx + 7, hy + 2), (hx + 9, hy - 2), (hx + 11, hy + 2)], fill=pal["body"])
        draw.point((hx + 3, hy), fill=pal["ear"])
        draw.point((hx + 9, hy), fill=pal["ear"])
    else:
        draw.polygon([(hx + 1, hy + 2), (hx + 2, hy - 3), (hx + 5, hy + 1)], fill=pal["body"])
        draw.polygon([(hx + 7, hy + 1), (hx + 10, hy - 3), (hx + 11, hy + 2)], fill=pal["body"])
        draw.point((hx + 2, hy - 1), fill=pal["ear"])
        draw.point((hx + 3, hy), fill=pal["ear"])
        draw.point((hx + 9, hy), fill=pal["ear"])
        draw.point((hx + 10, hy - 1), fill=pal["ear"])

    # Round head block
    draw.rectangle([hx + 1, hy + 1, hx + 11, hy + 9], fill=pal["body"])
    draw.rectangle([hx, hy + 2, hx + 12, hy + 8], fill=pal["body"])
    # Forehead highlight
    draw.line([hx + 3, hy + 2, hx + 8, hy + 2], fill=pal["highlight"])

    if sleeping:
        # Closed happy/sleepy eyes
        draw.line([hx + 4, hy + 5, hx + 6, hy + 5], fill=pal["highlight"])
        draw.line([hx + 9, hy + 5, hx + 11, hy + 5], fill=pal["highlight"])
        draw.point((hx + 11, hy + 7), fill=pal["nose"])
    elif blink:
        draw.line([hx + 4, hy + 5, hx + 6, hy + 5], fill=pal["eye"])
        draw.line([hx + 9, hy + 5, hx + 11, hy + 5], fill=pal["eye"])
        draw.point((hx + 11, hy + 7), fill=pal["nose"])
    else:
        # Bright eyes looking right
        draw.rectangle([hx + 4, hy + 4, hx + 5, hy + 6], fill=pal["eye"])
        draw.point((hx + 5, hy + 5), fill=pal["pupil"])
        draw.rectangle([hx + 9, hy + 4, hx + 10, hy + 6], fill=pal["eye"])
        draw.point((hx + 10, hy + 5), fill=pal["pupil"])
        draw.point((hx + 11, hy + 7), fill=pal["nose"])


def _draw_tail(draw: ImageDraw.ImageDraw, pal: dict, points: list[tuple[int, int]]) -> None:
    for i in range(len(points) - 1):
        draw.line([points[i], points[i + 1]], fill=pal["body"], width=2)
    draw.point(points[-1], fill=pal["highlight"])


def _draw_z(draw: ImageDraw.ImageDraw, x: int, y: int, size: int, color: tuple[int, int, int, int]) -> None:
    if size == 1:
        draw.line([x, y, x + 2, y], fill=color)
        draw.point((x + 1, y + 1), fill=color)
        draw.line([x, y + 2, x + 2, y + 2], fill=color)
    else:
        draw.line([x, y, x + 3, y], fill=color)
        draw.point((x + 2, y + 1), fill=color)
        draw.point((x + 1, y + 2), fill=color)
        draw.line([x, y + 3, x + 3, y + 3], fill=color)


def _finalize(img: Image.Image, pal: dict) -> Image.Image:
    outlined = _add_outline(img, pal["outline"])
    return outlined.resize((EXPORT_SIZE, EXPORT_SIZE), Image.Resampling.NEAREST)


def build_sprites(output_root: Path) -> None:
    for name, pal in PALETTES.items():
        char_dir = output_root / name
        char_dir.mkdir(parents=True, exist_ok=True)

        # 1. IDLE (3 frames: sitting cat, blink, tail sway)
        for i in range(3):
            img, draw = _new_canvas()
            tail_dx = (-1, 0, 1)[i]
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5 + tail_dx, 19), (7 + tail_dx, 16)])
            # Sitting body
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([10, 22, 13, 26], fill=pal["shade"])
            # Front paws
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            draw.point((16, 27), fill=pal["highlight"])
            draw.point((19, 27), fill=pal["highlight"])
            _draw_head(draw, pal, hx=12, hy=8, blink=(i == 1))
            _finalize(img, pal).save(char_dir / f"idle_{i}.png")

        # 2. WALK (4 frames: trotting right)
        walk_legs = [
            [(9, 25, 11, 28), (12, 24, 14, 27), (16, 25, 18, 28), (19, 24, 21, 26)],
            [(10, 24, 12, 27), (11, 25, 13, 28), (17, 24, 19, 27), (18, 25, 20, 28)],
            [(11, 25, 13, 28), (10, 24, 12, 26), (18, 25, 20, 28), (17, 24, 19, 27)],
            [(10, 24, 12, 27), (12, 25, 14, 28), (16, 24, 18, 27), (19, 25, 21, 28)],
        ]
        for i, legs in enumerate(walk_legs):
            img, draw = _new_canvas()
            bob = -1 if i % 2 == 1 else 0
            tail_y = 14 if i % 2 == 0 else 16
            _draw_tail(draw, pal, [(8, 20 + bob), (5, 18 + bob), (4, tail_y + bob)])
            # Horizontal body
            draw.rectangle([8, 18 + bob, 20, 24 + bob], fill=pal["body"])
            draw.line([10, 18 + bob, 18, 18 + bob], fill=pal["highlight"])
            for lx1, ly1, lx2, ly2 in legs:
                draw.rectangle([lx1, ly1 + bob, lx2, ly2 + bob], fill=pal["body"])
            _draw_head(draw, pal, hx=15, hy=10 + bob)
            _finalize(img, pal).save(char_dir / f"walk_{i}.png")

        # 3. RUN (4 frames: fast gallop)
        run_offsets = [0, -1, -2, -1]
        for i, bob in enumerate(run_offsets):
            img, draw = _new_canvas()
            # Stretched streaming tail
            _draw_tail(draw, pal, [(7, 19 + bob), (4, 18 + bob), (2, 16 + (i % 2))])
            # Stretched body
            draw.rectangle([7, 18 + bob, 21, 23 + bob], fill=pal["body"])
            draw.line([9, 18 + bob, 19, 18 + bob], fill=pal["highlight"])
            if i in (0, 1):
                # Extended stride
                draw.line([8, 23 + bob, 5, 26 + bob], fill=pal["body"], width=2)
                draw.line([10, 23 + bob, 8, 27 + bob], fill=pal["shade"], width=2)
                draw.line([19, 23 + bob, 23, 25 + bob], fill=pal["body"], width=2)
                draw.line([17, 23 + bob, 21, 26 + bob], fill=pal["shade"], width=2)
            else:
                # Tucked stride
                draw.line([9, 23 + bob, 11, 26 + bob], fill=pal["body"], width=2)
                draw.line([18, 23 + bob, 16, 26 + bob], fill=pal["body"], width=2)
            _draw_head(draw, pal, hx=16, hy=11 + bob, ears_back=True)
            _finalize(img, pal).save(char_dir / f"run_{i}.png")

        # 4. JUMP (2 frames: pounce up & mid-air)
        for i in range(2):
            img, draw = _new_canvas()
            lift = -3 if i == 1 else -1
            _draw_tail(draw, pal, [(8, 21 + lift), (5, 23 + lift), (3, 25 + lift)])
            draw.rectangle([8, 17 + lift, 20, 23 + lift], fill=pal["body"])
            draw.line([9, 23 + lift, 7, 27 + lift], fill=pal["body"], width=2)
            draw.line([19, 21 + lift, 23, 19 + lift], fill=pal["body"], width=2)
            _draw_head(draw, pal, hx=15, hy=9 + lift, ears_back=(i == 1))
            _finalize(img, pal).save(char_dir / f"jump_{i}.png")

        # 5. SLEEP (4 frames: curled cat + animated ZZZ)
        for i in range(4):
            img, draw = _new_canvas()
            # Curled body oval
            draw.rectangle([7, 20, 22, 27], fill=pal["body"])
            draw.rectangle([9, 18, 20, 26], fill=pal["body"])
            draw.line([10, 19, 18, 19], fill=pal["highlight"])
            # Curled tail wrapping front
            draw.line([8, 26, 15, 27], fill=pal["shade"], width=2)
            _draw_head(draw, pal, hx=13, hy=15, sleeping=True)
            if i >= 1:
                _draw_z(draw, 22, 12, 1, pal["zzz"])
            if i >= 2:
                _draw_z(draw, 25, 8, 1, pal["zzz"])
            if i >= 3:
                _draw_z(draw, 27, 3, 2, pal["zzz"])
            _finalize(img, pal).save(char_dir / f"sleep_{i}.png")

        # 6. TYPING (2 frames: sitting cat with mini keyboard, alternating paws)
        for i in range(2):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(8, 25), (5, 22), (4, 18), (6, 16)])
            # Sitting body
            draw.rectangle([9, 17, 18, 25], fill=pal["body"])
            draw.rectangle([10, 15, 17, 24], fill=pal["body"])
            # Mini keyboard in front (bottom-right)
            draw.rectangle([18, 24, 29, 27], fill=(220, 224, 235, 255))
            draw.rectangle([19, 25, 28, 26], fill=(160, 168, 184, 255))
            # Alternating front paws tapping keyboard
            if i == 0:
                draw.rectangle([17, 22, 20, 24], fill=pal["body"])
                draw.rectangle([21, 20, 23, 22], fill=pal["body"])
                draw.point((19, 24), fill=pal["highlight"])
            else:
                draw.rectangle([17, 20, 19, 22], fill=pal["body"])
                draw.rectangle([21, 22, 24, 24], fill=pal["body"])
                draw.point((23, 24), fill=pal["highlight"])
            _draw_head(draw, pal, hx=11, hy=7)
            _finalize(img, pal).save(char_dir / f"typing_{i}.png")

        # 7. PAW SWIPE (3 frames: raise paw, wind up, slap forward)
        for i in range(3):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(8, 25), (5, 22), (4, 18), (6, 16)])
            draw.rectangle([9, 17, 18, 26], fill=pal["body"])
            draw.rectangle([10, 15, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            if i == 0:
                # Raising paw
                draw.line([18, 21, 21, 17], fill=pal["body"], width=2)
                draw.point((21, 16), fill=pal["highlight"])
            elif i == 1:
                # Paw raised high
                draw.line([18, 20, 21, 13], fill=pal["body"], width=2)
                draw.point((21, 12), fill=pal["nose"])
            else:
                # Slap forward!
                draw.line([18, 20, 26, 20], fill=pal["body"], width=2)
                draw.point((27, 20), fill=pal["nose"])
                # Motion lines
                draw.line([25, 16, 27, 18], fill=pal["zzz"])
                draw.line([25, 24, 27, 22], fill=pal["zzz"])
            _draw_head(draw, pal, hx=11, hy=7)
            _finalize(img, pal).save(char_dir / f"paw_{i}.png")

        # 8. VIBE (4 frames: sitting with mini headphones, head bob + music note)
        hp_band = (78, 205, 196, 255)
        hp_cup = (255, 107, 139, 255)
        note_col = (255, 217, 61, 255)
        for i in range(4):
            img, draw = _new_canvas()
            bob = 1 if i in (1, 3) else 0
            tail_dx = (-1, 0, 1, 0)[i]
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5 + tail_dx, 19), (7 + tail_dx, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8 + bob, blink=(i == 2))
            # Mini headphones
            draw.line([13, 7 + bob, 23, 7 + bob], fill=hp_band)
            draw.rectangle([11, 10 + bob, 12, 14 + bob], fill=hp_cup)
            draw.rectangle([23, 10 + bob, 24, 14 + bob], fill=hp_cup)
            # Floating music note
            ny = 6 - (i % 3)
            draw.rectangle([25, ny, 26, ny + 4], fill=note_col)
            draw.line([26, ny, 28, ny + 1], fill=note_col)
            draw.rectangle([24, ny + 3, 25, ny + 5], fill=note_col)
            _finalize(img, pal).save(char_dir / f"vibe_{i}.png")

        # 9. COFFEE BREAK (4 frames: hopping happily with steaming coffee cup)
        mug_col = (198, 124, 78, 255)
        coffee_col = (92, 54, 34, 255)
        steam_col = (235, 242, 255, 255)
        for i in range(4):
            img, draw = _new_canvas()
            hop = -2 if i % 2 == 1 else 0
            _draw_tail(draw, pal, [(9, 24 + hop), (6, 21 + hop), (5, 17 + hop)])
            draw.rectangle([9, 17 + hop, 18, 25 + hop], fill=pal["body"])
            draw.rectangle([10, 15 + hop, 17, 24 + hop], fill=pal["body"])
            draw.rectangle([14, 24 + hop, 16, 27 + hop], fill=pal["body"])
            draw.rectangle([18, 24 + hop, 20, 27 + hop], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=7 + hop)
            # Tiny coffee mug held in front
            draw.rectangle([20, 20 + hop, 25, 25 + hop], fill=mug_col)
            draw.line([21, 20 + hop, 24, 20 + hop], fill=coffee_col)
            draw.rectangle([26, 21 + hop, 27, 23 + hop], fill=mug_col)
            # Steam puffs
            sx = 22 + (i % 2)
            draw.point((sx, 17 + hop), fill=steam_col)
            draw.point((sx + 1, 15 + hop), fill=steam_col)
            if i in (1, 3):
                draw.point((sx, 13 + hop), fill=steam_col)
            _finalize(img, pal).save(char_dir / f"coffee_{i}.png")

        # 10. MORNING SCARF (3 frames: sitting cat wearing a cozy red/cream scarf)
        scarf_main = (230, 75, 92, 255)
        scarf_stripe = (255, 224, 178, 255)
        for i in range(3):
            img, draw = _new_canvas()
            tail_dx = (-1, 0, 1)[i]
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5 + tail_dx, 19), (7 + tail_dx, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8, blink=(i == 1))
            # Cozy scarf around neck + fluttering end
            draw.rectangle([11, 17, 21, 19], fill=scarf_main)
            draw.line([13, 18, 19, 18], fill=scarf_stripe)
            draw.rectangle([10 - (i % 2), 19, 12 - (i % 2), 23], fill=scarf_main)
            _finalize(img, pal).save(char_dir / f"scarf_{i}.png")

        # 11. NIGHT YAWN (3 frames: sleepy eyes + wide cute yawn)
        for i in range(3):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 20), (6, 18)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8, sleeping=True)
            if i in (1, 2):
                # Open yawning mouth
                draw.rectangle([19, 14, 22, 16], fill=pal["nose"])
                if i == 1:
                    draw.point((20, 15), fill=(180, 40, 70, 255))
            _finalize(img, pal).save(char_dir / f"yawn_{i}.png")

        # 12. WATER REMINDER (2 frames: cat holding a glass of water)
        glass_col = (190, 235, 255, 255)
        water_col = (70, 175, 255, 255)
        for i in range(2):
            img, draw = _new_canvas()
            bob = -1 if i == 1 else 0
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 19), (7, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8 + bob)
            # Little glass of water in front
            draw.rectangle([21, 19 + bob, 25, 25 + bob], fill=glass_col)
            draw.rectangle([22, 21 + bob, 24, 24 + bob], fill=water_col)
            _finalize(img, pal).save(char_dir / f"water_{i}.png")

        # 13. STASH / COPY (2 frames: tucking item into mini satchel)
        bag_col = (180, 120, 68, 255)
        bag_dark = (130, 80, 40, 255)
        item_col = (255, 245, 180, 255)
        for i in range(2):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 19), (7, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8)
            # Satchel at side
            draw.rectangle([17, 20, 23, 25], fill=bag_col)
            draw.line([17, 20, 23, 20], fill=bag_dark)
            if i == 0:
                draw.rectangle([19, 16, 22, 19], fill=item_col)
            else:
                draw.rectangle([19, 19, 21, 21], fill=item_col)
            _finalize(img, pal).save(char_dir / f"stash_{i}.png")

        # 14. TOSS / PASTE (2 frames: pulling item from satchel and tossing)
        for i in range(2):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 19), (7, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8)
            draw.rectangle([17, 20, 22, 25], fill=bag_col)
            if i == 0:
                draw.line([18, 20, 23, 16], fill=pal["body"], width=2)
                draw.rectangle([23, 14, 25, 16], fill=item_col)
            else:
                draw.line([18, 20, 25, 14], fill=pal["body"], width=2)
                draw.rectangle([26, 10, 29, 13], fill=item_col)
            _finalize(img, pal).save(char_dir / f"toss_{i}.png")

        # 15. YARN PLAY (3 frames: batting a rolling ball of yarn)
        yarn_col = (240, 98, 146, 255)
        yarn_hi = (255, 178, 205, 255)
        for i in range(3):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(8, 25), (5, 22), (4, 18), (6, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([14, 24, 16, 27], fill=pal["body"])
            # Batting paw
            paw_y = 22 if i == 1 else 20
            draw.line([17, 21, 22, paw_y], fill=pal["body"], width=2)
            # Rolling yarn ball in front
            yx = 23 + (i % 2)
            draw.rectangle([yx, 22, yx + 5, 27], fill=yarn_col)
            draw.line([yx + 1, 23, yx + 4, 26], fill=yarn_hi)
            draw.line([yx - 3, 27, yx, 27], fill=yarn_col)
            _draw_head(draw, pal, hx=11, hy=8)
            _finalize(img, pal).save(char_dir / f"yarn_{i}.png")

        # 16. SAY HELLO (4 frames: sit -> happy heart wave -> wave -> tail wag)
        heart_col = (255, 105, 145, 255)
        for i in range(4):
            img, draw = _new_canvas()
            tail_dx = 1 if i == 3 else 0
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5 + tail_dx, 19), (7 + tail_dx, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            if i in (1, 2):
                # Raised waving paw
                draw.line([18, 21, 23, 15 - (i % 2)], fill=pal["body"], width=2)
                draw.point((23, 14 - (i % 2)), fill=pal["nose"])
            else:
                draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8, sleeping=(i == 1))
            if i == 1:
                # Tiny pixel heart
                draw.point((24, 8), fill=heart_col)
                draw.point((26, 8), fill=heart_col)
                draw.rectangle([24, 9, 26, 10], fill=heart_col)
                draw.point((25, 11), fill=heart_col)
            elif i == 2:
                # Tiny wave spark
                draw.rectangle([23, 6, 27, 10], fill=(255, 250, 235, 255))
                draw.point((25, 8), fill=(255, 170, 110, 255))
            _finalize(img, pal).save(char_dir / f"hello_{i}.png")

        # 17. STARTLED (4 frames: sit -> bristled arch + !? -> shocked leap -> ready)
        for i in range(4):
            img, draw = _new_canvas()
            if i == 0:
                _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 19), (7, 16)])
                draw.rectangle([9, 18, 18, 26], fill=pal["body"])
                draw.rectangle([10, 16, 17, 25], fill=pal["body"])
                _draw_head(draw, pal, hx=12, hy=8)
            elif i == 1:
                # Bristled arched back + puffy upright tail + !?
                _draw_tail(draw, pal, [(8, 22), (6, 16), (6, 10)])
                draw.rectangle([8, 15, 19, 23], fill=pal["body"])
                draw.line([9, 23, 9, 27], fill=pal["body"], width=2)
                draw.line([18, 23, 18, 27], fill=pal["body"], width=2)
                _draw_head(draw, pal, hx=13, hy=10)
                draw.line([26, 4, 26, 8], fill=(255, 217, 61, 255))
                draw.point((26, 10), fill=(255, 217, 61, 255))
            elif i == 2:
                # Shocked white wide eyes + sweat drops
                _draw_tail(draw, pal, [(7, 24), (4, 21), (3, 17)])
                draw.rectangle([9, 16, 18, 25], fill=pal["body"])
                draw.line([18, 18, 22, 16], fill=pal["body"], width=2)
                _draw_head(draw, pal, hx=11, hy=7)
                draw.rectangle([14, 11, 16, 13], fill=(255, 255, 255, 255))
                draw.rectangle([19, 11, 21, 13], fill=(255, 255, 255, 255))
                draw.point((15, 12), fill=(15, 15, 22, 255))
                draw.point((20, 12), fill=(15, 15, 22, 255))
                draw.point((8, 9), fill=pal["zzz"])
                draw.point((25, 9), fill=pal["zzz"])
            else:
                _draw_tail(draw, pal, [(8, 21), (5, 18), (4, 15)])
                draw.rectangle([8, 18, 20, 24], fill=pal["body"])
                draw.rectangle([9, 24, 11, 27], fill=pal["body"])
                draw.rectangle([18, 24, 20, 27], fill=pal["body"])
                _draw_head(draw, pal, hx=15, hy=10)
            _finalize(img, pal).save(char_dir / f"startled_{i}.png")

        # 18. JUMPING ATTACK / POUNCE (4 frames: crouch -> mid-air leap -> swipe -> land)
        for i in range(4):
            img, draw = _new_canvas()
            if i == 0:
                # Low crouch ready to pounce
                _draw_tail(draw, pal, [(8, 23), (5, 19), (6, 16)])
                draw.rectangle([8, 21, 21, 26], fill=pal["body"])
                _draw_head(draw, pal, hx=15, hy=14)
            elif i in (1, 2):
                # Mid-air stretched leap + swipe lines on frame 2
                lift = -4
                _draw_tail(draw, pal, [(7, 20 + lift), (3, 21 + lift), (1, 23 + lift)])
                draw.rectangle([7, 17 + lift, 21, 22 + lift], fill=pal["body"])
                draw.line([8, 22 + lift, 4, 25 + lift], fill=pal["body"], width=2)
                draw.line([20, 19 + lift, 26, 17 + lift], fill=pal["body"], width=2)
                _draw_head(draw, pal, hx=15, hy=9 + lift, ears_back=True)
                if i == 2:
                    draw.line([26, 13, 29, 16], fill=pal["zzz"])
                    draw.line([26, 19, 29, 18], fill=pal["zzz"])
            else:
                # Landing crouch
                _draw_tail(draw, pal, [(8, 22), (5, 19), (4, 16)])
                draw.rectangle([8, 20, 21, 26], fill=pal["body"])
                draw.rectangle([9, 25, 12, 27], fill=pal["body"])
                draw.rectangle([19, 25, 22, 27], fill=pal["body"])
                _draw_head(draw, pal, hx=15, hy=13)
            _finalize(img, pal).save(char_dir / f"pounce_{i}.png")

        # 19. DIZZY (4 frames: wobbly head + swirly eyes + spinning stars)
        star_col = (255, 217, 61, 255)
        for i in range(4):
            img, draw = _new_canvas()
            wobble = (-1, 0, 1, 0)[i]
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 19), (7, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12 + wobble, hy=9, sleeping=True)
            # Swirly dizzy eyes (@_@)
            draw.rectangle([15 + wobble, 13, 17 + wobble, 15], fill=(255, 255, 255, 255))
            draw.rectangle([20 + wobble, 13, 22 + wobble, 15], fill=(255, 255, 255, 255))
            draw.point((16 + wobble + (i % 2), 14), fill=pal["pupil"])
            draw.point((21 + wobble + ((i + 1) % 2), 14), fill=pal["pupil"])
            # Orbiting stars above head
            sx1 = 13 + (i * 3) % 10
            sx2 = 23 - (i * 3) % 10
            draw.point((sx1, 3 + (i % 2)), fill=star_col)
            draw.point((sx1 + 1, 4 + (i % 2)), fill=star_col)
            draw.point((sx2, 5 - (i % 2)), fill=(165, 216, 255, 255))
            _finalize(img, pal).save(char_dir / f"dizzy_{i}.png")

        # 20. EYE CARE 20-20-20 (2 frames: cute glasses / resting eyes)
        glass_frame = (100, 210, 255, 255)
        for i in range(2):
            img, draw = _new_canvas()
            _draw_tail(draw, pal, [(9, 25), (6, 23), (5, 19), (7, 16)])
            draw.rectangle([9, 18, 18, 26], fill=pal["body"])
            draw.rectangle([10, 16, 17, 25], fill=pal["body"])
            draw.rectangle([15, 24, 17, 27], fill=pal["body"])
            draw.rectangle([18, 24, 20, 27], fill=pal["body"])
            _draw_head(draw, pal, hx=12, hy=8, sleeping=(i == 1))
            # Mini glasses frames
            draw.rectangle([15, 11, 18, 15], outline=glass_frame)
            draw.rectangle([20, 11, 23, 15], outline=glass_frame)
            draw.point((19, 13), fill=glass_frame)
            _finalize(img, pal).save(char_dir / f"eyecare_{i}.png")

        # 21. BIG STRETCH (3 frames: front paws stretched low, hips high!)
        for i in range(3):
            img, draw = _new_canvas()
            arch = 1 if i == 1 else 0
            # High tail + hips on left, stretched low front on right
            _draw_tail(draw, pal, [(7, 16 - arch), (5, 12 - arch), (6, 9 - arch)])
            draw.polygon([(6, 16 - arch), (12, 16 - arch), (19, 22), (8, 22)], fill=pal["body"])
            # Back legs straight
            draw.line([7, 22, 7, 27], fill=pal["body"], width=2)
            draw.line([10, 22, 10, 27], fill=pal["shade"], width=2)
            # Front paws stretched forward
            draw.line([18, 23, 27, 26], fill=pal["body"], width=2)
            draw.point((28, 26), fill=pal["highlight"])
            _draw_head(draw, pal, hx=16, hy=15, sleeping=(i == 1))
            _finalize(img, pal).save(char_dir / f"stretch_{i}.png")


if __name__ == "__main__":
    assets_dir = Path(__file__).parent / "assets"
    build_sprites(assets_dir)
    print(f"Generated sprites in {assets_dir}")

