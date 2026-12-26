# macOS screenshots · Cmd+Shift+3

The existing Hammerspoon binding launches `~/scripts/macoslike-screenshot.sh --flameshot --no-delay`. It still lets you annotate in Flameshot. The saved PNG under `~/Pictures/screenshots/` and the `public.png` clipboard representation come from the same bytes. No Hammerspoon reload or new keybinding is required when the script is linked to this checkout.

## Setup and first run

Keep `macoslike-screenshot.sh`, `screenshot-render.sh` and `screenshot-render.c` together. The executable is built locally with Apple's command-line tools and Homebrew `libpng`, not downloaded. If needed, install `xcode-select --install` and `brew install libpng`. From the checkout:

```sh
# Build/check the content-addressed cache without capturing or copying anything.
/bin/bash scripts/macoslike-screenshot.sh --prepare
# Optional manual tests. These DO capture and replace the clipboard on success.
/bin/bash scripts/macoslike-screenshot.sh --flameshot --no-delay
/bin/bash scripts/macoslike-screenshot.sh --native
/bin/bash scripts/macoslike-screenshot.sh --flameshot --no-delay --plain
```

The first run compiles into `~/Library/Caches/dotfiles-screenshot/` if necessary. Later runs reuse it. `--native` uses the macOS picker rather than Flameshot. `--plain` skips the frame and saves the exact source PNG. The 1500 ms delay for manual Flameshot invocation is **before** selection, not after. Use `--no-delay` to skip it.

## Processing and quality

- For ordinary non-interlaced RGB/RGBA PNGs, a single pass decodes, rounds the corners, adds a black shadow and encodes PNG. The 3% corner radius and total 175 px of extra canvas match the old design. The shadow is an analytical approximation, not an identical pixel mask.
- There is no resizing or JPEG conversion. PNG compression level changes file size, not sharpness. Opaque pixels outside the rounded corners are retained. The renderer keeps 8/16-bit channel depth, embedded ICC profiles and pixel density when present. It cannot restore information already discarded by the capture tool or a destination app.
- The script can process a finished PNG before the Flameshot launcher exits. If compilation fails or the PNG format is unsupported, the previous ImageMagick helpers remain the fallback. If copying with AppKit fails it retries via AppleScript. Check `--prepare` first if captures are still slow.

To compare latency, capture the same region with `--plain` and with decoration. If even `--plain` is slow, compare `--native --plain` to isolate the Flameshot path. Compare the saved files in Preview at actual size, not a rescaled chat thumbnail.

Run `python3 -m unittest discover -s tests -p test_screenshot.py` to test synthetic images, not the live screen or pasteboard. On Linux the renderer tests need a C compiler and libpng headers; the Linux capture script is unchanged.
