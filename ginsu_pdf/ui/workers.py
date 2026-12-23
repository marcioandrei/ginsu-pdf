"""Workers assíncronos em QThread para nunca travar a interface durante operações pesadas."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QThread, Signal


class FunctionWorker(QThread):
    """Executa uma função Python em segundo plano com progresso e cancelamento cooperativo."""

    progress = Signal(int, int, str)
    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self._cancel_requested = False

    def request_cancel(self) -> None:
        self._cancel_requested = True

    def is_cancelled(self) -> bool:
        return self._cancel_requested

    def emit_progress(self, current: int, total: int, message: str) -> None:
        self.progress.emit(current, max(1, total), message)

    def run(self) -> None:
        try:
            result = self._fn(
                *self._args,
                progress_cb=self.emit_progress,
                cancel_check=self.is_cancelled,
                **self._kwargs,
            )
            if self._cancel_requested:
                self.cancelled.emit()
            else:
                self.succeeded.emit(result)
        except Exception as exc:
            if self._cancel_requested or exc.__class__.__name__ == "OperationCancelled":
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))
