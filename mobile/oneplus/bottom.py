"""Run upstream Android bottom with the validated ADB shell's procfs access."""

import hashlib
import os
import subprocess as sp
import tarfile
import tempfile
from pathlib import Path

import oneplus as phone

VERSION = "0.16.1"
URL = f"https://github.com/ClementTsang/bottom/releases/download/{VERSION}/bottom_aarch64-linux-android.tar.gz"
ARCHIVE = "6a0ee5fc5b24265e6f9a3e35f3c63f5eff5dbb8204840b463b81ece61d5822f6"
BINARY = "2d638c5344506f7c4477af691e9418d7672ef2d2e0bfd911cfc4ff316fecf8cc"
HOME = "/data/local/tmp/oneplus-bottom"
EXE = f"{HOME}/btm-{VERSION}"


def unpack(archive, target):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE:
        raise SystemExit("Unexpected bottom archive checksum")
    with tarfile.open(archive, "r:gz") as tar:
        target.write_bytes(tar.extractfile("btm").read())
    if hashlib.sha256(target.read_bytes()).hexdigest() != BINARY:
        raise SystemExit("Unexpected bottom binary checksum")


def run(transport, shell, basic=False):
    check = f"test -x {EXE} && sha256sum {EXE} || echo missing"
    if shell(check).split()[0] != BINARY:
        if shell("getprop ro.product.cpu.abi") != "arm64-v8a":
            raise SystemExit("Expected ARM64 Android")
        with tempfile.TemporaryDirectory() as tmp:
            archive = phone.ROOT / "bottom-android.tar.gz"
            if not archive.exists():
                archive = Path(tmp) / "bottom.tar.gz"
                sp.run(
                    [
                        "curl",
                        "-fSL",
                        "--proto",
                        "=https",
                        "--max-time",
                        "180",
                        URL,
                        "-o",
                        archive,
                    ],
                    check=True,
                )
            target = Path(tmp) / "btm"
            unpack(archive, target)
            shell(f"umask 077; mkdir -p {HOME}")
            sp.run(
                [phone.ADB, "-s", transport, "push", target, EXE + ".new"], check=True
            )
            shell(
                f'cd {HOME} && echo "{BINARY}  {EXE}.new" | sha256sum -c - && chmod 700 {EXE}.new && mv {EXE}.new {EXE}'
            )
            if shell(check).split()[0] != BINARY:
                raise SystemExit("Phone copy of bottom failed verification")
    cmd = f"cd {HOME} && export HOME={HOME} TERM=xterm-256color LANG=en_US.UTF-8 && exec {EXE}"
    if basic:
        cmd += " --basic"
    os.execlp(phone.ADB, phone.ADB, "-s", transport, "shell", "-t", cmd)
