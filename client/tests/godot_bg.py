"""Run Godot with a real renderer but without any window popping up: python client/tests/godot_bg.py -s res://tests/x.gd -- args

The process starts on its own hidden Win32 desktop, so it never shows up or takes the focus. Output is passed through, the exit
code is kept. GODOT overrides the executable, GODOT_TIMEOUT (seconds, default 600) kills a hung run.
"""
import ctypes
import glob
import os
import subprocess
import sys
from ctypes import wintypes as w
from pathlib import Path

CLIENT = Path(__file__).resolve().parents[1]
DESKTOP = "haelion_bg"
PATTERN = r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\GodotEngine.GodotEngine*\**\Godot_v4.7.2-stable*_win64.exe"


class StartupInfo(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("lpReserved", w.LPWSTR), ("lpDesktop", w.LPWSTR), ("lpTitle", w.LPWSTR),
                ("dwX", w.DWORD), ("dwY", w.DWORD), ("dwXSize", w.DWORD), ("dwYSize", w.DWORD),
                ("dwXCountChars", w.DWORD), ("dwYCountChars", w.DWORD), ("dwFillAttribute", w.DWORD),
                ("dwFlags", w.DWORD), ("wShowWindow", w.WORD), ("cbReserved2", w.WORD), ("lpReserved2", w.LPVOID),
                ("hStdInput", w.HANDLE), ("hStdOutput", w.HANDLE), ("hStdError", w.HANDLE)]


class ProcessInfo(ctypes.Structure):
    _fields_ = [("hProcess", w.HANDLE), ("hThread", w.HANDLE), ("dwProcessId", w.DWORD), ("dwThreadId", w.DWORD)]


def main() -> int:
    exe = os.environ.get("GODOT") or next(iter(glob.glob(os.path.expandvars(PATTERN), recursive=True)), "")
    if not exe:
        print("Godot not found (set GODOT)")
        return 1
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.CreateDesktopW.restype = w.HANDLE
    u32.CreateDesktopW.argtypes = [w.LPCWSTR, w.LPVOID, w.LPVOID, w.DWORD, w.DWORD, w.LPVOID]
    k32.GetStdHandle.restype = w.HANDLE
    k32.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k32.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    k32.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
    k32.SetHandleInformation.argtypes = [w.HANDLE, w.DWORD, w.DWORD]
    desk = u32.CreateDesktopW(DESKTOP, None, None, 0, 0x10000000, None)  # GENERIC_ALL
    if not desk:
        print("CreateDesktop failed", ctypes.get_last_error())
        return 1
    si = StartupInfo(cb=ctypes.sizeof(StartupInfo), lpDesktop=DESKTOP, dwFlags=0x100)  # STARTF_USESTDHANDLES
    for field, std in (("hStdInput", -10), ("hStdOutput", -11), ("hStdError", -12)):
        h = k32.GetStdHandle(w.DWORD(std & 0xFFFFFFFF))
        if h:
            k32.SetHandleInformation(h, 1, 1)
        setattr(si, field, h)
    cmd = ctypes.create_unicode_buffer(subprocess.list2cmdline([exe, "--path", str(CLIENT), *sys.argv[1:]]))
    pi = ProcessInfo()
    if not k32.CreateProcessW(None, cmd, None, None, True, 0x4000, None, str(CLIENT), ctypes.byref(si), ctypes.byref(pi)):
        print("CreateProcess failed", ctypes.get_last_error())
        return 1
    limit = int(os.environ.get("GODOT_TIMEOUT", "600")) * 1000
    if k32.WaitForSingleObject(pi.hProcess, limit) != 0:
        k32.TerminateProcess(pi.hProcess, 124)
        k32.WaitForSingleObject(pi.hProcess, 5000)
        print("Godot timed out")
    code = w.DWORD()
    k32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
    return code.value


if __name__ == "__main__":
    sys.exit(main())
