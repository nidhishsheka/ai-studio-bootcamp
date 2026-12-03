"""Read a tickets CSV and split rows into valid tickets and errors."""

import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from tickets.models import Ticket

log = logging.getLogger(__name__)


@dataclass
class RowError:
    line: int  # line number in the CSV (header is line 1)
    messages: list[str]


@dataclass
class LoadResult:
    valid: list[Ticket] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)


def load_tickets(path: str | Path) -> LoadResult:
    result = LoadResult()
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            try:
                result.valid.append(Ticket.model_validate(row))
            except ValidationError as e:
                msgs = [f"{'.'.join(map(str, err['loc'])) or 'row'}: {err['msg']}" for err in e.errors()]
                result.errors.append(RowError(line_no, msgs))
                log.warning("line %d rejected: %s", line_no, "; ".join(msgs))
    log.info("loaded %s: %d valid, %d invalid", path, len(result.valid), len(result.errors))
    return result
