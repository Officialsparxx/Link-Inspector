from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


def timestamp_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class LinkItem:
    name: str
    url: str
    created_at: str = field(default_factory=timestamp_now)
    notes: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "url": self.url,
            "created_at": self.created_at,
            "notes": self.notes,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "LinkItem":
        return cls(
            name=str(payload.get("name") or "Untitled"),
            url=str(payload.get("url") or ""),
            created_at=str(payload.get("created_at") or timestamp_now()),
            notes=str(payload.get("notes") or ""),
            metadata=dict(payload.get("metadata") or {}),
        )


@dataclass
class PageInfo:
    requested_url: str
    final_url: str
    status_code: int
    title: str
    content_type: str
    content_length: int
    elapsed_ms: int
    headers: dict[str, str]
    discovered_links: list[str] = field(default_factory=list)
    snippet: str = ""

    def to_display_text(self) -> str:
        lines = [
            f"Requested URL: {self.requested_url}",
            f"Final URL: {self.final_url}",
            f"Status Code: {self.status_code}",
            f"Title: {self.title}",
            f"Content-Type: {self.content_type}",
            f"Content Length: {self.content_length} bytes",
            f"Response Time: {self.elapsed_ms} ms",
            "",
            "Headers:",
        ]

        if self.headers:
            for key, value in self.headers.items():
                lines.append(f"  {key}: {value}")
        else:
            lines.append("  (none)")

        lines.append("")
        lines.append("Snippet:")
        lines.append(self.snippet or "(no text snippet available)")
        return "\n".join(lines)

