# OnePlus maintenance

[Agent skill](SKILL.md) · [ColorOS field notes](findings.md). For a local agent session, ask it to read `mobile/oneplus/SKILL.md` first. No automatic registration or deployment.

[oneplus.py](oneplus.py) is the Python 3.12+ maintenance CLI; no login hook accesses the phone. Run from `mobile/oneplus/` with one authorized CPH2723, owner 0 unlocked. Install Android platform-tools (`adb` on PATH or a trusted local `.private/adb`). Tested with ColorOS 17; shell output can change. Turn USB debugging off when not using it.

## Mac bridge

Both Mac profiles link [oneplus](oneplus) into `~/.local/bin` through `desktop-macos`. The [Brewfile](../../macos/Brewfile) supplies Python, Android platform-tools and scrcpy (also accepts the existing official ARM64 5.2 standalone install). [Bridge](bridge.py) runs the maintenance status check and uses its exact transport. Deploy does not contact a phone, enable debugging, generate keys or replace private state. Back up an older unmanaged launcher before deploying.

1. Restore the matching `.private/` backup securely. For a genuinely new phone with no existing baseline, authorize USB and review [local baseline](#local-baseline) first. Use `python3 oneplus.py snapshot` only after review. Do not copy ADB credentials into Git.
2. Use USB alone, or unplug and enable **Wireless debugging**. For a new Mac, choose **Pair device with pairing code**, run `oneplus pair HOST:PORT` using that dialog's address, and enter the code interactively. `oneplus status` should report USB or Wi-Fi. Only one transport may be connected.
3. `oneplus mirror` starts scrcpy with control and clipboard sync, 1600 px max, 60 fps max, no audio. Clipboard changes may cross devices while open. `oneplus shell` opens Android shell; `oneplus send FILE` pushes one regular file to Download after checking for a name conflict.
4. Optional Termux SSH: `oneplus setup-ssh` creates or reuses a dedicated unencrypted local key under `~/.ssh`, replacing the Mac clipboard with a setup command containing the public key. Inspect and run it in Termux. It installs OpenSSH, replaces the dedicated `~/.ssh/oneplus_mac.pub` and `~/bin/oneplus-ssh`, and starts a loopback-only key-only server. Compare its fingerprint on first `oneplus ssh` login. Host pin: `.private/termux_hosts`. Never bypass a changed pin. Run `~/bin/oneplus-ssh` in Termux after reboot. `oneplus ssh 'uptime'` also works. The Mac forwards a temporary port over ADB, removed on normal exit; no router rule or login service required.

## Wireless ADB

Pair locally on a trusted LAN. Internet is not needed for mirroring. The Mac may use Ethernet if it can discover the phone via multicast DNS and reach its dynamic ADB TCP port. Guest isolation, VLANs, VPNs and firewalls can prevent this even on the same SSID. Check `adb mdns services` locally; reconnect on a trusted LAN or use USB rather than exposing ports. Use one automatically discovered TLS device, not a manual IP endpoint. Its temporary mDNS name selects the transport; the CLI checks the embedded serial against `ro.serialno` and compares the hardware serial with the USB baseline. Never replace the baseline to fix `Wrong device`. Turn wireless debugging off when done.

## Local baseline

On first use, optionally list previously removed package IDs, one per line, in `.private/removed.txt`. Android cannot reliably reconstruct that history. Review that list and the current phone settings before `python3 oneplus.py snapshot`. This records **current**, not factory, state. It refuses to overwrite an existing file. Back up `baseline.json` privately: `.private/` is ignored, not transferred by Git, and contains device identifiers and personal app choices. No app data, credentials, UI layouts or APKs are backed up.

## After an update

Run `python3 oneplus.py` for a read-only comparison. Inspect build changes, missing packages and any new dependencies first. `Pending` lists eligible actions for review, not a batch script. An absent package returning enabled is only offered for disabling, never deletion. After review, substitute one listed action and package:

```sh
python3 oneplus.py restore --apply disable org.example.app
python3 oneplus.py restore --apply metered org.example.app
python3 oneplus.py status
```

Only matching serial and pending actions are accepted. System and shared UIDs are skipped for manual review. `metered` looks up today's UID and restricts background data on metered networks only. Recheck after reboot. To undo, use App info → Enable or Data usage → Background data. Protected apps may require manual confirmation. Shelf, InstantWeb usage access, RuStore location/background and Syncthing Doze are comparison-only; review these in Settings. Doze exemption does not establish sync health. No VPN or DNS changes.

## Storage and idle

`python3 oneplus.py storage` prints top-level Download APKs and accessible Android/data cache totals. It skips unreadable paths; size is not permission to delete. Do not confuse app files or offline maps with cache.

Run `python3 oneplus.py start`, unplug, lock and leave idle for several hours. Reconnect, unlock and run `python3 oneplus.py finish`. This subtracts Android's cumulative screen-off discharge and time, not USB power readings. It includes any other unplugged screen-off periods since start. Less than one hour, reboot, a changed stats start or decreasing totals invalidate the comparison. Archive `idle.json` before the next start. Do not reset batterystats. No daemon needed.

Offline [fixtures](test_oneplus.py): `python3 -B -m unittest discover -s . -p test_oneplus.py`.
