"""Plan, render and inspect the wallpaper galleries. Never remove old previews."""

import argparse
import html
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff")
BLOB = "https://github.com/alchemmist/dotfiles/blob/main/"


def check_directory(path):
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f"Invalid directory: {path}")


def image_files(images):
    # Preserve the galleries' existing extension-first, then filename order.
    files = [
        p for p in images.iterdir() if not p.name.startswith(".") and p.suffix.lower() in EXTENSIONS
    ]
    return sorted(files, key=lambda p: (EXTENSIONS.index(p.suffix.lower()), p.name))


def plan(root, current_pack):
    galleries = root / "wallpapers"
    media = root / "media" / "wlp-preview"
    packs = [Path.cwd()] if current_pack else sorted(galleries.iterdir())
    previews, readmes = {}, {}
    for pack in packs:
        if pack.name == "white" or pack.name.startswith(".") or not pack.is_dir():
            continue
        if pack.parent != galleries:
            raise ValueError(f"Not a wallpaper pack: {pack}")
        images = pack / "images"
        target = media / pack.name
        readme = pack / "README.md"
        for path in (pack, images, target):
            check_directory(path)

        stems = set()
        lines = ["\n"]
        for source in image_files(images):
            if (
                source.is_symlink()
                or not source.is_file()
                or "\n" in source.name
                or "\r" in source.name
            ):
                raise ValueError(f"Invalid image: {source}")
            # Detect collisions even on case-sensitive CI runners.
            if source.stem.casefold() in stems:
                raise ValueError(f"Duplicate preview stem in {images}: {source.stem}")
            stems.add(source.stem.casefold())
            preview = target / (source.stem + ".png")
            previews[preview] = source
            url = quote(source.relative_to(root).as_posix(), safe="/()'")
            src = quote(preview.relative_to(root).as_posix(), safe="/()'")
            name = html.escape(source.name, quote=False).replace("[", "&#91;").replace("]", "&#93;")
            lines.append(f"[images/{name}]({BLOB}{url})<br>\n")
            lines.append(f'<img src="/{src}" width="500">\n\n')
        if not stems:
            raise ValueError(f"No images in {images}")
        readmes[readme] = "".join(lines)
    if not readmes:
        raise ValueError("No wallpaper packs found")
    for path in (*previews, *readmes):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Invalid output: {path}")
    return previews, readmes


def report_stale(root, current_pack):
    """Candidates only: external links and manually maintained files need review."""
    galleries = root / "wallpapers"
    references = "\n".join(
        path.read_text(encoding="utf-8")
        for path in galleries.glob("*/README.md")
        if not path.is_symlink() and not path.parent.is_symlink()
    )
    references += "\n" + unquote(references)
    media = root / "media/wlp-preview"
    if not media.exists():
        return
    for directory in sorted(media.iterdir()):
        if not directory.is_dir() or directory.is_symlink():
            continue  # Exclude top-level covers.
        if current_pack and directory.name != Path.cwd().name:
            continue
        # Any original protects a preview, even formats we do not render yet.
        pack = galleries / directory.name
        if pack.is_symlink() or (pack / "images").is_symlink():
            continue
        originals = {p.stem for p in (pack / "images").glob("*")}
        for path in sorted(directory.glob("*.png")):
            if path.stem in originals or path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if relative not in references:
                print(relative)


def render(root, previews, readmes):
    magick = shutil.which("magick") or shutil.which("convert")
    if not magick:
        raise ValueError("ImageMagick is required")
    radius = root / "scripts/png-radius.sh"
    shadow = root / "scripts/png-shadow.sh"
    for helper in (radius, shadow):
        if not helper.is_file():
            raise ValueError(f"Missing helper: {helper}")

    # Stage on the repository filesystem. No live output changes until every
    # conversion succeeds. Publish each file atomically, galleries last.
    with tempfile.TemporaryDirectory(dir=root, prefix=".wallpapers-") as directory:
        stage = Path(directory)
        pending = {}
        for index, (preview, source) in enumerate(previews.items()):
            resized = stage / "resized.png"
            rounded = stage / "rounded.png"
            output = stage / f"{index}.png"
            with source.open("rb") as image:
                subprocess.run(
                    [magick, "-[0]", "-resize", "500x", "-quality", "40", "-strip", resized],
                    stdin=image,
                    check=True,
                )
            subprocess.run(["bash", radius, resized, rounded, "2"], check=True)
            subprocess.run(["bash", shadow, rounded, output], check=True)
            if not output.stat().st_size:
                raise ValueError(f"Empty preview for {source}")
            resized.unlink()
            rounded.unlink()
            pending[preview] = output
        for index, (readme, text) in enumerate(readmes.items()):
            output = stage / f"{index}.md"
            output.write_text(text, encoding="utf-8")
            pending[readme] = output
        for target, output in pending.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.read_bytes() != output.read_bytes():
                output.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--current-pack", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--list-outputs", action="store_true", help="list generated paths, separated by NUL"
    )
    mode.add_argument(
        "--dry-run", action="store_true", help="list potentially stale PNGs for manual review"
    )
    args = parser.parse_args()
    root = args.root.resolve()
    for path in (root / "wallpapers", root / "media", root / "media/wlp-preview"):
        check_directory(path)
    if args.dry_run:
        report_stale(root, args.current_pack)
        return
    previews, readmes = plan(root, args.current_pack)
    if args.list_outputs:
        for path in (*previews, *readmes):
            sys.stdout.buffer.write(os.fsencode(path.relative_to(root)) + b"\0")
    else:
        render(root, previews, readmes)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Wallpaper previews: {error}")
