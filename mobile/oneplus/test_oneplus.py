import unittest
from unittest.mock import Mock, patch

import oneplus as phone


class PhoneTests(unittest.TestCase):
    @patch.object(phone, "adb")
    def test_wireless_identity(self, adb):
        name = "adb-example-random._adb-tls-connect._tcp"
        rows = f"List of devices attached\n{name}\tdevice"
        state = "CPH2723\n0\nRUNNING_UNLOCKED"
        adb.side_effect = [rows, state, "example", "ok", rows, state, "other"]
        serial, shell = phone.device()
        self.assertEqual(serial, "example")
        shell("true")
        adb.assert_called_with("-s", name, "shell", "true")
        with self.assertRaises(SystemExit):
            phone.device()

    @patch.object(phone.time, "sleep")
    @patch.object(phone, "adb")
    def test_cold_discovery(self, adb, sleep):
        header = "List of devices attached\n"
        adb.side_effect = [
            header,
            header + "usb\toffline",
            header + "usb\tdevice",
            "CPH2723\n0\nRUNNING_UNLOCKED",
        ]
        self.assertEqual(phone.connection()[:2], ("usb", "usb"))
        self.assertEqual(sleep.call_count, 2)

    @patch.object(phone.time, "sleep")
    @patch.object(phone, "adb")
    def test_never_select_between_transports(self, adb, sleep):
        adb.return_value = "List of devices attached\na\tdevice\nb\tdevice"
        with self.assertRaises(SystemExit):
            phone.connection()
        sleep.assert_not_called()

    def setUp(self):
        self.base = {
            "disabled": ["app.off"],
            "removed": ["app.old"],
            "metered": ["app.bg"],
        }

    def test_returned_package_only_disabled(self):
        state = ({"app.old": 10051, "app.off": 10052}, ["app.off"], [])
        self.assertEqual(phone.plan(self.base, *state), [("disable", "app.old")])

    def test_refuse_unrelated_and_shared(self):
        shell = Mock()
        with patch.object(
            phone,
            "inventory",
            return_value=({"app.bg": 10055, "app.other": 10055}, [], []),
        ):
            for app in ("app.other", "app.bg", "app.bg;id"):
                with self.assertRaises(SystemExit):
                    phone.restore(shell, self.base, "metered", app)
        shell.assert_not_called()

    def test_re_resolve_and_verify(self):
        shell = Mock(return_value="")
        ids = {"app.bg": 10100}
        with (
            patch.object(
                phone, "inventory", side_effect=[(ids, [], []), (ids, [], [])]
            ),
            self.assertRaises(SystemExit),
        ):
            phone.restore(shell, self.base, "metered", "app.bg")
        shell.assert_called_once_with(
            "cmd netpolicy add restrict-background-blacklist 10100"
        )

    def test_idle(self):
        self.assertAlmostEqual(phone.duration("5h 42m 13s 480ms"), 20533.48)
        before = {"boot": "a", "start": "b", "mah": 50, "off_s": 12}
        after = dict(before, mah=110, off_s=7212)
        self.assertIn("30.0 mAh/h", phone.rate(before, after))
        for bad in (dict(after, boot="x"), dict(after, mah=0), dict(after, off_s=14)):
            with self.assertRaises(SystemExit):
                phone.rate(before, bad)


class BridgeTests(unittest.TestCase):
    def test_ssh_removes_forward_on_failure(self):
        import bridge

        with (
            patch.object(bridge, "KEY") as key,
            patch.object(phone, "adb", return_value="45678") as adb,
            patch.object(bridge.sp, "call", side_effect=OSError) as call,
        ):
            key.is_file.return_value = True
            with self.assertRaises(OSError):
                bridge.ssh("transport", ["uptime"])
            self.assertIn("45678", call.call_args.args[0])
            self.assertIn("-oStrictHostKeyChecking=ask", call.call_args.args[0])
            adb.assert_called_with(
                "-s", "transport", "forward", "--remove", "tcp:45678"
            )

    def test_status_failure_blocks_mirror(self):
        import bridge

        with (
            patch.object(bridge.sys, "argv", ["oneplus", "mirror"]),
            patch.object(phone, "BASE") as base,
            patch.object(phone, "main", side_effect=SystemExit("Wrong device")),
            patch.object(bridge.os, "execl") as launch,
        ):
            base.is_file.return_value = True
            with self.assertRaisesRegex(SystemExit, "Wrong device"):
                bridge.main()
            launch.assert_not_called()
