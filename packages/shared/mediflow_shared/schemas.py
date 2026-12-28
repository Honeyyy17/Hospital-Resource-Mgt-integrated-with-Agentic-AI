"""Shared Pydantic schemas used across services and agents."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class TriageRequest(BaseModel):
    symptoms: str = Field(min_length=2, max_length=2000)
    duration: str = Field(default="", max_length=120)
    context: str = Field(default="", max_length=1000)
    patient_id: UUID | None = None
    appointment_id: UUID | None = None


class TriageIndicator(BaseModel):
    code: str
    label: str
    severity: str


class TriageResponse(BaseModel):
    acuity_score: int
    level: str
    label: str
    indicators: list[TriageIndicator]
    emergency_guidance: bool
    guidance: str
    recommended_department: str
    explanation: str
    disclaimer: str
    assessment_id: UUID | None = None
    created_at: datetime | None = None


class AgentRunRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=2000)
    patient_id: UUID | None = None
    context: dict[str, Any] = Field(default_factory=dict)
