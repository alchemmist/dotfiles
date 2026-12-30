#!/usr/bin/env python3
"""Park live panes in a detached tmux session, newest first on undo."""
import subprocess
import sys
import time


def main(action, socket, sid, pane):
    def tm(*args):
        return subprocess.check_output(['tmux', '-S', socket, *args], text=True,
                                       stderr=subprocess.STDOUT).strip()

    def windows(session):
        return tm('list-windows', '-t', session, '-F', '#{window_id}').splitlines()

    def message(text):
        tm('display-message', '-t', sid + ':', text)

    sessions = tm('list-sessions', '-F', '#{session_id} #{@undo_owner}').splitlines()
    if any(row.startswith(sid + ' $') for row in sessions):
        return message('Use prefix X to discard a parked pane')
    store = next((row.split()[0] for row in sessions if row.endswith(' ' + sid)), None)
    parked = []
    if store:
        rows = tm('list-panes', '-s', '-t', store, '-F',
                  '#{pane_id} #{window_id} #{@undo_entry}').splitlines()
        for row in rows:
            fields = row.split()
            if len(fields) == 5 and fields[2].isdigit():
                parked.append((int(fields[2]), *fields[:2], *fields[3:]))
    current = windows(sid)
    if action == 'undo':
        if not parked:
            return message('No recently closed panes in this session')
        _, source, window, origin, layout = max(parked)
        if origin in current:
            tm('join-pane', '-s', source, '-t', origin)
            tm('select-window', '-t', sid + ':' + origin)
            tm('select-layout', '-t', origin, layout)
        else:
            tm('move-window', '-s', store + ':' + window, '-t', sid + ':')
        tm('set-option', '-pu', '-t', source, '@undo_entry')
        return

    origin, count, layout, width, height = tm(
        'display-message', '-p', '-t', pane,
        '#{window_id} #{window_panes} #{window_layout} #{window_width} #{window_height}').split()
    if origin not in current:
        return
    dummy = None
    if not store:
        store, dummy = tm('new-session', '-dP', '-F', '#{session_id} #{pane_id}',
                          '-x', width, '-y', height, '-s', f'undo-{sid[1:]}-{time.time_ns()}',
                          'sleep 30').split()
        tm('set-option', '-t', store, '@undo_owner', sid)
    try:
        if count == '1' and len(current) == 1:
            cwd = tm('display-message', '-p', '-t', pane, '#{pane_current_path}')
            tm('new-window', '-d', '-t', sid + ':', '-c', cwd)
        tm('set-option', '-p', '-t', pane, '@undo_entry', f'{time.time_ns()} {origin} {layout}')
        if count == '1':
            tm('move-window', '-d', '-s', sid + ':' + origin, '-t', store + ':')
        else:
            tm('break-pane', '-d', '-s', pane, '-t', store + ':')
        if tm('show-options', '-Av', '-t', sid, 'renumber-windows') == 'on':
            tm('move-window', '-r', '-t', sid + ':')
    finally:
        if dummy:
            tm('kill-pane', '-t', dummy)
    if (len(parked) + 1) % 10 == 0:
        message(f'{len(parked) + 1} panes still running in undo; prefix T restores the newest')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except subprocess.CalledProcessError as error:
        sys.exit(error.output.strip())
