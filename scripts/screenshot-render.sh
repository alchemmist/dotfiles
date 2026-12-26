#!/bin/bash
# Sourced by macoslike-screenshot.sh. Keep compiled code outside the checkout.
prepare_renderer() {
    local source="$SCRIPT_DIR/screenshot-render.c" cache="$HOME/Library/Caches/dotfiles-screenshot"
    local prefix digest temp
    [[ -r "$source" ]] || return 1
    for prefix in /opt/homebrew/opt/libpng /usr/local/opt/libpng; do
        [[ -f "$prefix/include/png.h" && -f "$prefix/lib/libpng.dylib" ]] && break
    done
    [[ -f "$prefix/include/png.h" ]] || return 1
    digest=$(/usr/bin/shasum -a 256 < "$source") || return 1
    RENDERER="$cache/render-${digest%% *}"
    [[ -x "$RENDERER" ]] && return 0
    # Do not trigger an interactive developer tools installation on a hotkey.
    /usr/bin/xcode-select -p >/dev/null 2>&1 || return 1
    mkdir -p "$cache" || return 1
    temp=$(mktemp "$cache/.build.XXXXXXXX") || return 1
    if /usr/bin/clang -O3 -x objective-c "$source" -I"$prefix/include" -L"$prefix/lib" \
        -lpng -framework AppKit -o "$temp" && mv -f "$temp" "$RENDERER"; then
        return 0
    fi
    rm -f "$temp"
    return 1
}

finish_shot() {
    local raw=$1 final=$2 output="$TMP_DIR/decorated.png"
    if [[ "$PLAIN" == 1 ]]; then
        output="$raw"
    elif [[ -z "$RENDERER" ]] || ! "$RENDERER" "$raw" "$output"; then
        echo 'Native renderer unavailable or unsupported PNG; using ImageMagick' >&2
        "$SCRIPT_DIR/png-radius.sh" "$raw" "$TMP_DIR/rounded.png" 1.5
        "$SCRIPT_DIR/png-shadow.sh" "$TMP_DIR/rounded.png" "$output"
    fi
    # Publish only a complete PNG. A second capture in the same second must not
    # overwrite an earlier one. TMPDIR may be on a different volume from Pictures.
    local staging
    staging=$(mktemp "$OUT_DIR/.shot.XXXXXXXX")
    STAGING="$staging"
    mv -f "$output" "$staging"
    if [[ -e "$final" || -L "$final" ]]; then
        final="${final%.png}-${staging##*.}.png"
    fi
    ln "$staging" "$final"
    rm -f "$staging"
    # shellcheck disable=SC2034 # read by the caller’s EXIT trap
    STAGING=''
    # shellcheck disable=SC2034 # caller prints the final path
    FINAL="$final"
    if [[ -z "$RENDERER" ]] || ! "$RENDERER" --copy "$final"; then
        /usr/bin/osascript - "$final" <<'APPLESCRIPT'
on run argv
    set the clipboard to (read (POSIX file (item 1 of argv)) as «class PNGf»)
end run
APPLESCRIPT
    fi
}
