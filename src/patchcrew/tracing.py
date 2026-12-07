import json
import time
from pathlib import Path
from typing import Any


class Tracer:
    """Writes JSONL events to a file. Each line is one event."""

    def __init__(self, path: Path):
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = path.open("a", encoding="utf-8")

    def event(self, type_: str, **data: Any) -> None:
        record = {"t": round(time.time(), 3), "type": type_, **data}
        self._fh.write(json.dumps(record) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class NullTracer:
    """Drop-all tracer — used when tracing is disabled."""

    def event(self, type_: str, **data: Any) -> None:
        pass

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass
