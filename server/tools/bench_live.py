"""Live worst-case benchmark (S-040): a real server process and N bots standing on one spot, fighting a mob pack.

    python server/tools/bench_live.py [--players 50] [--duration 60] [--port 7790] [--db <file>]

Starts `python -m haelion_server` with HAELION_DEV_CHEATS=1 on a throw-away database, runs the bot scenario `brawl`
against it, and prints the bot summary (tick avg/p95/max from the server's dev_stats, msgs/s, bytes/s per client) plus
the server process' CPU use over the run. The server is stopped through its own process handle.
"""
import argparse
import asyncio
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from haelion_server import bot

ROOT = Path(__file__).resolve().parents[2]


def cpu_seconds(pid: int) -> float:
    """User + kernel CPU time of a process."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = wintypes.HANDLE
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        times = [wintypes.FILETIME() for _ in range(4)]
        try:
            k32.GetProcessTimes(handle, *map(ctypes.byref, times))
        finally:
            k32.CloseHandle(handle)
        return sum((t.dwHighDateTime << 32 | t.dwLowDateTime) for t in times[2:]) / 1e7
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def server_pid(proc: subprocess.Popen) -> int:
    """On Windows a venv's python.exe is a launcher that starts the real interpreter as its child: measure that one."""
    if sys.platform != "win32":
        return proc.pid
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={proc.pid}').ProcessId"],
                         capture_output=True, text=True).stdout.split()
    return int(out[0]) if out else proc.pid


def stop(proc: subprocess.Popen) -> None:
    """Stop the server we started (and its launcher child) by process id, never by name."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.terminate()
    proc.wait(timeout=20)


def wait_for_port(port: int, proc: subprocess.Popen, timeout: float = 30.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if proc.poll() is not None:
            raise SystemExit(f"server exited with {proc.returncode}")
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise SystemExit("server did not start")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, default=50)
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--port", type=int, default=7790)
    ap.add_argument("--db", default=None, help="database file (default: a temporary one)")
    args = ap.parse_args()
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    env = {**os.environ, "HAELION_DEV_CHEATS": "1", "HAELION_PORT": str(args.port), "HAELION_ADMIN_PORT": str(args.port + 1),
           "HAELION_DB_PATH": args.db or str(Path(tmp.name) / "bench.db"), "HAELION_DATA_DIR": str(ROOT / "shared" / "data")}
    log = open(Path(tmp.name) / "server.log", "w")
    proc = subprocess.Popen([sys.executable, "-m", "haelion_server"], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_for_port(args.port, proc)
        time.sleep(1.0)
        pid = server_pid(proc)
        cpu0, t0 = cpu_seconds(pid), time.monotonic()
        stats = asyncio.run(bot.run(f"ws://127.0.0.1:{args.port}", args.players, args.duration, 1, "brawl"))
        elapsed = time.monotonic() - t0
        cpu = cpu_seconds(pid) - cpu0
        print(bot.summary(stats, args.players, elapsed))
        print(f"server CPU: {cpu:.1f} s over {elapsed:.1f} s = {100 * cpu / elapsed:.0f}% of one core")
    finally:
        stop(proc)
        log.close()
        tmp.cleanup()


if __name__ == "__main__":
    main()
