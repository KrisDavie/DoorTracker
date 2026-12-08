"""The tracker's files on disk."""

import os
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    """Write a file whole or not at all: to a temporary file beside it, then moved over it."""
    # Named by process, so two trackers saving the same file do not share it
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(text)
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


class FileStorage:
    """A folder of text files: the Storage of gui/Doors/tracker.py that the desktop window uses."""

    def __init__(self, folder: Path):
        self.folder = folder

    def exists(self, name: str) -> bool:
        return (self.folder / name).exists()

    def read(self, name: str) -> str:
        return (self.folder / name).read_text()

    def write(self, name: str, text: str) -> None:
        write_text(self.folder / name, text)

    def location(self, name: str) -> str:
        return str(self.folder / name)
