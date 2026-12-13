
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict
)


# Allowed severity levels
Severity = Literal[
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL"
]


# Allowed service names
Service = Literal[
    "payment-service",
    "order-service",
    "database",
    "inventory-service",
    "auth-service",
    "notification-service",
]


# Incident lifecycle states
IncidentStatus = Literal[
    "OPEN",
    "INVESTIGATING",
    "AWAITING_APPROVAL",
    "REMEDIATING",
    "VERIFYING",
    "RESOLVED",
    "REJECTED",
    "FAILED"
]


# ---------------------------------------
# Request schema
# ---------------------------------------

class IncidentCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    title: str = Field(
        min_length=3,
        max_length=150
    )

    service: Service

    description: str = Field(
        min_length=10,
        max_length=3000
    )

    severity: Severity = "MEDIUM"


# ---------------------------------------
# Response schema
# ---------------------------------------

class IncidentResponse(BaseModel):

    id: str

    title: str

    service: Service

    description: str

    severity: Severity

    status: IncidentStatus

    root_cause: str | None = None

    remediation: str | None = None

    created_at: str

    updated_at: str
