"""Symptom assessment (deterministic triage) endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit_log import record_audit
from app.bus import event_bus
from app.db import get_db
from app.security import CurrentUser, get_current_user
from database.models import SymptomAssessment
from mediflow_shared.schemas import TriageRequest
from mediflow_shared.triage import DISCLAIMER, TRIAGE_LEVELS, score_symptoms

router = APIRouter(prefix="/triage", tags=["triage"])


@router.post("/score")
def score_triage(
    body: TriageRequest,
    db: Session = Depends(get_db),
):
    """Deterministically score symptoms and persist an assessment record."""
    result = score_symptoms(body.symptoms, body.duration, body.context)
    assessment = SymptomAssessment(
        patient_id=body.patient_id,
        appointment_id=body.appointment_id,
        symptoms=body.symptoms,
        duration=body.duration,
        context=body.context,
        acuity_score=result["acuity_score"],
        level=result["level"],
        indicators=result["indicators"],
        explanation=result["explanation"],
        emergency_guidance=result["emergency_guidance"],
    )
    db.add(assessment)
    db.flush()

    record_audit(
        db,
        actor_id=str(body.patient_id) if body.patient_id else None,
        actor_type="PATIENT" if body.patient_id else "ANONYMOUS",
        action="triage.scored",
        entity_type="symptom_assessment",
        entity_id=str(assessment.id),
        details={"level": result["level"], "acuity_score": result["acuity_score"]},
    )
    db.commit()
    db.refresh(assessment)

    event_bus.publish(
        topic="triage.scored",
        aggregate_id=str(assessment.id),
        actor_id=str(body.patient_id) if body.patient_id else None,
        payload={
            "assessment_id": str(assessment.id),
            "acuity_score": result["acuity_score"],
            "level": result["level"],
            "emergency_guidance": result["emergency_guidance"],
        },
    )

    return {
        **result,
        "assessment_id": str(assessment.id),
        "created_at": assessment.created_at.isoformat(),
    }


@router.get("/levels")
def list_triage_levels():
    return {
        "disclaimer": DISCLAIMER,
        "levels": [
            {
                "level": lvl.level,
                "min_score": lvl.min_score,
                "max_score": lvl.max_score,
                "label": lvl.label,
                "guidance": lvl.guidance,
            }
            for lvl in TRIAGE_LEVELS
        ],
    }


@router.get("/history")
def triage_history(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(SymptomAssessment).order_by(SymptomAssessment.created_at.desc()).limit(50)
    if user.account_type == "PATIENT":
        stmt = stmt.where(SymptomAssessment.patient_id == user.account_id)
    elif "patients.read" not in user.permissions:
        raise HTTPException(status_code=403, detail="Missing patients.read permission")
    rows = db.scalars(stmt).all()
    return [
        {
            "id": str(row.id),
            "patient_id": str(row.patient_id) if row.patient_id else None,
            "symptoms": row.symptoms,
            "duration": row.duration,
            "context": row.context,
            "acuity_score": row.acuity_score,
            "level": row.level,
            "indicators": row.indicators,
            "explanation": row.explanation,
            "emergency_guidance": row.emergency_guidance,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]
