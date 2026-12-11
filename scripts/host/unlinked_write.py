"""Rewrite a file without touching the other names hardlinked to it."""

import os
from pathlib import Path


def write_text_unlinked(path: Path, text: str) -> None:
    staged = path.with_name(path.name + ".lucy-tmp")
    staged.write_text(text, encoding="utf-8")
    os.replace(staged, path)
