"""Local, single-device ColorOS drift checks. No Dotter hooks."""

import argparse
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent / ".private"
BASE = ROOT / "baseline.json"
IDLE = ROOT / "idle.json"
ADB = str(ROOT / "adb") if (ROOT / "adb").exists() else shutil.which("adb") or "adb"


def adb(*args):
    return subprocess.check_output(
        [ADB, *args], text=True, stdin=subprocess.DEVNULL, timeout=40
    ).strip()


def write(path, data):
    with path.open("x") as out:
        json.dump(data, out, indent=2, sort_keys=True)
        out.write("\n")


def connection():
    # The first adb invocation starts the Mac server before mDNS has settled.
    for attempt in range(9):
        rows = adb("devices").splitlines()[1:]
        if rows and (len(rows) != 1 or not rows[0].endswith("\toffline")):
            break
        if attempt < 8:
            time.sleep(1)
    if len(rows) != 1 or not rows[0].endswith("\tdevice"):
        raise SystemExit("Connect exactly one authorized device")
    serial = rows[0].split()[0]

    def shell(command):
        return adb("-s", serial, "shell", command)

    if shell(
        "getprop ro.product.model; am get-current-user; am get-started-user-state 0"
    ).splitlines() != ["CPH2723", "0", "RUNNING_UNLOCKED"]:
        raise SystemExit("Expected unlocked CPH2723 owner session")
    if "._adb-tls-connect._tcp" in serial:
        hardware = shell("getprop ro.serialno")
        if not hardware or not serial.startswith(f"adb-{hardware}-"):
            raise SystemExit("Wrong device")
        return hardware, serial, shell
    return serial, serial, shell


def device():
    serial, _, shell = connection()
    return serial, shell


def inventory(shell):
    packages = {}
    for name, uid in re.findall(
        r"package:([\w.]+) uid:(\d+)", shell("pm list packages -U --user 0")
    ):
        packages[name] = int(uid)
    off = sorted(re.findall(r"package:([\w.]+)", shell("pm list packages -d --user 0")))
    policy = shell("cmd netpolicy list restrict-background-blacklist")
    if (
        not packages
        or not set(off) <= packages.keys()
        or "blacklisted UIDs:" not in policy
    ):
        raise SystemExit("Unrecognized Android inventory")
    blocked = set(map(int, policy.split(":", 1)[1].split()))
    return packages, off, sorted(p for p, uid in packages.items() if uid in blocked)


def checks(shell):
    return {
        "shelf": shell("settings get secure assistant_screen_type_left_enable"),
        "usage": shell(
            "cmd appops get com.nearme.instant.platform GET_USAGE_STATS"
        ).split(";")[0],
        "store_background": shell(
            "cmd appops get ru.vk.store RUN_ANY_IN_BACKGROUND"
        ).split(";")[0],
        "store_location": sorted(
            map(
                list,
                re.findall(
                    r"ACCESS_(\w+_LOCATION): granted=(\w+)",
                    shell("dumpsys package ru.vk.store"),
                ),
            )
        ),
        "sync_doze": "user,com.github.catfriend1.syncthingandroid,"
        in shell("dumpsys deviceidle whitelist"),
    }


def plan(base, packages, off, blocked):
    result = []
    for p in base["disabled"] + base["removed"]:
        if p in packages and p not in off:
            result.append(("disable", p))  # never uninstall a returned app
    for p in base["metered"]:
        if p in packages and p not in blocked:
            result.append(("metered", p))
    return result


def restore(shell, base, action, package):
    ids, off, blocked = inventory(shell)
    if not re.fullmatch(r"[a-zA-Z][\w.]+", package) or (action, package) not in plan(
        base, ids, off, blocked
    ):
        raise SystemExit("Not a pending action")
    uid = ids[package]
    if uid < 10000 or list(ids.values()).count(uid) != 1:
        raise SystemExit("System/shared UID: review manually")
    command = {
        "disable": f"pm disable-user --user 0 {package}",
        "metered": f"cmd netpolicy add restrict-background-blacklist {uid}",
    }[action]
    print(shell(command))
    _, off, blocked = inventory(shell)
    if package not in (off if action == "disable" else blocked):
        raise SystemExit("Not applied; review in App info")
    print("Verified:", action, package)


def duration(text):
    units = {"d": 86400, "h": 3600, "m": 60, "s": 1, "ms": 0.001}
    return sum(int(n) * units[u] for n, u in re.findall(r"(\d+)(ms|[dhms])", text))


def battery(shell):
    data = shell("dumpsys batterystats --charged")

    def field(key):
        return re.search(r"^  " + key + r": (.+)$", data, re.MULTILINE)[1]

    return {
        "boot": shell("cat /proc/sys/kernel/random/boot_id"),
        "start": field("Start clock time"),
        "off_s": duration(field("Time on battery screen off").split("(")[0]),
        "mah": float(field("Screen off discharge").split()[0]),
    }


def rate(before, after):
    seconds = after["off_s"] - before["off_s"]
    drain = after["mah"] - before["mah"]
    if (
        any(before[k] != after[k] for k in ("boot", "start"))
        or drain < 0
        or seconds < 3600
    ):
        raise SystemExit(
            "Need >=1h screen-off on battery without reboot or counter reset"
        )
    return f"{seconds / 3600:.2f} h screen-off, {drain:.1f} mAh, {drain * 3600 / seconds:.1f} mAh/h"


def storage(shell):
    ids, off, _ = inventory(shell)
    files = shell(
        "du -sk /sdcard/Android/data/*/cache /sdcard/Download/*.apk 2>/dev/null; true"
    )
    total = inactive = 0
    for line in files.splitlines():
        size, path = line.split(maxsplit=1)
        size = int(size)
        if path.startswith("/sdcard/Download/"):
            print(f"{size / 1024:.1f} MiB installer: {path!a}")
        else:
            total += size
            package = path.split("/")[4]
            if package in off or package not in ids:
                inactive += size
    print(
        f"Visible external cache: {total / 1024:.1f} MiB; disabled or absent: {inactive / 1024:.1f} MiB"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        nargs="?",
        default="status",
        choices=["snapshot", "status", "restore", "storage", "start", "finish"],
    )
    parser.add_argument("--apply", nargs=2, metavar=("ACTION", "PACKAGE"))
    args = parser.parse_args(argv)
    if bool(args.apply) != (args.mode == "restore"):
        parser.error("restore requires --apply ACTION PACKAGE")
    os.umask(0o077)
    ROOT.mkdir(parents=True, exist_ok=True)
    serial, transport, shell = connection()
    build = shell("getprop ro.build.display.id")
    if args.mode == "snapshot":
        ids, off, blocked = inventory(shell)
        removed = ROOT / "removed.txt"
        absent = removed.read_text().split() if removed.exists() else []
        if set(absent) & ids.keys():
            raise SystemExit("Review removed.txt: listed packages still installed")
        write(
            BASE,
            {
                "serial": serial,
                "build": build,
                "disabled": off,
                "removed": absent,
                "metered": blocked,
                "checks": checks(shell),
            },
        )
        print("Saved:", BASE)
        return
    base = json.loads(BASE.read_text())
    if base["serial"] != serial:
        raise SystemExit("Wrong device")
    if args.mode == "storage":
        return storage(shell)
    if args.mode == "restore":
        return restore(shell, base, *args.apply)
    if args.mode == "start":
        write(IDLE, battery(shell))
        print("Unplug and lock the phone")
    elif args.mode == "finish":
        print(rate(json.loads(IDLE.read_text()), battery(shell)))
    else:
        current = inventory(shell)
        print("Build:", base["build"], "->", build, "| disabled:", len(current[1]))
        print("Pending:", plan(base, *current))
        print(
            "Missing (manual review):",
            sorted((set(base["disabled"]) | set(base["metered"])) - current[0].keys()),
        )
        print(
            "Additional disabled:",
            sorted(set(current[1]) - set(base["disabled"]) - set(base["removed"])),
        )
        for k, v in checks(shell).items():
            print(k, v, "OK" if base["checks"][k] == v else "REVIEW")
        return serial, transport, shell


if __name__ == "__main__":
    main()
