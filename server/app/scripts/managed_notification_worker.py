"""Development Celery child: exit if the owning API process disappears."""

import os
import sys
import threading
import time

from app.integrations.celery import celery_app


def parent_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000, False, pid)
        if not handle:
            return False
        try:
            return kernel.WaitForSingleObject(handle, 0) == 258
        finally:
            kernel.CloseHandle(handle)
    return os.getppid() == pid


def watch_parent(pid: int):
    while parent_alive(pid):
        time.sleep(1)
    # A forced API termination cannot run lifecycle cleanup. SQL leases recover
    # unfinished jobs; do not keep an orphan SMTP worker sending indefinitely.
    os._exit(0)


if __name__ == "__main__":
    if os.environ.get("VMIS_MANAGED_PARENT_PID"):
        threading.Thread(
            target=watch_parent,
            args=(int(os.environ["VMIS_MANAGED_PARENT_PID"]),),
            daemon=True,
        ).start()
    celery_app.worker_main(sys.argv[1:])
