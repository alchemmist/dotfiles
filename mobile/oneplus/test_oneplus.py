import unittest
from unittest.mock import Mock, patch

import oneplus as phone


class PhoneTests(unittest.TestCase):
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
