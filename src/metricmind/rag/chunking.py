"""Split Markdown documents into small passages that each cover one subject."""

from dataclasses import dataclass
from pathlib import Path

MAX_CHARACTERS = 900


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    heading: str
    text: str


def split_document(path: Path) -> list[Chunk]:
    """Split at the headings. A long section is split again between its paragraphs.

    The document title and the heading are added to every passage, because a passage such as
    "It fails at 2%" means nothing without them.
    """
    title, sections = _read_sections(path.read_text(encoding="utf-8"))
    chunks = []
    for heading, body in sections:
        for part in _split_long(body):
            chunks.append(
                Chunk(
                    id=f"{path.name}#{len(chunks) + 1}",
                    source=path.name,
                    heading=heading,
                    text=f"{title}: {heading}\n\n{part}",
                )
            )
    return chunks


def _read_sections(markdown: str) -> tuple[str, list[tuple[str, str]]]:
    title, heading = "", "Introduction"
    lines: list[str] = []
    sections = []
    for line in markdown.splitlines():
        if line.startswith("#"):
            sections.append((heading, "\n".join(lines).strip()))
            lines = []
            heading = line.lstrip("#").strip()
            if not title:
                title, heading = heading, "Introduction"
        else:
            lines.append(line)
    sections.append((heading, "\n".join(lines).strip()))
    return title, [(name, body) for name, body in sections if body]


def _split_long(body: str) -> list[str]:
    parts: list[str] = []
    for paragraph in body.split("\n\n"):
        if parts and len(parts[-1]) + len(paragraph) < MAX_CHARACTERS:
            parts[-1] += f"\n\n{paragraph}"
        else:
            parts.append(paragraph)
    return parts
