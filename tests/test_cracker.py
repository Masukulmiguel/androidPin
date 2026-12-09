import sys
import os
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.adb_manager import DeviceInfo
from app.cracker import Cracker, PROFILES, load_pin_list


class FakeAdb:
    """Simula um telemovel Android bloqueado com PIN de 6 digitos."""

    def __init__(self, pin="123456", authorized=True):
        self.pin = pin
        self.authorized = authorized
        self.locked = True
        self.bouncer = False
        self.buffer = ""
        self.screen_on = True
        self.log = []
        self.attempt_count = 0

    def list_devices(self):
        state = "device" if self.authorized else "unauthorized"
        return [DeviceInfo(serial="FAKE01", state=state)]

    def fill_info(self, dev):
        dev.brand = "Fake"
        dev.model = "Emulator"
        dev.android = "13"
        return dev

    def shell(self, serial, command, timeout=15):
        self.log.append(command)
        if not self.authorized:
            return 1, "device unauthorized"
        if command.startswith("uiautomator dump") and "&&" in command:
            if self.bouncer:
                body = '<node resource-id="com.android.systemui:id/keyguard_pin_six_view"/>'
            else:
                body = '<node resource-id="com.android.systemui:id/notification_stack_scroller"/>'
            return 0, "dumped to: /sdcard/_ui.xml\n" + body
        if command.startswith("uiautomator dump"):
            return 0, "dumped"
        if command.startswith("cat "):
            if self.bouncer:
                return 0, '<node resource-id="com.android.systemui:id/keyguard_pin_six_view"/>'
            return 0, '<node resource-id="com.android.systemui:id/notification_stack_scroller"/>'
        if command.startswith("rm "):
            return 0, ""
        if command == "dumpsys window":
            if self.locked:
                return 0, "mDreamingLockscreen=true\nisStatusBarKeyguard=true\nmCurrentFocus=Window{StatusBar}"
            return 0, "mDreamingLockscreen=false\nisStatusBarKeyguard=false\nmCurrentFocus=Window{Launcher}"
        if command == "dumpsys trust":
            return 0, "deviceLocked=%d" % (1 if self.locked else 0)
        if command.startswith("dumpsys power"):
            state = "Awake" if self.screen_on else "Asleep"
            return 0, "mWakefulness=%s" % state
        if command.startswith("wm size"):
            return 0, "Physical size: 720x1520"
        if command.startswith("wm dismiss-keyguard"):
            return 0, ""
        return 0, ""

    def shell_args(self, serial, args, timeout=15):
        self.log.append(" ".join(args))
        if not self.authorized:
            return 1, "device unauthorized"
        if len(args) >= 2 and args[0] == "input" and args[1] == "keyevent":
            for a in args[2:]:
                code, out = self.keyevent(serial, int(a))
                if code != 0:
                    return code, out
            return 0, ""
        return 0, ""

    def input_keyevents(self, serial, codes):
        self.log.append("keyevents %s" % codes)
        if not self.authorized:
            return 1, "device unauthorized"
        for c in codes:
            code, out = self.keyevent(serial, int(c))
            if code != 0:
                return code, out
        return 0, ""

    def unlock_check_fast(self, serial):
        if not self.authorized:
            return None, False
        if not self.locked:
            return False, True
        return True, False

    def input_text(self, serial, text):
        if not self.bouncer:
            return 0, ""
        self.buffer += text
        return 0, ""

    def keyevent(self, serial, code):
        self.log.append("keyevent %d" % code)
        if not self.authorized:
            return 1, "device unauthorized"
        if code == 224:
            self.screen_on = True
            return 0, ""
        if code == 4:
            self.bouncer = False
            self.buffer = ""
            return 0, ""
        if code == 66:
            if not self.locked or not self.bouncer:
                return 0, ""
            self.attempt_count += 1
            if self.buffer == self.pin:
                self.locked = False
            self.bouncer = False
            self.buffer = ""
            return 0, ""
        if 7 <= code <= 16:
            if not self.screen_on:
                return 0, ""
            if not self.bouncer:
                self.bouncer = True
                self.buffer = ""
                return 0, ""
            self.buffer += str(code - 7)
            return 0, ""
        return 0, ""

    def swipe(self, serial, x1, y1, x2, y2, dur=300):
        self.log.append("swipe")
        if self.locked and y1 > y2:
            self.bouncer = True
        return 0, ""

    def motionevent(self, serial, action, x, y):
        return 0, ""

    def wake(self, serial):
        self.screen_on = True
        self.keyevent(serial, 224)

    def screen_size(self, serial):
        return 720, 1520

    def is_screen_on(self, serial):
        return self.screen_on

    def keyguard_state(self, serial):
        if not self.authorized:
            return None
        return self.locked

    def is_authorized_shell(self, serial):
        return self.authorized

    def has_root(self, serial):
        return False

    def remove_lock_root(self, serial):
        return False, "no root"

    def dismiss_keyguard(self, serial):
        pass

    def wait_for_device(self, serial, timeout=10):
        return True


class TestPinList(unittest.TestCase):
    def test_load_pin_list_4(self):
        pins = load_pin_list(4)
        self.assertEqual(len(pins), 10000)
        self.assertEqual(pins[0], "1234")
        self.assertIn("0000", pins)
        self.assertEqual(len(set(pins)), 10000)

    def test_load_pin_list_6(self):
        pins = load_pin_list(6)
        self.assertEqual(len(pins), 1000000)
        self.assertEqual(pins[0], "123456")


class TestCooldown(unittest.TestCase):
    def setUp(self):
        self.c = Cracker(FakeAdb())
        self.p = PROFILES["Padrao"]

    def test_no_cooldown_first_attempts(self):
        for a in range(0, 5):
            self.assertEqual(self.c._cooldown_for(a, self.p), 0.0)

    def test_cooldown_after_5(self):
        self.assertEqual(self.c._cooldown_for(5, self.p), 30.0)

    def test_no_cooldown_6_to_9(self):
        for a in (6, 7, 8, 9):
            self.assertEqual(self.c._cooldown_for(a, self.p), 0.0)

    def test_cooldown_after_10(self):
        self.assertEqual(self.c._cooldown_for(10, self.p), 30.0)

    def test_every_attempt_from_11(self):
        for a in (11, 12, 20, 40):
            self.assertEqual(self.c._cooldown_for(a, self.p), 30.0)

    def test_late_cooldown_from_41(self):
        for a in (41, 50, 100):
            self.assertEqual(self.c._cooldown_for(a, self.p), 60.0)


class TestCrackerFlow(unittest.TestCase):
    def _run_to_end(self, c, timeout=30):
        t0 = time.time()
        while c.running and time.time() - t0 < timeout:
            c.drain_events()
            time.sleep(0.05)
        time.sleep(0.2)
        return c.drain_events()

    def test_success_with_correct_pin(self):
        fake = FakeAdb(pin="123456")
        c = Cracker(fake)
        dev = DeviceInfo(serial="FAKE01", state="device")
        ok = c.start_pin(dev, 6, PROFILES["Padrao"], pins=["111111", "123456"])
        self.assertTrue(ok)
        events = self._run_to_end(c)
        self.assertIsNotNone(c.result)
        self.assertTrue(c.result.success)
        self.assertEqual(c.result.pin, "123456")
        self.assertEqual(c.result.attempts, 2)
        kinds = [k for k, _ in events]
        self.assertIn("success", kinds)

    def test_fail_when_list_exhausted(self):
        fake = FakeAdb(pin="999999")
        c = Cracker(fake)
        dev = DeviceInfo(serial="FAKE01", state="device")
        c.start_pin(dev, 6, PROFILES["Padrao"], pins=["111111", "222222"])
        self._run_to_end(c)
        self.assertIsNotNone(c.result)
        self.assertFalse(c.result.success)
        self.assertEqual(fake.attempt_count, 2)
        self.assertTrue(fake.locked)

    def test_unauthorized_device(self):
        fake = FakeAdb(authorized=False)
        c = Cracker(fake)
        dev = DeviceInfo(serial="FAKE01", state="unauthorized")
        c.start_pin(dev, 6, PROFILES["Padrao"], pins=["123456"])
        t0 = time.time()
        while c.running and time.time() - t0 < 5:
            c.drain_events()
            time.sleep(0.05)
        c.stop()
        self._run_to_end(c, timeout=5)
        self.assertIsNotNone(c.result)
        self.assertFalse(c.result.success)

    def test_stop_button(self):
        fake = FakeAdb(pin="888888")
        c = Cracker(fake)
        dev = DeviceInfo(serial="FAKE01", state="device")
        c.start_pin(dev, 6, PROFILES["Padrao"], pins=["%06d" % i for i in range(50)])
        time.sleep(1.0)
        c.stop()
        self._run_to_end(c, timeout=10)
        self.assertIsNotNone(c.result)
        self.assertFalse(c.result.success)
        self.assertIn("Parado", c.result.message)

    def test_bouncer_detection(self):
        fake = FakeAdb()
        c = Cracker(fake)
        self.assertFalse(c._bouncer_visible("FAKE01"))
        fake.bouncer = True
        self.assertTrue(c._bouncer_visible("FAKE01"))

    def test_show_pin_pad_opens_bouncer(self):
        fake = FakeAdb()
        c = Cracker(fake)
        ok = c._show_pin_pad("FAKE01")
        self.assertTrue(ok)
        self.assertTrue(fake.bouncer)

    def test_try_pin_sequence(self):
        fake = FakeAdb(pin="123456")
        c = Cracker(fake)
        fake.bouncer = True
        ok = c._try_pin("FAKE01", "123456", PROFILES["Padrao"])
        self.assertTrue(ok)
        self.assertFalse(fake.locked)

    def test_try_pin_wrong(self):
        fake = FakeAdb(pin="123456")
        c = Cracker(fake)
        ok = c._try_pin("FAKE01", "654321", PROFILES["Padrao"])
        self.assertTrue(ok)
        self.assertTrue(fake.locked)
        self.assertEqual(fake.attempt_count, 1)


class TestDeviceInfo(unittest.TestCase):
    def test_ready_property(self):
        d = DeviceInfo(serial="X", state="device")
        self.assertTrue(d.ready)
        d2 = DeviceInfo(serial="Y", state="unauthorized")
        self.assertFalse(d2.ready)


if __name__ == "__main__":
    unittest.main(verbosity=2)
