import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

ADB_TIMEOUT = 15


def _candidate_adb_paths() -> List[str]:
    paths = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        paths.append(os.path.join(exe_dir, "platform-tools", "adb.exe"))
        base = getattr(sys, "_MEIPASS", exe_dir)
        paths.append(os.path.join(base, "platform-tools", "adb.exe"))
    else:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths.append(os.path.join(root, "platform-tools", "adb.exe"))
    paths.append(os.path.join(os.path.expandvars(r"%LOCALAPPDATA%"), "Android", "Sdk", "platform-tools", "adb.exe"))
    for p in paths:
        if os.path.isfile(p):
            return p, paths
    return None, paths


def find_adb() -> Optional[str]:
    found, _ = _candidate_adb_paths()
    if found:
        return found
    import shutil
    return shutil.which("adb")


@dataclass
class DeviceInfo:
    serial: str
    state: str  # device / unauthorized / offline / absent
    model: str = ""
    brand: str = ""
    android: str = ""

    @property
    def ready(self) -> bool:
        return self.state == "device"


class AdbManager:
    def __init__(self):
        self.adb = find_adb()

    def ensure_adb(self) -> bool:
        self.adb = find_adb()
        return self.adb is not None

    def _run(self, args: List[str], timeout: int = ADB_TIMEOUT) -> Tuple[int, str]:
        if not self.adb:
            return 127, "adb nao encontrado"
        cmd = [self.adb] + args
        try:
            creationflags = 0
            if os.name == "nt":
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=creationflags,
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            return proc.returncode, out.strip()
        except subprocess.TimeoutExpired:
            return 124, "timeout"
        except OSError as e:
            return 1, str(e)

    def start_server(self):
        self._run(["start-server"], timeout=10)

    def kill_server(self):
        self._run(["kill-server"], timeout=10)

    def list_devices(self) -> List[DeviceInfo]:
        code, out = self._run(["devices"])
        devices = []
        for line in out.splitlines():
            line = line.strip()
            if not line or line.startswith("List of devices") or line.startswith("*"):
                continue
            parts = line.split()
            if len(parts) >= 2:
                serial, state = parts[0], parts[1]
                devices.append(DeviceInfo(serial=serial, state=state))
        return devices

    def get_primary_device(self) -> Optional[DeviceInfo]:
        devs = self.list_devices()
        for d in devs:
            if d.state == "device":
                return d
        return devs[0] if devs else None

    def fill_info(self, dev: DeviceInfo) -> DeviceInfo:
        if dev.state != "device":
            return dev
        _, brand = self._run(["-s", dev.serial, "shell", "getprop", "ro.product.brand"])
        _, model = self._run(["-s", dev.serial, "shell", "getprop", "ro.product.model"])
        _, ver = self._run(["-s", dev.serial, "shell", "getprop", "ro.build.version.release"])
        dev.brand = brand.strip() or "?"
        dev.model = model.strip() or "?"
        dev.android = ver.strip() or "?"
        return dev

    def shell(self, serial: str, command: str, timeout: int = ADB_TIMEOUT) -> Tuple[int, str]:
        return self._run(["-s", serial, "shell", command], timeout=timeout)

    def shell_args(self, serial: str, args: List[str], timeout: int = ADB_TIMEOUT) -> Tuple[int, str]:
        return self._run(["-s", serial, "shell"] + args, timeout=timeout)

    def input_text(self, serial: str, text: str) -> Tuple[int, str]:
        return self._run(["-s", serial, "shell", "input", "text", text])

    def keyevent(self, serial: str, code: int) -> Tuple[int, str]:
        return self._run(["-s", serial, "shell", "input", "keyevent", str(code)])

    def swipe(self, serial: str, x1: int, y1: int, x2: int, y2: int, dur_ms: int = 300) -> Tuple[int, str]:
        return self._run(
            ["-s", serial, "shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(dur_ms)]
        )

    def motionevent(self, serial: str, action: str, x: int, y: int) -> Tuple[int, str]:
        return self._run(
            ["-s", serial, "shell", "input", "motionevent", action.upper(), str(x), str(y)]
        )

    def wake(self, serial: str):
        self.keyevent(serial, 224)  # KEYCODE_WAKEUP
        time.sleep(0.3)
        code, out = self.shell(serial, "dumpsys power | grep -i mWakefulness=")
        if "Asleep" in out or "Dozing" in out:
            self.keyevent(serial, 224)
            time.sleep(0.3)

    def screen_size(self, serial: str) -> Tuple[int, int]:
        code, out = self.shell(serial, "wm size")
        m = re.search(r"(\d+)x(\d+)", out)
        if m:
            return int(m.group(1)), int(m.group(2))
        return 1080, 2400

    def is_screen_on(self, serial: str) -> bool:
        code, out = self.shell(serial, "dumpsys power")
        if "mWakefulness=Awake" in out or "mWakefulness=awake" in out:
            return True
        if "Display Power: state=ON" in out:
            return True
        return False

    def keyguard_state(self, serial: str) -> Optional[bool]:
        """True = bloqueado, False = desbloqueado, None = desconhecido."""
        code, out = self.shell(serial, "dumpsys window")
        if code != 0 or not out:
            return None

        m = re.search(r"mDreamingLockscreen=(true|false)", out)
        if m:
            return m.group(1) == "true"

        m = re.search(r"isStatusBarKeyguard=(true|false)", out)
        if m:
            return m.group(1) == "true"

        m = re.search(r"mCurrentFocus=Window\{[^}]*\s+u\d\s+([^/\s\}]+)", out)
        if m:
            comp = m.group(1).lower()
            locked_markers = ("statusbar", "keyguard", "systemui", "lockscreen")
            unlocked_markers = ("launcher", "home", "recents")
            if any(k in comp for k in unlocked_markers):
                return False
            if any(k in comp for k in locked_markers):
                return True
        return None

    def unlock_check_fast(self, serial: str) -> Tuple[Optional[bool], bool]:
        """Verificacao rapida numa unica chamada ADB.
        Devolve (bloqueado, confirmado_desbloqueado)."""
        cmd = ("dumpsys window | grep -E 'isStatusBarKeyguard|mDreamingLockscreen'; "
               "dumpsys trust | grep deviceLocked")
        code, out = self.shell(serial, cmd, timeout=10)
        if code != 0 or not out:
            return None, False
        locked = None
        m = re.search(r"isStatusBarKeyguard=(true|false)", out)
        if m:
            locked = m.group(1) == "true"
        else:
            m = re.search(r"mDreamingLockscreen=(true|false)", out)
            if m:
                locked = m.group(1) == "true"
        trusted = "deviceLocked=0" in out
        if locked is False and trusted:
            return False, True
        return locked, False

    def input_keyevents(self, serial: str, codes: List[int]) -> Tuple[int, str]:
        """Envia varios keyevents numa unica chamada ADB."""
        args = " ".join(str(c) for c in codes)
        return self._run(["-s", serial, "shell", "input", "keyevent", *map(str, codes)])

    def is_authorized_shell(self, serial: str) -> bool:
        code, _ = self.shell(serial, "echo ok")
        return code == 0

    def has_root(self, serial: str) -> bool:
        code, out = self.shell(serial, "su -c id")
        if code == 0 and "uid=0" in out:
            return True
        code, out = self.shell(serial, "id")
        return code == 0 and "uid=0" in out

    def remove_lock_root(self, serial: str) -> Tuple[bool, str]:
        cmds = [
            "su -c 'rm -f /data/system/locksettings.db /data/system/locksettings.db-wal /data/system/locksettings.db-shm'",
            "su -c 'rm -f /data/system/gesture.key /data/system/password.key'",
            "su -c 'rm -f /data/system/locksettings.db.backup'",
        ]
        results = []
        ok_any = False
        for c in cmds:
            code, out = self.shell(serial, c, timeout=20)
            results.append(out)
            if code == 0 and "Permission denied" not in out and "not found" not in out:
                ok_any = True
        if ok_any:
            return True, "Ficheiros de bloqueio removidos. A reiniciar o telemóvel..."
        return False, "\n".join(results) or "Sem root ou sem permissao"

    def dismiss_keyguard(self, serial: str):
        self.shell(serial, "wm dismiss-keyguard")
        time.sleep(0.3)

    def wait_for_device(self, serial: str, timeout: int = 10) -> bool:
        code, out = self._run(["-s", serial, "wait-for-device"], timeout=timeout)
        return code == 0
