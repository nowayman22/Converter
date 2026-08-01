from __future__ import annotations


def progress_stats(fields: dict[str, str], duration: float) -> tuple[float, float, float]:
    """Compute (percent, speed, eta_seconds) from ffmpeg -progress fields."""
    try:
        elapsed = int(fields.get("out_time_us", "N/A")) / 1_000_000
    except ValueError:
        elapsed = 0.0
    percent = min(100.0, elapsed / duration * 100) if duration > 0 else 0.0
    try:
        speed = float(fields.get("speed", "N/A").rstrip("x"))
    except ValueError:
        speed = 0.0
    remaining = max(0.0, duration - elapsed)
    eta = remaining / speed if speed > 0 else 0.0
    return percent, speed, eta


class ProgressParser:
    """Accumulates chunks of ffmpeg -progress output; a block is complete
    when its progress= line arrives."""

    def __init__(self, duration: float) -> None:
        self.duration = duration
        self._buf = ""
        self._fields: dict[str, str] = {}

    def feed(self, text: str) -> list[tuple[float, float, float]]:
        results: list[tuple[float, float, float]] = []
        self._buf += text
        lines = self._buf.split("\n")
        self._buf = lines.pop()  # keep trailing partial line
        for line in lines:
            key, sep, value = line.partition("=")
            if not sep:
                continue
            key, value = key.strip(), value.strip()
            self._fields[key] = value
            if key == "progress":
                results.append(progress_stats(self._fields, self.duration))
        return results
