"""Pydantic model for one AMC/service ticket row."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Status(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class Ticket(BaseModel):
    ticket_id: str = Field(pattern=r"^TKT-\d{4}$")
    hospital: str = Field(min_length=2)
    equipment: str = Field(min_length=2)
    serial_no: str = Field(min_length=3)
    issue: str = Field(min_length=5)
    priority: Priority
    status: Status
    opened_on: date
    closed_on: date | None = None
    amc_covered: bool

    @field_validator("hospital", "equipment", "issue")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()

    @field_validator("priority", "status", mode="before")
    @classmethod
    def lowercase_enum(cls, v: object) -> object:
        # Accept "High" or " CRITICAL " from messy CSVs.
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("closed_on", mode="before")
    @classmethod
    def blank_is_none(cls, v: object) -> object:
        return None if v in ("", None) else v

    @model_validator(mode="after")
    def check_dates(self) -> "Ticket":
        if self.status == Status.CLOSED and self.closed_on is None:
            raise ValueError("closed tickets need a closed_on date")
        if self.closed_on and self.closed_on < self.opened_on:
            raise ValueError("closed_on is before opened_on")
        return self
