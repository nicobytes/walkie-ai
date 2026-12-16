"""Development input backend: terminal keys stand in for the GPIO buttons.

Terminals do not report key-up events, so space is a toggle: press once to
start recording, press again to stop (the physical button is hold-to-talk).
"""

from __future__ import annotations

import logging
import os
import select
import sys
import termios
import threading
import tty
from collections.abc import Callable
from typing import Any

from walkie.hw.base import InputEvent

log = logging.getLogger(__name__)

_KEYMAP = {"m": "model", "l": "lang", "r": "reset", "q": "quit"}


class KeyboardInput:
    name = "keyboard"

    def __init__(self) -> None:
        self._emit: Callable[[InputEvent], None] | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._fd: int | None = None
        self._old_attrs: list[Any] | None = None
        self._recording = False

    def start(self, emit: Callable[[InputEvent], None]) -> None:
        self._emit = emit
        if not sys.stdin.isatty():
            log.warning("stdin is not a TTY; keyboard input disabled")
            return
        fd = sys.stdin.fileno()
        self._fd = fd
        self._old_attrs = termios.tcgetattr(fd)
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="keyboard-input", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        fd = self._fd
        emit = self._emit
        assert fd is not None and emit is not None
        tty.setcbreak(fd)
        try:
            while not self._stop.is_set():
                ready, _, _ = select.select([fd], [], [], 0.1)
                if not ready:
                    continue
                char = os.read(fd, 1).decode("utf-8", errors="ignore").lower()
                if char == " ":
                    self._recording = not self._recording
                    kind = "ptt_press" if self._recording else "ptt_release"
                    emit(InputEvent(kind))
                elif char in _KEYMAP:
                    emit(InputEvent(_KEYMAP[char]))
        finally:
            if self._old_attrs is not None:
                termios.tcsetattr(fd, termios.TCSADRAIN, self._old_attrs)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
