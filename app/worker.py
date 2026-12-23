"""
OpenFEA Asynchronous Worker Threads
Runs long meshing, solving, and adaptive loops off the GUI thread with cancellation support.
"""

from PySide6.QtCore import QThread, Signal
from typing import Callable, Any, Optional


class WorkerThread(QThread):
    """Executes a long-running callable in a dedicated worker thread."""

    progress_signal = Signal(str, float)
    step_signal = Signal(object)
    finished_signal = Signal(object)
    error_signal = Signal(str)

    def __init__(self, target_func: Callable, *args, **kwargs):
        super().__init__()
        self.target_func = target_func
        self.args = args
        self.kwargs = kwargs
        self.is_cancelled = False

    def cancel(self):
        self.is_cancelled = True

    def run(self):
        try:
            # Inject callbacks if accepted
            if "progress_cb" in self.target_func.__code__.co_varnames:
                self.kwargs["progress_cb"] = self._on_progress
            if "step_callback" in self.target_func.__code__.co_varnames:
                self.kwargs["step_callback"] = self._on_step

            result = self.target_func(*self.args, **self.kwargs)
            if not self.is_cancelled:
                self.finished_signal.emit(result)
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self.error_signal.emit(f"{str(e)}\n{tb}")

    def _on_progress(self, msg: str, val: float):
        if not self.is_cancelled:
            self.progress_signal.emit(msg, val)

    def _on_step(self, step_obj: Any):
        if not self.is_cancelled:
            self.step_signal.emit(step_obj)
