"""Ingest complete fictional policy editions, each effective until superseded."""

import re
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class Clause(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    title: str
    text: str


class Edition(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: int
    effective: date
    clauses: tuple[Clause, ...]


def parse(source: str) -> Edition:
    header, *sections = source.strip().split("\n## ")
    match = re.fullmatch(r"# WIRE v([1-9]\d*) \| (\d{4}-\d{2}-\d{2})", header.strip())
    if not match:
        raise ValueError("Expected wire policy version and effective date")
    clauses = {}
    for section in sections:
        heading, _, body = section.partition("\n")
        key, _, title = heading.partition(" | ")
        if not re.fullmatch(r"W[0-9]{2}", key) or key in clauses:
            raise ValueError("Invalid or duplicate clause identifier")
        if not title.strip() or not body.strip() or re.search(r"^#", body, re.M):
            raise ValueError("Invalid policy clause")
        clauses[key] = Clause(code=key, title=title.strip(), text=body.strip())
    if not {"W01", "W02", "W03"} <= clauses.keys():
        raise ValueError("Missing required wire controls")
    return Edition(version=int(match[1]), effective=date.fromisoformat(match[2]),
                   clauses=tuple(clauses.values()))


def load_editions(folder: Path) -> tuple[Edition, ...]:
    editions = sorted((parse(p.read_text(encoding="utf8")) for p in folder.glob("*.md")),
                      key=lambda e: e.effective)
    if not editions:
        raise ValueError("Empty handbook")
    for old, new in zip(editions, editions[1:]):
        if old.effective == new.effective or old.version >= new.version:
            raise ValueError("Ambiguous policy history")
    return tuple(editions)


EDITIONS = load_editions(Path(__file__).with_name("policies"))


def effective_on(day: date) -> Edition | None:
    return next((e for e in reversed(EDITIONS) if e.effective <= day), None)
