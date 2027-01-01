# OnePlus maintenance

[Agent skill](SKILL.md) · [ColorOS field notes](findings.md). For a local agent session, ask it to read `mobile/oneplus/SKILL.md` first. No automatic registration or deployment.

[oneplus.py](oneplus.py) is a standalone Python 3.12+ command, not a Dotter package or a login hook. Run from `mobile/oneplus/` with one authorized CPH2723, owner 0 unlocked. Install Android platform-tools (`adb` on PATH or a trusted local `.private/adb`). Tested with ColorOS 17; shell output can change. Turn USB debugging off when not using it.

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
