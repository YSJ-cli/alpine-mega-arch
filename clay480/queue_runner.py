"""供本工具的所有本机副本共用一个队列。只在取得锁并限制资源后启动子进程。"""
import ctypes
from ctypes import wintypes
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time


def run(args):
    if not args:
        raise SystemExit("缺少渲染或编码命令。")
    root = Path(os.environ["LOCALAPPDATA"]) / "ClayRenderQueue"
    root.mkdir(exist_ok=True)
    with (root / "single.lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        while True:
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(3)
        try:
            api = ctypes.WinDLL("kernel32", use_last_error=True)
            api.GetCurrentProcess.restype = wintypes.HANDLE
            proc = api.GetCurrentProcess()
            mask = ctypes.c_size_t()
            system = ctypes.c_size_t()
            api.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
            api.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
            api.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            if not api.GetProcessAffinityMask(proc, ctypes.byref(mask), ctypes.byref(system)):
                raise ctypes.WinError(ctypes.get_last_error())
            first = mask.value & -mask.value
            rest = mask.value ^ first
            if not rest:
                raise SystemExit("可用处理器不足两核。")
            if not api.SetProcessAffinityMask(proc, first | (rest & -rest)):
                raise ctypes.WinError(ctypes.get_last_error())
            if not api.SetPriorityClass(proc, subprocess.IDLE_PRIORITY_CLASS):
                raise ctypes.WinError(ctypes.get_last_error())
            return subprocess.call(args, creationflags=subprocess.IDLE_PRIORITY_CLASS)
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
