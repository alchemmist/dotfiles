#!/bin/sh
# Run inside the approved Termux account only; never replace existing hooks.

set -eu
umask 077
cd "$HOME"
test -x bin/oneplus-ssh && test -s .ssh/oneplus_mac.pub || exit 1
mkdir -p .termux/boot
boot=.termux/boot/20-oneplus-ssh
test ! -e "$boot" && test ! -L "$boot" && test ! -e .bashrc && test ! -L .bashrc || exit 2
set -C
cat > "$boot" <<'BOOT'
#!/data/data/com.termux/files/usr/bin/sh
set -eu
umask 077
export PREFIX=/data/data/com.termux/files/usr HOME=/data/data/com.termux/files/home
export PATH="$PREFIX/bin:/system/bin"
test -s "$HOME/.ssh/oneplus_mac.pub" || exit 1
if pgrep -x sshd >/dev/null; then exit 0; fi
exec sshd -D -f /dev/null -p 18022 -o ListenAddress=127.0.0.1 -o AuthenticationMethods=publickey -o PasswordAuthentication=no -o AuthorizedKeysFile=.ssh/oneplus_mac.pub -o DisableForwarding=yes
BOOT
chmod 700 "$boot"
cat > .bashrc <<'BASH'
# Start the dedicated loopback listener on a local Termux session if boot was missed.
if [[ $- == *i* && -z ${SSH_CONNECTION:-} && -x "$HOME/bin/oneplus-ssh" ]] && ! pgrep -x sshd >/dev/null; then
    "$HOME/bin/oneplus-ssh"
fi
BASH
sh -n "$boot"
bash -n .bashrc
sshd -t -f /dev/null -p 18022 -o ListenAddress=127.0.0.1 -o AuthenticationMethods=publickey -o PasswordAuthentication=no -o AuthorizedKeysFile=.ssh/oneplus_mac.pub -o DisableForwarding=yes
echo startup-ready
