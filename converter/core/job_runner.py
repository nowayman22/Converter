from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

from converter.core.progress import ProgressParser


@dataclass
class Job:
    source: Path
    output: Path
    args: list[str]   # full command line, args[0] is the program
    duration: float   # source duration in seconds


class JobRunner(QObject):
    job_started = Signal(int)
    job_progress = Signal(int, float, float, float)  # row, percent, speed, eta
    job_finished = Signal(int, bool, str)            # row, ok, stderr tail
    queue_finished = Signal()
    log_line = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._jobs: list[tuple[int, Job]] = []
        self._proc: QProcess | None = None
        self._current: tuple[int, Job] | None = None
        self._parser: ProgressParser | None = None
        self._stderr_tail: list[str] = []
        self._cancelled = False

    def running(self) -> bool:
        return self._proc is not None

    def start(self, jobs: list[tuple[int, Job]]) -> None:
        if self.running():
            return
        self._jobs = list(jobs)
        self._cancelled = False
        self._next()

    def cancel(self) -> None:
        self._cancelled = True
        self._jobs.clear()
        if self._proc is not None:
            self._proc.kill()

    def shutdown(self) -> None:
        """Cancel and synchronously wait so partial output cleanup runs."""
        self.cancel()
        if self._proc is not None:
            self._proc.waitForFinished(3000)

    def _release_proc(self) -> None:
        if self._proc is not None:
            self._proc.deleteLater()
            self._proc = None

    def _next(self) -> None:
        if not self._jobs:
            self._current = None
            self.queue_finished.emit()
            return
        row, job = self._jobs.pop(0)
        self._current = (row, job)
        self._parser = ProgressParser(job.duration)
        self._stderr_tail = []
        proc = QProcess(self)
        proc.setProgram(job.args[0])
        proc.setArguments(job.args[1:])
        # Slots capture the specific process so a stale signal from a
        # previous QProcess cannot be misattributed to the current job.
        proc.readyReadStandardOutput.connect(lambda p=proc: self._on_stdout(p))
        proc.readyReadStandardError.connect(lambda p=proc: self._on_stderr(p))
        proc.finished.connect(lambda code, status, p=proc: self._on_finished(p, code, status))
        proc.errorOccurred.connect(lambda error, p=proc: self._on_error(p, error))
        self._proc = proc
        self.job_started.emit(row)
        proc.start()

    def _on_stdout(self, proc: QProcess) -> None:
        if proc is not self._proc or self._current is None or self._parser is None:
            return
        text = bytes(proc.readAllStandardOutput()).decode(errors="replace")
        row, _job = self._current
        for percent, speed, eta in self._parser.feed(text):
            self.job_progress.emit(row, percent, speed, eta)

    def _on_stderr(self, proc: QProcess) -> None:
        if proc is not self._proc:
            return
        text = bytes(proc.readAllStandardError()).decode(errors="replace")
        for line in text.splitlines():
            if line.strip():
                self._stderr_tail.append(line)
                self.log_line.emit(line)
        self._stderr_tail = self._stderr_tail[-15:]

    def _on_error(self, proc: QProcess, error: QProcess.ProcessError) -> None:
        if proc is not self._proc:
            return
        if error == QProcess.ProcessError.FailedToStart and self._current is not None:
            row, _job = self._current
            self._release_proc()
            self._current = None
            self.job_finished.emit(row, False, "ffmpeg failed to start")
            self._next()

    def _on_finished(self, proc: QProcess, code: int, status: QProcess.ExitStatus) -> None:
        if proc is not self._proc or self._current is None:
            return
        row, job = self._current
        ok = (
            status == QProcess.ExitStatus.NormalExit
            and code == 0
            and not self._cancelled
        )
        if not ok and job.output != job.source:
            job.output.unlink(missing_ok=True)
        self._release_proc()
        self._current = None
        self.job_finished.emit(row, ok, "\n".join(self._stderr_tail))
        if self._cancelled:
            self.queue_finished.emit()
            return
        self._next()
