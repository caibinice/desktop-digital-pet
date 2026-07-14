from __future__ import annotations

import ctypes
from ctypes import wintypes

MUTEX_NAME = r"Local\DigitalPetJinTuan-v1"
ERROR_ALREADY_EXISTS = 183


class SingleInstance:
    """Windows named-mutex guard that lives for the application lifetime."""

    def __init__(self) -> None:
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        self._kernel32.CreateMutexW.restype = wintypes.HANDLE
        self._kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._kernel32.CloseHandle.restype = wintypes.BOOL
        self._handle: wintypes.HANDLE | None = None

    def acquire(self) -> bool:
        ctypes.set_last_error(0)
        handle = self._kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            raise OSError(ctypes.get_last_error(), "CreateMutexW failed")
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            self._kernel32.CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        if self._handle:
            self._kernel32.CloseHandle(self._handle)
            self._handle = None
