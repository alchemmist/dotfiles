"""Mac controls over the single transport verified by the maintenance CLI."""

import contextlib
import os
import shlex
import shutil
import subprocess as sp
import sys
from pathlib import Path

import oneplus as phone

KEY = Path.home() / ".ssh/oneplus_termux_ed25519"
HOSTS = phone.ROOT / "termux_hosts"
STANDALONE = Path.home() / ".local/opt/scrcpy-macos-aarch64-v5.2/scrcpy"
USAGE = "oneplus status | btm [--basic] | mirror | shell | send FILE | setup-ssh | ssh [COMMAND] | pair HOST:PORT"
START = (
    "exec sshd -f /dev/null -p 18022 -o ListenAddress=127.0.0.1 "
    "-o AuthenticationMethods=publickey -o PasswordAuthentication=no "
    "-o AuthorizedKeysFile=.ssh/oneplus_mac.pub -o DisableForwarding=yes"
)


def setup_ssh():
    KEY.parent.mkdir(mode=0o700, exist_ok=True)
    if not KEY.exists():
        sp.run(
            [
                "ssh-keygen",
                "-q",
                "-t",
                "ed25519",
                "-N",
                "",
                "-C",
                "oneplus-mac",
                "-f",
                str(KEY),
            ],
            check=True,
        )
    pub = sp.check_output(["ssh-keygen", "-y", "-f", str(KEY)], text=True).strip()
    cmd = (
        "umask 077; pkg install -y openssh && mkdir -p ~/.ssh ~/bin && chmod 700 ~/.ssh && "
        f"echo {shlex.quote(pub)} > ~/.ssh/oneplus_mac.pub && "
        "printf '#!%s/bin/sh\\n%s\\n' \"$PREFIX\" "
        + shlex.quote(START)
        + " > ~/bin/oneplus-ssh && chmod 700 ~/bin/oneplus-ssh && "
        "ssh-keygen -lf $PREFIX/etc/ssh/ssh_host_ed25519_key.pub && ~/bin/oneplus-ssh"
    )
    sp.run(["pbcopy"], input=cmd, text=True, check=True)
    print("Paste in Termux, run once, then compare the fingerprint on first SSH login.")


def ssh(transport, args):
    if not KEY.is_file():
        raise SystemExit("Run oneplus setup-ssh first")
    port = phone.adb("-s", transport, "forward", "tcp:0", "tcp:18022")
    try:
        options = [
            "IdentitiesOnly=yes",
            "HostKeyAlias=oneplus-termux",
            f"UserKnownHostsFile={HOSTS}",
            "StrictHostKeyChecking=ask",
            "HostKeyAlgorithms=ssh-ed25519",
            "PreferredAuthentications=publickey",
            "ConnectTimeout=6",
        ]
        return sp.call(
            [
                "ssh",
                "-F",
                "/dev/null",
                "-p",
                port,
                "-i",
                str(KEY),
                *["-o" + opt for opt in options],
                "127.0.0.1",
                *args,
            ]
        )
    finally:
        phone.adb("-s", transport, "forward", "--remove", "tcp:" + port)


def main():
    os.umask(0o077)
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(USAGE)
        return
    action, *rest = args
    if (
        action == "pair"
        and len(rest) == 1
        and ":" in rest[0]
        and not rest[0].startswith("-")
    ):
        os.execlp(phone.ADB, phone.ADB, "pair", rest[0])
    if not (
        action == "ssh"
        or (action == "btm" and rest == ["--basic"])
        or (action == "send" and len(rest) == 1)
        or (not rest and action in ("status", "btm", "shell", "mirror", "setup-ssh"))
    ):
        raise SystemExit(USAGE)
    if not phone.BASE.is_file():
        raise SystemExit(
            "Restore the private baseline or review README.md before the first snapshot."
        )
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        serial, transport, shell = phone.main(["status"])
    if action == "status":
        print("OnePlus OK:", "USB" if transport == serial else "Wi-Fi")
    elif action == "btm":
        import bottom

        bottom.run(transport, shell, basic=bool(rest))
    elif action == "mirror":
        exe = shutil.which("scrcpy") or str(STANDALONE)
        if not os.access(exe, os.X_OK):
            raise SystemExit("Install scrcpy with brew or rerun Mac bootstrap")
        os.environ["ADB"] = phone.ADB
        os.execl(
            exe, exe, "-s", transport, "--no-audio", "--max-size=1600", "--max-fps=60"
        )
    elif action == "setup-ssh":
        setup_ssh()
    elif action == "ssh":
        raise SystemExit(ssh(transport, rest))
    elif action == "shell":
        os.execlp(phone.ADB, phone.ADB, "-s", transport, "shell")
    elif action == "send":
        f = Path(rest[0]).absolute()
        if not f.is_file():
            raise SystemExit("Expected file")
        dest = "/sdcard/Download/" + f.name
        if (
            shell("test ! -e " + shlex.quote(dest) + " && echo free || echo taken")
            != "free"
        ):
            raise SystemExit("Already exists")
        os.execlp(phone.ADB, phone.ADB, "-s", transport, "push", str(f), dest)
