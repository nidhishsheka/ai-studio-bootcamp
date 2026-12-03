"""Output schema for the Ticket Triager."""

from enum import StrEnum

from pydantic import BaseModel, Field


class Equipment(StrEnum):
    VENTILATOR = "ventilator"
    INFUSION_PUMP = "infusion_pump"
    PATIENT_MONITOR = "patient_monitor"
    DEFIBRILLATOR = "defibrillator"
    XRAY = "xray"
    ULTRASOUND = "ultrasound"
    ECG = "ecg"
    AUTOCLAVE = "autoclave"
    OTHER = "other"


class Urgency(StrEnum):
    LOW = "low"            # cosmetic / convenience, no clinical impact
    MEDIUM = "medium"      # degraded but usable, workaround exists
    HIGH = "high"          # unusable, backup available
    CRITICAL = "critical"  # patient safety at risk now, or life-support / no backup


class NextAction(StrEnum):
    EMERGENCY_DISPATCH = "emergency_dispatch"            # engineer on site within hours
    SCHEDULE_VISIT = "schedule_visit"                    # routine engineer visit
    REMOTE_SUPPORT = "remote_support"                    # phone / video troubleshooting
    ORDER_SPARE_PART = "order_spare_part"                # fault identified, part needed


class Triage(BaseModel):
    equipment: Equipment
    urgency: Urgency
    hospital: str | None = Field(description="Hospital name exactly as written, or null if not mentioned")
    next_action: NextAction
    reason: str = Field(max_length=200, description="One short sentence explaining the urgency")


TOOL = {
    "name": "record_triage",
    "description": "Record the triage result for one equipment complaint.",
    "input_schema": Triage.model_json_schema(),
}
