from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .models import LinkItem

DEFAULT_DATA_FILE = Path("saved_links.json")


def _normalize_path(path: str | Path | None) -> Path:
    if path is None:
        return DEFAULT_DATA_FILE
    return Path(path)


def load_items(path: str | Path | None = None) -> list[LinkItem]:
    target = _normalize_path(path)
    if not target.exists():
        return []

    try:
        raw_data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    if not isinstance(raw_data, list):
        return []

    items: list[LinkItem] = []
    for payload in raw_data:
        if not isinstance(payload, dict):
            continue
        item = LinkItem.from_dict(payload)
        if item.url:
            items.append(item)
    return items


def save_items(items: Iterable[LinkItem], path: str | Path | None = None) -> None:
    target = _normalize_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    serialized = [item.to_dict() for item in items]
    target.write_text(json.dumps(serialized, indent=2), encoding="utf-8")


def import_items(source_path: str | Path) -> list[LinkItem]:
    return load_items(source_path)


def export_items(items: Iterable[LinkItem], destination_path: str | Path) -> None:
    save_items(items, destination_path)

