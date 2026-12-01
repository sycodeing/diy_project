"""Start the Windows login service without allocating a console window."""

from __future__ import annotations

import ctypes
import hashlib
import io
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import socket
import sys
import traceback


PROJECT_ROOT = Path(__file__).resolve().parent
LOG_PATH = PROJECT_ROOT / ".data" / "logs" / "studio.log"


class LogStream(io.TextIOBase):
    """Give pythonw and Uvicorn a real, rotating destination for output."""

    def __init__(self, handler: RotatingFileHandler) -> None:
        self.handler = handler

    @property
    def encoding(self) -> str:
        return "utf-8"

    def writable(self) -> bool:
        return True

    def write(self, message: str) -> int:
        if message.rstrip("\r\n"):
            record = logging.LogRecord(
                "studio", logging.INFO, __file__, 0, message.rstrip("\r\n"), (), None
            )
            self.handler.handle(record)
        return len(message)

    def flush(self) -> None:
        self.handler.flush()


def main() -> int:
    os.chdir(PROJECT_ROOT)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        LOG_PATH, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    sys.stdout = sys.stderr = LogStream(handler)

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_bool
    suffix = hashlib.sha256(str(PROJECT_ROOT).casefold().encode()).hexdigest()[:16]
    mutex = kernel32.CreateMutexW(None, False, f"Local\\DiyProjectXLeadStudio_{suffix}")
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            print("Background service is already running; duplicate launch skipped.")
            return 0
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                listener.bind(("127.0.0.1", 8020))
            except OSError:
                print("127.0.0.1:8020 is already in use; service launch skipped.")
                return 1

            # Reserve the port before importing the app and starting its workers.
            import uvicorn

            console_window = ctypes.windll.kernel32.GetConsoleWindow()
            print(f"Starting X Lead Studio pid={os.getpid()} console_window={console_window}.")
            config = uvicorn.Config(
                "lead_studio.app:app", host="127.0.0.1", port=8020, use_colors=False
            )
            uvicorn.Server(config).run(sockets=[listener])
            return 0
    finally:
        kernel32.CloseHandle(mutex)
        sys.stderr.flush()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc(file=sys.stderr)
        sys.stderr.flush()
        sys.exit(1)
