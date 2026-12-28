"""16 predefined deterministic golden scenarios for MediFlow's 6-agent network."""

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from agents.orchestrator import DeterministicOrchestrator
from database.models import Base, Bed, Department, Doctor, OxygenInventory, Patient, Ventilator, Ward
from database.models.enums import BedStatus, OxygenItemType, OxygenStatus, VentilatorStatus, WardType


@dataclass(frozen=True)
class GoldenScenario:
    scenario_id: str
    prompt: str
    context: dict[str, Any]
    caller_role: str
    expected_intent: str
    expected_agents: list[str]
    expected_final_status: str
    expected_emergency: bool


SCENARIOS: list[GoldenScenario] = [
    GoldenScenario("GS-01", "I have a mild cough and sore throat", {"duration": "2 days"}, "PATIENT", "TRIAGE", ["TriageAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-02", "Severe chest pain and difficulty breathing", {"duration": "sudden"}, "PATIENT", "TRIAGE", ["TriageAgent", "ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", True),
    GoldenScenario("GS-03", "Patient experiencing seizure and unconscious", {}, "NURSE", "TRIAGE", ["TriageAgent", "ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", True),
    GoldenScenario("GS-04", "Find a doctor for palpitations", {"specialization": "Cardiology"}, "PATIENT", "TRIAGE", ["TriageAgent", "AppointmentAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-05", "Check current hospital bed availability", {}, "NURSE", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-06", "Check ICU ward occupancy and capacity", {"ward_type": "ICU"}, "DOCTOR", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-07", "Check oxygen cylinder inventory levels", {}, "RESOURCE_MANAGER", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-08", "Check ventilator availability", {}, "RESOURCE_MANAGER", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-09", "Propose oxygen refill for low cylinder bank", {"auto_propose_refill": True}, "RESOURCE_MANAGER", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "PENDING_APPROVAL", False),
    GoldenScenario("GS-10", "Propose ICU bed assignment for admitted patient", {"proposed_action_type": "bed.assign", "reference": "ICU-B01"}, "RESOURCE_MANAGER", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "PENDING_APPROVAL", False),
    GoldenScenario("GS-11", "Propose ventilator assignment for ICU", {"proposed_action_type": "ventilator.assign", "reference": "VENT-01"}, "RESOURCE_MANAGER", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "PENDING_APPROVAL", False),
    GoldenScenario("GS-12", "Propose bed status update to maintenance", {"proposed_action_type": "bed.status_update", "reference": "GEN-B02"}, "NURSE", "RESOURCE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "PENDING_APPROVAL", False),
    GoldenScenario("GS-13", "Patient has chest pain and needs ICU bed check", {}, "DOCTOR", "EMERGENCY_COORDINATED", ["TriageAgent", "ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", True),
    GoldenScenario("GS-14", "Patient has fever and cough, also check ward capacity", {}, "DOCTOR", "EMERGENCY_COORDINATED", ["TriageAgent", "ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-15", "Forecast 24 hour bed demand", {}, "ADMIN", "SURGE", ["ResourceBrokerAgent", "SurgeAgent", "AlertRoutingAgent", "SafetyAgent"], "COMPLETED", False),
    GoldenScenario("GS-16", "High fever with diabetic context", {"context": "diabetic", "patient_context": "diabetic"}, "PATIENT", "TRIAGE", ["TriageAgent", "SafetyAgent"], "COMPLETED", False),
]


@pytest.fixture()
def seeded_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        dept = Department(name="Cardiology", code="CARDIOLOGY")
        db.add(dept)
        db.flush()
        db.add(Doctor(department_id=dept.id, full_name="Dr. Golden", specialization="Cardiology"))
        ward = Ward(name="ICU", code="ICU", ward_type=WardType.ICU)
        db.add(ward)
        db.flush()
        db.add(Bed(ward_id=ward.id, bed_code="ICU-1", bed_type="ICU", status=BedStatus.AVAILABLE))
        db.add(
            OxygenInventory(
                name="Reserve Cylinders",
                item_type=OxygenItemType.CYLINDER,
                capacity=40,
                available=4,
                unit="cylinders",
                status=OxygenStatus.LOW,
            )
        )
        db.add(Ventilator(asset_tag="VENT-G1", status=VentilatorStatus.AVAILABLE))
        db.add(Patient(id=uuid4(), email="g@test.local", password_hash="x", full_name="Golden Pat"))
        db.commit()
        yield db


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.scenario_id for s in SCENARIOS])
def test_golden_scenario(seeded_session: Session, scenario: GoldenScenario):
    orch = DeterministicOrchestrator(seeded_session)
    res = orch.run(
        prompt=scenario.prompt,
        context=scenario.context,
        caller_role=scenario.caller_role,
        caller_id="golden-eval",
    )
    assert res.intent == scenario.expected_intent
    assert res.routed_agents == scenario.expected_agents
    assert res.final_status == scenario.expected_final_status
    assert res.emergency_guidance is scenario.expected_emergency
    assert set(res.routed_agents) <= {
        "TriageAgent",
        "AppointmentAgent",
        "ResourceBrokerAgent",
        "SurgeAgent",
        "AlertRoutingAgent",
        "SafetyAgent",
    }
