"""Crop terminal captures below the last visible output line, preserving real frames."""
import sys
from pathlib import Path

from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parent.parent / "images"


def visible_bottom(image: Image.Image) -> int:
    width, height = image.size
    # Ignore the menu bar and the right-hand scrollbar; keep text, colored prompt and cursor.
    gray = image.convert("L").crop((0, 25, width - 20, height))
    mask = gray.point(lambda p: 255 if p > 145 else 0)
    box = mask.getbbox()
    return box[3] + 25 if box else 55


def main() -> None:
    paths = [Path(value) for value in sys.argv[1:]] if len(sys.argv) > 1 else sorted(ROOT.glob("*.gif"))
    for path in paths:
        image = Image.open(path)
        frames = []
        durations = []
        bottom = 0
        for frame in ImageSequence.Iterator(image):
            rgb = frame.convert("RGB")
            frames.append(rgb)
            durations.append(frame.info.get("duration", 160))
            bottom = max(bottom, visible_bottom(rgb))
        still_path = path.with_suffix(".png")
        if still_path.exists():
            with Image.open(still_path) as still:
                bottom = max(bottom, visible_bottom(still))
        cropped_height = min(frames[0].height, max(110, bottom + 24))
        cropped = [frame.crop((0, 0, frame.width, cropped_height)).convert(
            "P", palette=Image.Palette.ADAPTIVE, colors=64) for frame in frames]
        cropped[0].save(path, save_all=True, append_images=cropped[1:], duration=durations, loop=0, optimize=True)
        if still_path.exists():
            with Image.open(still_path) as still:
                still.crop((0, 0, still.width, cropped_height)).save(still_path)
        print(f"{path.name}: {frames[0].height} -> {cropped_height}px")


if __name__ == "__main__":
    main()
