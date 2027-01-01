---
name: oneplus
description: Maintain a OnePlus 13s (CPH2723) on ColorOS via authorized USB or paired wireless ADB. Use for post-OTA or reboot checks, safe debloating, Shelf and launcher issues, privacy and background activity, storage cleanup, screen-off drain, or Syncthing and Obsidian reliability.
---

# OnePlus maintenance

Answer this owner in Russian, briefly. Start with the requested check, not a new round of removals. A finding is not permission to change the phone. For a retrospective or repository task, work offline.

Read [the CLI guide](README.md) for commands and [ColorOS field notes](findings.md) for the relevant component before acting. These observations are from one build, not a universal debloat list. Prefer current device evidence over the notes. Never try to reach a target package count.

## Boundaries

- Preserve the stock launcher and its layout, calls and contacts, notifications, Chrome, Gboard dictation, lock-screen wallpaper engine, Syncthing and Obsidian. Do not open or modify Happ, VPN profiles, routing or DNS without separate permission. Do not repurpose the VPN for filtering.
- No root, bootloader unlock, reset, bypass of permissions, weakening system optimization, blanket network policy or global battery saver. Termux is an ordinary app here. Use only the authorized ADB connection.
- For a protected action, work on **one package**, stop at the credential prompt and let the owner enter the PIN. Never request the PIN in chat, capture that screen or automate credentials. Wait for confirmation and verify before continuing. If the owner is using the screen, do not tap over their work.
- Keep serials, inventories, logs, screenshots, account data, vault paths, keys and peer IDs out of Git and chat. Filter on device where practical. Store minimal local records in `.private/` with `umask 077`. Do not dump the whole private baseline into a transcript.

## Start a session

Work from the directory containing this file, not a temporary audit directory. Use Python 3.12+ and a trusted platform-tools binary. The following is read-only on the phone:

```sh
umask 077
python3 oneplus.py status
```

Stop on failure. For missing local state, recover the matching private backup first. A new clone does not contain it. Do not snapshot a changed device over the intended state. Only establish a new baseline after explicit review. For a connection error, check USB debugging, cable, authorization and first unlock. The tool requires exactly one device, CPH2723, user 0 running unlocked and a matching serial.

After a successful check, bind further commands to that same device. For [wireless ADB](README.md#wireless-adb), use the validated `oneplus.device()` shell closure after comparing its returned serial to the baseline; do not use the USB selector below. For USB keep this shell function local to the session:

```sh
adb_bin=adb
if [ -x .private/adb ]; then adb_bin=./.private/adb; fi
serial=$(python3 -c 'import json; print(json.load(open(".private/baseline.json"))["serial"])')
phone() { "$adb_bin" -s "${serial:?missing baseline serial}" shell "$@"; }
phone 'getprop sys.boot_completed; getprop ro.build.display.id; cat /proc/uptime'
```

Recheck scope after a reconnect. On another model, user, profile or materially different firmware, stop and reassess. Do not assume a returned package is unwanted: the owner may have intentionally reinstalled it.

## Choose the narrowest path

1. **After OTA/reboot:** wait for boot completion and owner unlock. Record drift, compare running processes and jobs once early and again after 3–5 minutes. Check the launcher, left swipe, dialer role, notifications and sync. Compare errors before and after unlock. Do not reboot or place a call as a test without consent.
2. **App review:** use the probes below on one validated literal package ID. Check roles, active administrators, shared UID, services, callers, providers, widgets, startup reason and battery/traffic cost. Package visibility (`queriesPackages`) is not a hard dependency. Absence of a live binding is not proof of safety. Explain the lost feature and rollback before a change.
3. **Restore:** review one `Pending` entry. With approval use `python3 oneplus.py restore --apply ACTION PACKAGE` with the exact reported pair, then repeat `status`. A returned removed app is only disabled. `metered` is not a Wi-Fi firewall. Missing packages, new disabled apps and `REVIEW` settings require judgment. No batch loops. For shared/system UIDs do not force the CLI past its checks.
4. **UI fallback:** if a command reports `default`, denial or success without the intended state, inspect App info or Special app access. Identify the package and read the actual switch and enabled state, not coordinates from a past session. If greyed out, stop. Do not keep retrying. Verify with a second method. Undo via App info → Enable or restore the original switch. For an app already disabled before the session, do not enable it as a generic reset.
5. **Storage:** run `python3 oneplus.py storage`. Separate downloaded installers from app data, factory packages, updates and cache. Use the [storage decision](findings.md#storage) before any deletion. Never clear a vault or app data to free space.
6. **Idle:** if `.private/idle.json` exists, check whether it belongs to the intended measurement before `finish`. Otherwise follow [the measurement procedure](README.md#storage-and-idle). Do not start a second measurement, reset counters, change sync policy or claim overnight drain from a plugged-in sample.

### Read-only probes

Replace `org.example.app` first. Use a subset, not an unfiltered log export. Compare package names exactly; `pm list` accepts substrings.

```sh
phone 'pm list packages -U --user 0 org.example.app; pm list packages -d --user 0 org.example.app'
phone 'dumpsys package org.example.app | grep -E "^    (codePath|appId|sharedUser|pkgFlags)=|^    User 0:"'
phone 'dumpsys activity services org.example.app | grep -E "ServiceRecord|recentCallingPackage"'
phone 'dumpsys jobscheduler | grep "^  JOB" | grep -F "org.example.app/" | wc -l'
phone 'cmd appops get org.example.app RUN_ANY_IN_BACKGROUND; cmd netpolicy list restrict-background-blacklist'
phone 'cmd role get-role-holders android.app.role.DIALER; cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME'
phone 'logcat -b events -d -s am_crash am_anr am_watchdog | wc -l; dumpsys power | grep "Wake Locks: size"'
```

### Verify Syncthing without masking startup failures

After reboot check **before** launching anything. Verify the app process, native engine and Doze exception separately:

```sh
phone 'ps -A -o NAME | grep -E "syncthing|libsyncthingnative"; dumpsys deviceidle whitelist | grep -F com.github.catfriend1.syncthingandroid'
```

Confirm autostart, unrestricted battery, Wi-Fi/mobile data, chosen folder access and Obsidian opening the same shared folder. On an authorized local Syncthing UI check the intended phone peer is connected, the folder is valid, 100% complete, no pending items, bytes, deletes or conflicts. Check other peers independently; never touch a similarly named old peer. Do not expose the REST key or open a remote admin port. If authorized for a write test, use one uniquely named disposable note; verify creation, edit and deletion on each intended peer. Never overwrite an existing note.

## Close the session

Report verified changes, failed attempts, untouched items, any feature lost and the next check requiring the owner. Distinguish an observed process, scheduled work, measured traffic and inferred purpose. When the phone is stable, stop. Update these notes only with durable, sanitized findings; run the offline tests in the README and `make check-docs` from the repository root.
