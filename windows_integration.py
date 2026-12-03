"""Windows-only desktop integration. Tk stays on its own main thread."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import subprocess
import sys
import threading

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_VALUE = 'MiniMarket'
INSTANCE_NAME = r'Local\MiniMarket.Desktop.63E83799'


def startup_command(executable=None, script=None, frozen=None):
    exe = Path(executable or sys.executable).resolve()
    frozen = getattr(sys, 'frozen', False) if frozen is None else frozen
    if frozen:
        args = [str(exe), '--startup']
    else:
        if exe.name.lower() == 'python.exe' and exe.with_name('pythonw.exe').is_file():
            exe = exe.with_name('pythonw.exe')
        args = [str(exe), str(Path(script or Path(__file__).with_name('mini_market.py')).resolve()), '--startup']
    command = subprocess.list2cmdline(args)
    if len(command) > 260:
        raise ValueError('Windows 登入啟動指令超過 260 字元，請將程式移至較短的路徑。')
    return command


def get_startup():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, kind = winreg.QueryValueEx(key, RUN_VALUE)
            if kind != winreg.REG_SZ:
                raise ValueError('MiniMarket 登入啟動項目不是 REG_SZ，請先檢查 Windows 設定。')
            return value
    except FileNotFoundError:
        return None


def set_startup(enabled, script=None):
    import winreg
    if enabled:
        command = startup_command(script=script)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, command)
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, RUN_VALUE)
        except FileNotFoundError:
            pass


class SingleInstance:
    """A named kernel object, not a stale PID/lock file. Scope: Windows session.

    Second manual launch signals the first instance using an auto-reset event.
    No mutex ownership is needed; the first process keeps its handle alive.
    """
    def __init__(self, name=INSTANCE_NAME):
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        k = self.kernel
        signatures = {
            'CreateEventW': ([ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            'CreateMutexW': ([ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            'SetEvent': ([wintypes.HANDLE], wintypes.BOOL),
            'WaitForSingleObject': ([wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
            'CloseHandle': ([wintypes.HANDLE], wintypes.BOOL),
        }
        for fn, (args, result) in signatures.items():
            f = getattr(k, fn); f.argtypes = args; f.restype = result
        self.event = self.mutex = None
        try:
            self.event = k.CreateEventW(None, False, False, name + '.Activate')
            if not self.event: raise ctypes.WinError(ctypes.get_last_error())
            ctypes.set_last_error(0)
            self.mutex = k.CreateMutexW(None, False, name)
            err = ctypes.get_last_error()
            if not self.mutex: raise ctypes.WinError(err)
            self.primary = err != 183  # ERROR_ALREADY_EXISTS
        except Exception:
            self.close(); raise

    def activate(self):
        if not self.kernel.SetEvent(self.event):
            raise ctypes.WinError(ctypes.get_last_error())

    def requested(self):
        result = self.kernel.WaitForSingleObject(self.event, 0)
        if result == 0xFFFFFFFF: raise ctypes.WinError(ctypes.get_last_error())
        return result == 0

    def close(self):
        for name in ('mutex', 'event'):
            handle = getattr(self, name, None)
            if handle:
                self.kernel.CloseHandle(handle); setattr(self, name, None)


class WindowsTray:
    """pystray Win32 backend runs independently; callbacks enqueue plain strings.

    Missing packages or tray failures leave the main window accessible.
    """
    def __init__(self, messages):
        self.messages = messages
        self.ready = False
        self.stopping = threading.Event()
        self.icon = None
        self.thread = threading.Thread(target=self._run, name='MiniMarketTray', daemon=True)
        self.thread.start()

    def _run(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            # pystray 0.19.5 does not check the result of NIM_ADD. Check it
            # before allowing Tk to withdraw its only accessible window.
            from pystray._util import win32 as shell
            def check_add(result, function, args):
                if args[0] == shell.NIM_ADD and not result:
                    self.ready = False
                    self.messages.put('failed')
                    raise OSError('Windows Shell_NotifyIcon(NIM_ADD) failed')
                return result
            shell.Shell_NotifyIcon.errcheck = check_add
            image = Image.new('RGBA', (64, 64), '#25364a')
            d = ImageDraw.Draw(image)
            d.line([(9, 49), (9, 13)], fill='#b6c5d8', width=3)
            d.line([(9, 49), (56, 49)], fill='#b6c5d8', width=3)
            d.line([(13, 40), (24, 29), (34, 34), (51, 15)], fill='#82cfa9', width=5)
            d.polygon([(45, 15), (54, 12), (53, 23)], fill='#82cfa9')
            def action(name):
                return lambda icon, item: self.messages.put(name)
            self.icon = pystray.Icon('MiniMarket', image, 'Mini Market', menu=pystray.Menu(
                pystray.MenuItem('顯示主視窗', action('show'), default=True),
                pystray.MenuItem('最小化至系統匣', action('hide')),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem('立即更新行情', action('refresh')),
                pystray.MenuItem('到價通知管理', action('alerts')),
                pystray.MenuItem('Windows 常駐設定', action('settings')),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem('結束 Mini Market', action('quit'))))
            if self.stopping.is_set(): return
            def setup(icon):
                if self.stopping.is_set():
                    threading.Thread(target=icon.stop, daemon=True).start(); return
                try:
                    icon.visible = True
                    self.ready = True; self.messages.put('ready')
                except Exception:
                    self.messages.put('failed')
            self.icon.run(setup=setup)
        except Exception:
            pass
        finally:
            self.ready = False
            if not self.stopping.is_set(): self.messages.put('failed')

    def stop(self):
        self.stopping.set(); self.ready = False
        if self.icon is not None:
            # Called by Tk, never by a tray menu callback.
            try: self.icon.stop()
            except Exception: pass
        self.thread.join(timeout=1)
