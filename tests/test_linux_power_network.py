import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


class LinuxScriptsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='mock linux ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.power = self.home / 'power'
        self.bat = self.power / 'BAT7'
        self.log = self.home / 'calls'
        self.log.touch()
        # No fallback to host systemctl, sudo, nmcli or notification tools.
        self.env = {
            'HOME': str(self.home),
            'PATH': str(self.bin),
            'XDG_RUNTIME_DIR': str(self.home),
            'POWER_SUPPLY_ROOT': str(self.power),
        }
        for tool in ('dirname', 'rm'):
            (self.bin / tool).symlink_to(shutil.which(tool))
        # The real sleep hook uses a fixed root-owned directory, not user input.
        hook = (SCRIPTS / 'wifi_rest.sh').read_text()
        self.assertIn('marker=/run/', hook)
        self.wifi = self.home / 'wifi_rest.sh'
        self.wifi.write_text(hook.replace('marker=/run/', 'marker=$HOME/'))

    def mock(self, name, body=':'):
        command = self.bin / name
        command.write_text('#!/bin/bash\necho "${0##*/} $*" >> "$HOME/calls"\n' + body + '\n')
        command.chmod(0o700)

    def calls(self):
        return self.log.read_text().splitlines()

    def invoke(self, script, *args, answer='', code=0):
        result = subprocess.run(
            ['/bin/bash', SCRIPTS / script, *args], env=self.env, cwd=self.home,
            input=answer, text=True, capture_output=True, timeout=5, check=False,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        return result

    def battery(self, status, level):
        self.bat.mkdir(parents=True, exist_ok=True)
        for key, value in [('type', 'Battery'), ('status', status), ('capacity', level)]:
            (self.bat / key).write_text(f'{value}\n')

    def test_notification_retry_thresholds_and_reset(self):
        self.battery('Discharging', 15)
        for name, kind in [('AC', 'Mains'), ('Mouse', 'Battery')]:
            supply = self.power / name
            supply.mkdir()
            (supply / 'type').write_text(kind)
            if kind == 'Battery':
                (supply / 'scope').write_text('Device')
        self.mock('notify-send', 'exit 9')
        self.invoke('battery-check.sh', code=9)
        self.mock('notify-send')
        for status, level in [('Discharging', 15), ('Discharging', 12), ('Discharging', 5),
                              ('Charging', 85), ('Full', 100), ('Charging', 84), ('Charging', 85)]:
            self.battery(status, level)
            self.invoke('battery-check.sh')
        calls = self.calls()
        self.assertEqual(len(calls), 5)
        self.assertEqual(calls[0], calls[1])
        self.assertIn('critically low', calls[2])
        self.assertIn('Charge target reached Battery: 85%', calls[3])
        self.assertEqual(calls[3], calls[4])
        self.assertTrue((self.home / 'battery-check.state').exists())

    def test_no_fallback_to_shared_or_linked_notification_state(self):
        self.battery('Discharging', 2)
        self.mock('notify-send')
        (self.home / 'battery-check.state').symlink_to(self.log)
        self.invoke('battery-check.sh', code=1)
        del self.env['XDG_RUNTIME_DIR']
        self.invoke('battery-check.sh', code=1)
        self.assertEqual(self.calls(), [])

    def test_bad_sensor_readings_are_errors(self):
        self.mock('notify-send')
        self.mock('systemctl')
        for script in ('auto_shutdown.sh', 'battery-check.sh'):
            self.battery('Discharging', 'oops')
            self.invoke(script, code=1)
            self.battery('Unknown', 2)
            self.invoke(script, code=1)
            (self.bat / 'status').unlink()
            self.invoke(script, code=1)
        self.assertEqual(self.calls(), [])

    def test_shutdown_requires_continuous_discharge(self):
        self.battery('Discharging', 2)
        self.mock('systemctl')
        self.mock('sleep', '''
if [[ -f $HOME/plugged ]]; then exit 7; fi
: > "$HOME/plugged"
echo Charging > "$POWER_SUPPLY_ROOT/BAT7/status"''')
        self.invoke('auto_shutdown.sh', answer='poweroff\n', code=7)
        self.assertEqual(self.calls(), ['sleep 60', 'sleep 60'])

    def test_shutdown_cancel_and_poweroff_failure(self):
        self.battery('Discharging', 10)
        self.mock('sleep')
        self.mock('systemctl', 'exit 4')
        cancelled = self.invoke('auto_shutdown.sh', answer='\n')
        self.assertIn('cancel', cancelled.stderr)
        self.assertEqual(self.calls(), ['sleep 60'])
        self.invoke('auto_shutdown.sh', answer='poweroff\n', code=4)
        self.assertEqual(self.calls()[1:], ['sleep 60', 'systemctl --no-ask-password poweroff'])

    def test_shutdown_rechecks_after_user_confirmation(self):
        self.battery('Discharging', 4)
        self.mock('sleep')
        self.mock('systemctl')
        startup = self.home / 'bashenv'
        startup.write_text('read() { builtin read "$@" && echo Charging > "$POWER_SUPPLY_ROOT/BAT7/status"; }')
        self.env['BASH_ENV'] = str(startup)
        self.invoke('auto_shutdown.sh', answer='poweroff\n')
        self.assertEqual(self.calls(), ['sleep 60'])

    def test_vpn_query_failure_never_toggles(self):
        self.mock('sudo', 'echo wg0; exit 1')
        status = self.invoke('wireguard-manager.sh', '-s')
        self.assertEqual(json.loads(status.stdout)['alt'], 'unknown')
        self.invoke('wireguard-manager.sh', '-t', code=1)
        self.assertEqual(self.calls(), ['sudo -n wg show interfaces'] * 2)

    def test_vpn_exact_interface_and_toggle_failures(self):
        self.mock('sudo', 'if [[ $2 == wg ]]; then echo "$INTERFACES"; else exit 8; fi')
        for interfaces, status, action in [('wg00 wg1', 'disconnected', 'up'), ('wg1 wg0', 'connected', 'down')]:
            self.env['INTERFACES'] = interfaces
            result = self.invoke('wireguard-manager.sh', '--status')
            self.assertEqual(json.loads(result.stdout)['alt'], status)
            self.invoke('wireguard-manager.sh', '--toggle', code=8)
            self.assertEqual(self.calls()[-1], f'sudo -n wg-quick {action} wg0')

    def test_wifi_only_restores_a_successful_disable_once(self):
        self.mock('sleep')
        self.mock('nmcli', 'if [[ $# == 2 ]]; then echo enabled; fi')
        for phase in ('post', 'pre', 'post', 'post'):
            self.invoke(self.wifi, phase, 'suspend')
        self.assertEqual(self.calls(), [
            'nmcli radio wifi', 'nmcli radio wifi off', 'sleep 3', 'nmcli radio wifi on',
        ])

    def test_wifi_left_alone_if_disabled_or_error(self):
        for command, code in [('echo disabled', 0), ('exit 1', 1), ('echo enabled; [[ $# == 2 ]]', 1)]:
            self.mock('nmcli', command)
            self.invoke(self.wifi, 'pre', 'suspend', code=code)
            self.invoke(self.wifi, 'post', 'suspend')
        self.assertEqual(self.calls(), ['nmcli radio wifi'] * 3 + ['nmcli radio wifi off'])

    def test_wayland_import_before_enabled_daemon_only(self):
        self.env['WAYLAND_DISPLAY'] = 'wayland-7'
        self.mock('systemctl', 'if [[ $2 == is-enabled ]]; then exit 1; fi')
        self.invoke('wayland-session.sh')
        checks = ['systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP',
                  'systemctl --user is-enabled --quiet pinglod.service']
        self.assertEqual(self.calls(), checks)
        self.mock('systemctl')
        self.invoke('wayland-session.sh')
        self.assertEqual(self.calls()[2:], [*checks, 'systemctl --user restart pinglod.service'])
