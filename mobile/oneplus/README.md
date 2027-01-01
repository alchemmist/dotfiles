# OnePlus maintenance

[Agent skill](SKILL.md) · [ColorOS field notes](findings.md). For a local agent session, ask it to read `mobile/oneplus/SKILL.md` first. Dotter deploys the Mac command, not the skill or phone configuration.

[oneplus.py](oneplus.py) is the Python 3.12+ maintenance CLI; no login hook accesses the phone. Run from `mobile/oneplus/` with one authorized CPH2723, owner 0 unlocked. Install Android platform-tools (`adb` on PATH or a trusted local `.private/adb`). Tested with ColorOS 17; shell output can change. Turn USB debugging off when not using it.

## Mac bridge

Both Mac profiles link [oneplus](oneplus) into `~/.local/bin` through `desktop-macos`. The [Brewfile](../../macos/Brewfile) supplies Python, Android platform-tools and scrcpy (also accepts the existing official ARM64 5.2 standalone install). [Bridge](bridge.py) runs the maintenance status check and uses its exact transport. Deploy does not contact a phone, enable debugging, generate keys or replace private state. Back up an older unmanaged launcher before deploying.

1. Restore the matching `.private/` backup securely. For a genuinely new phone with no existing baseline, authorize USB and review [local baseline](#local-baseline) first. Use `python3 oneplus.py snapshot` only after review. Do not copy ADB credentials into Git.
2. Use USB alone, or unplug and enable **Wireless debugging**. For a new Mac, choose **Pair device with pairing code**, run `oneplus pair HOST:PORT` using that dialog's address, and enter the code interactively. `oneplus status` should report USB or Wi-Fi. Only one transport may be connected.
3. `oneplus mirror` starts scrcpy with control and clipboard sync, 1600 px max, 60 fps max, no audio. Clipboard changes may cross devices while open. `oneplus shell` opens Android shell; `oneplus send FILE` pushes one regular file to Download after checking for a name conflict.
4. Optional Termux SSH: `oneplus setup-ssh` creates or reuses a dedicated unencrypted local key under `~/.ssh`, replacing the Mac clipboard with a setup command containing the public key. Inspect and run it in Termux. It installs OpenSSH, replaces the dedicated `~/.ssh/oneplus_mac.pub` and `~/bin/oneplus-ssh`, and starts a loopback-only key-only server. Compare its fingerprint on first `oneplus ssh` login. Host pin: `.private/termux_hosts`. Never bypass a changed pin. Run `~/bin/oneplus-ssh` in Termux after reboot. `oneplus ssh 'uptime'` also works. The Mac forwards a temporary port over ADB, removed on normal exit; no router rule or login service required.

## Per-core CPU monitoring

Run `oneplus btm` from an interactive Mac terminal, not inside SSH. `oneplus btm --basic` uses compact bars; `q` quits. In the graph layout, increase terminal height if the legend clips CPU7. [Launcher](bottom.py) uses the upstream ARM64 Android bottom release via ADB shell, which can read `/proc/stat` on this device while Termux cannot. No root, SSH or extra Mac packages required. Process visibility and sensors depend on Android permissions; avoid process-control actions when only monitoring.

The first run uses `.private/bottom-android.tar.gz` if present or downloads the pinned release via HTTPS. It checks archive and executable SHA-256, copies only the binary to `/data/local/tmp/oneplus-bottom` and verifies it on device. Later runs use the verified phone copy until removed. No binaries are tracked. To undo, remove only the versioned binary after quitting; the separate Termux install is unaffected.

## Wireless ADB

Pair locally on a trusted LAN. Internet is not needed for mirroring. The Mac may use Ethernet if it can discover the phone via multicast DNS and reach its dynamic ADB TCP port. Guest isolation, VLANs, VPNs and firewalls can prevent this even on the same SSID. Check `adb mdns services` locally; reconnect on a trusted LAN or use USB rather than exposing ports. Use one automatically discovered TLS device, not a manual IP endpoint. Its temporary mDNS name selects the transport; the CLI checks the embedded serial against `ro.serialno` and compares the hardware serial with the USB baseline. Never replace the baseline to fix `Wrong device`. Turn wireless debugging off when done.

## After reboot

- **Mac:** run `oneplus status` or the desired command. ADB starts on demand; the CLI waits up to eight one-second intervals for an empty list or a single offline transport. No login agent, persistent mirror or unattended clipboard sharing. Restart `oneplus mirror` and reconnect SSH after a disconnect. An existing terminal or scrcpy process cannot survive reboot.
- **Phone:** unlock once, reconnect to a trusted LAN and check Wireless debugging. Android may turn it off or require network approval. Use USB as an alternative. Neither screen wake nor Caffeine is required. Only SSH needs Termux. If ADB works but the SSH banner stalls, see [recovery](SKILL.md#termux-ssh-setup-and-recovery).
- **Owner's Play Termux build only:** its built-in boot receiver supports `~/.termux/boot`. After initial SSH setup and explicit approval, [install the optional startup files](termux-startup.sh) with `oneplus ssh 'sh -s' < termux-startup.sh` from this directory. Review first; requires Bash, pgrep and the dedicated listener/key. Refuses existing startup files; merge by hand instead of overwriting. The boot job runs the key-only loopback server in the foreground of a **background Termux job**, not a visible terminal. The local interactive Bash fallback starts the listener if missing. Neither path opens a LAN listener or holds a permanent wake lock. Do not assume other builds have a boot receiver.
- Lock the Termux card in Recents (card menu → Lock) to protect against Clear all. App info → Battery usage → Allow background activity can increase battery use. Neither prevents force-stop, OEM kills or revoked boot permission. Verify after a real reboot with `oneplus ssh 'echo ready'` **before** launching Termux. For rollback, unlock the card, restore Smart mode and remove only the installed startup job and fallback lines after checking for later edits. Removing hooks does not stop existing sessions.

## Termux font

The [Alacritty normal face](../../alacritty/alacritty.toml) used here is **FiraCode Nerd Font Propo Regular**. Only this face was copied, not Alacritty's size, bold/italic settings or colors. Termux uses its own `~/.termux/font.ttf`; the Mac Brewfile installs the font locally, not on Android. There is no Termux Dotter profile. Do not commit the binary.

After `oneplus status` and a successful `oneplus ssh 'echo ready'`, use the following **only for a requested font change**. Verify the source matches the current normal face first; if installed elsewhere, adjust `font`. Run in a Mac shell. The quoted remote script leaves stdin available for the binary. It rejects a truncated transfer, preserves an existing regular font under a unique name and switches files in the same directory.

```sh
(
  set -eu
  font="$HOME/Library/Fonts/FiraCodeNerdFontPropo-Regular.ttf"
  test -s "$font"
  digest=$(shasum -a 256 "$font" | awk '{print $1}')
  test "${#digest}" = 64
  oneplus ssh "expected=$digest;"'
    set -eu
    umask 077
    mkdir -p ~/.termux
    cd ~/.termux
    test ! -L font.ttf
    tmp=$(mktemp .font.XXXXXX)
    trap "rm -f -- $tmp" EXIT
    cat > "$tmp"
    printf "%s  %s\n" "$expected" "$tmp" | sha256sum -c -
    if test -e font.ttf; then
      test -f font.ttf
      backup=$(mktemp font.backup.XXXXXX)
      cp -p font.ttf "$backup"
      echo "Previous font: $backup"
    else
      echo "Previous font: Termux default"
    fi
    mv "$tmp" font.ttf
    termux-reload-settings
    printf "%s  font.ttf\n" "$expected" | sha256sum -c -
  ' < "$font"
)
```

Keep the reported backup name locally. Confirm Cyrillic and prompt icons visually in Termux; a matching hash does not verify rendering. If reload failed after the move, check the installed file before retrying. To undo, move the **specific** saved backup back to `~/.termux/font.ttf`, or, if no previous font existed, move the installed file aside. Run `termux-reload-settings` in Termux. Never select a backup by wildcard.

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
