#!/usr/bin/env bash
# waybar-autohide.sh
# Управляет запуском/остановкой waybar: убивает процесс, когда курсор уходит от верхней границы,
# и запускает командой WAYBAR_CMD, когда курсор попадает в верхнюю часть экрана.
# Предназначен для Hyprland (используется `hyprctl -j cursorpos`).
# Требования: jq, hyprctl, setsid, pgrep

set -u

# ------------------------ Настройки ------------------------
# Команда для запуска waybar (замени, если у тебя другой путь)
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/waybar"
WAYBAR_CMD=(waybar --config "$config_dir/hypr-config.json" --style "$config_dir/hypr-style.css")

# Чувствительность/поведение (подбери под себя)
TOP_Y=6        # сколько пикселей от верхнего края считать "вверху"
INTERVAL=0.05  # период опроса курсора (s)
THRESH=3       # количество подряд опросов для подтверждения состояния (дебаунс)

# -----------------------------------------------------------

visible=0
enter_count=0
leave_count=0
# Only manage the process started by this instance. Never trust a stale PID
# file, kill unrelated bars or fall back to a user-wide pkill on failure.
bar_pid=

own_bar_running() {
    [[ -n "$bar_pid" ]] && jobs -pr | grep -Fxq -- "$bar_pid"
}

start_waybar() {
    if own_bar_running; then
        visible=1
        return
    fi
    if pgrep -u "$EUID" -x waybar >/dev/null; then
        # An independently started bar is not ours to hide.
        visible=1
        return
    fi
    setsid "${WAYBAR_CMD[@]}" >/dev/null 2>&1 &
    bar_pid=$!
    sleep 0.2
    if own_bar_running; then
        visible=1
    else
        echo "Waybar failed to start or detached; autohide stopped" >&2
        exit 1
    fi
}

stop_waybar() {
    if own_bar_running; then
        kill -TERM "$bar_pid" 2>/dev/null || true
        bar_pid=
    fi
    visible=0
}

# Очистка при выходе (опционально можно убрать остановку waybar при завершении скрипта)
cleanup() {
    # не останавливаем waybar автоматически при выходе — оставим как есть
    exit 0
}
trap cleanup INT TERM

# Основной цикл
while true; do
    raw=$(hyprctl -j cursorpos 2>/dev/null || true)
    if [ -z "$raw" ]; then
        # hyprctl мог временно вернуть пустоту — пропускаем
        sleep "$INTERVAL"
        continue
    fi

    y=$(printf '%s' "$raw" | jq -r '.y // empty' 2>/dev/null || true)
    if [ -z "$y" ]; then
        sleep "$INTERVAL"
        continue
    fi

    # Обрезаем дробную часть
    y_int=${y%.*}

    if [ "${y_int:-9999}" -le "$TOP_Y" ]; then
        enter_count=$((enter_count+1))
        leave_count=0
    else
        leave_count=$((leave_count+1))
        enter_count=0
    fi

    if [ "$enter_count" -ge "$THRESH" ] && [ "$visible" -eq 0 ]; then
        start_waybar
    fi

    if [ "$leave_count" -ge "$THRESH" ] && [ "$visible" -eq 1 ]; then
        sleep 1
        stop_waybar
    fi

    sleep "$INTERVAL"
done

# Use instead of a separate waybar autostart, not alongside it:
# exec-once = ~/scripts/waybar-autohide.sh
