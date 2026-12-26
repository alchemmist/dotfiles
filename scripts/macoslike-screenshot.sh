#!/usr/bin/env bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

# Resolve the deployed entry point as well as a standalone checkout.
entry=${BASH_SOURCE[0]}
while [[ -L "$entry" ]]; do
    target=$(readlink "$entry")
    [[ "$target" == /* ]] && entry=$target || entry="$(dirname "$entry")/$target"
done
SCRIPT_DIR=$(cd "$(dirname "$entry")" && pwd -P)
# shellcheck source=scripts/screenshot-render.sh
source "$SCRIPT_DIR/screenshot-render.sh"
RENDERER=''
PLAIN=0
umask 077

# Выбор инструмента и задержка перед заморозкой экрана.
# flameshot замораживает экран в момент запуска: т.к. скрипт стартует из
# терминала, при перехвате фокуса активное окно уходит назад и в кадр попадают
# только обои. Задержка даёт время вернуть нужное окно на передний план.
# Переопределяется флагом --delay <ms> или переменной SHOT_DELAY.
TOOL="flameshot"
DELAY_MS="${SHOT_DELAY:-1500}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --flameshot) TOOL="flameshot" ;;
        --native)    TOOL="native" ;;
        --plain)     PLAIN=1 ;;
        --prepare)   TOOL="prepare"; [[ $# == 1 ]] || exit 2 ;;
        --delay)     DELAY_MS="$2"; shift ;;
        --no-delay)  DELAY_MS=0 ;;
        *)
            echo "Неизвестный параметр: $1"
            echo "Использование: $0 [--flameshot|--native] [--delay <ms>|--no-delay] [--plain] | --prepare"
            exit 1
            ;;
    esac
    shift
done

if ! prepare_renderer; then
    RENDERER=''
    if [[ "$TOOL" == prepare ]]; then
        echo 'Need Xcode Command Line Tools and brew install libpng' >&2
        exit 1
    fi
fi
if [[ "$TOOL" == prepare ]]; then
    echo "Ready: $RENDERER"
    exit 0
fi
OUT_DIR="$HOME/Pictures/screenshots"
mkdir -p "$OUT_DIR"
TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/macoslike-shot.XXXXXXXX")
TMP1="$TMP_DIR/raw.png"
CAPTURE_LOG="$TMP_DIR/flameshot.log"
STAGING=''
cleanup() {
    if [[ -n "$STAGING" ]]; then rm -f "$STAGING"; fi
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT

# flameshot может лежать внутри .app-бандла, не будучи в PATH
FLAMESHOT="$(command -v flameshot || true)"
if [[ -z "$FLAMESHOT" ]]; then
    for candidate in "/Applications/Flameshot.app/Contents/MacOS/flameshot" "$HOME/Applications/Flameshot.app/Contents/MacOS/flameshot"; do
        if [[ -x "$candidate" ]]; then
            FLAMESHOT="$candidate"
            break
        fi
    done
fi
# Резолвим симлинки (на PATH обычно лежит симлинк на бинарник внутри бандла),
# чтобы корректно вычислить путь к Qt-плагинам бандла.
while [[ -L "$FLAMESHOT" ]]; do
    LINK_TARGET="$(readlink "$FLAMESHOT")"
    if [[ "$LINK_TARGET" == /* ]]; then
        FLAMESHOT="$LINK_TARGET"
    else
        FLAMESHOT="$(dirname "$FLAMESHOT")/$LINK_TARGET"
    fi
done

# Снятие скриншота
if [[ "$TOOL" == "flameshot" ]]; then
    if [[ -z "$FLAMESHOT" ]]; then
        echo "flameshot не найден. Установи: brew install --cask flameshot" >&2
        exit 1
    fi
    if [[ "$DELAY_MS" -gt 0 ]]; then
        echo "Через $((DELAY_MS / 1000))с откроется выделение — успей переключиться на нужное окно."
    fi
    echo "Выделите область — затем сохраните (Enter/иконка сохранения)."
    # На маке нужен Qt-плагин cocoa; в окружении унаследован
    # QT_QPA_PLATFORM=wayland (Linux-конфиг), из-за чего flameshot падает.
    # Также явно указываем путь к Qt-плагинам внутри .app-бандла, иначе
    # cocoa-плагин не находится. --raw выводит область PNG-ом в stdout,
    # -d задерживает заморозку экрана.
    QT_PLUGINS_DIR="$(cd "$(dirname "$FLAMESHOT")/../PlugIns/platforms" && pwd)"
    APP_BUNDLE="$(cd "$(dirname "$FLAMESHOT")/../.." && pwd)"
    /usr/bin/open -g -n -W -a "$APP_BUNDLE" \
        --stdout "$TMP1" --stderr "$CAPTURE_LOG" \
        --env QT_QPA_PLATFORM=cocoa \
        --env QT_QPA_PLATFORM_PLUGIN_PATH="$QT_PLUGINS_DIR" \
        --args gui -d "$DELAY_MS" --raw >/dev/null &
    launcher=$!
    # Wait for the PNG, not for the GUI to shut down. On cancellation, reaping
    # the launcher retains open(1)'s errors. Never stop another Flameshot process.
    if [[ -z "$RENDERER" ]] || ! "$RENDERER" --wait "$TMP1" "$launcher"; then
        wait "$launcher"
    fi
else
    # Нативный путь: -i интерактивно, -o без тени окна
    screencapture -i -o "$TMP1" || true
fi

# Пользователь отменил выделение — файл пустой/не создан
if [[ ! -s "$TMP1" ]]; then
    echo "Скриншот отменён."
    exit 0
fi

finish_shot "$TMP1" "$OUT_DIR/$(date +%Y-%m-%d_%H-%M-%S).png"
echo "Скриншот сохранён в $FINAL и скопирован в буфер обмена."
