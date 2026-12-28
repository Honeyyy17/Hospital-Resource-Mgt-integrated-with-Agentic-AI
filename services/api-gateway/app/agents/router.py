"""AI Agent Operations & Command Centre endpoints for the 6-agent network."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agents.orchestrator import DeterministicOrchestrator
from agents.providers import build_provider
from agents.tools.registry import AGENT_TOOL_ALLOWLISTS
from app.bus import event_bus
from app.config import settings
from app.db import get_db
from app.redis_lock import is_duplicate_alert
from app.security import CurrentUser, require_permission
from database.models import AgentTrace, ApprovalRequest, OutboxEvent
from mediflow_shared.schemas import AgentRunRequest

router = APIRouter(prefix="/agents", tags=["agents"])

AGENT_METADATA: list[dict[str, str]] = [
    {
        "name": "TriageAgent",
        "responsibilities": "Symptom intake, deterministic score_symptoms(), red-flag detection, and clinical review guidance.",
    },
    {
        "name": "AppointmentAgent",
        "responsibilities": "Doctor discovery, slot availability checks, conflict detection, and booking proposals.",
    },
    {
        "name": "ResourceBrokerAgent",
        "responsibilities": "ICU/ward bed, ventilator, and oxygen monitoring, shortage detection, and allocation proposals.",
    },
    {
        "name": "SurgeAgent",
        "responsibilities": "Occupancy trends, short-term demand forecasting, ICU overload prediction, and bottleneck detection.",
    },
    {
        "name": "AlertRoutingAgent",
        "responsibilities": "Department/on-duty staff routing, alert deduplication, delivery tracking, and escalation.",
    },
    {
        "name": "SafetyAgent",
        "responsibilities": "Independent deterministic policy gate, RBAC verification, approval requests, and audit trails.",
    },
]


@router.post("/run")
def run_agent_orchestrator(
    body: AgentRunRequest,
    user: CurrentUser = Depends(require_permission("agents.run")),
    db: Session = Depends(get_db),
):
    provider = build_provider(
        provider_name=settings.llm_provider,
        model=settings.llm_model,
        ollama_url=settings.ollama_base_url,
    )
    orchestrator = DeterministicOrchestrator(
        db=db,
        provider=provider,
        dedup_checker=is_duplicate_alert,
    )
    ctx = dict(body.context)
    if body.patient_id and "patient_id" not in ctx:
        ctx["patient_id"] = str(body.patient_id)

    result = orchestrator.run(
        prompt=body.prompt,
        context=ctx,
        caller_role=user.role,
        caller_id=str(user.account_id),
    )

    envelope = event_bus.publish(
        topic="agent.traces",
        aggregate_id=result.trace_id,
        actor_id=str(user.account_id),
        payload={
            "trace_id": result.trace_id,
            "intent": result.intent,
            "routed_agents": result.routed_agents,
            "handoffs": result.handoffs,
            "final_status": result.final_status,
            "latency_ms": result.latency_ms,
        },
    )
    db.add(
        OutboxEvent(
            topic="agent.traces",
            aggregate_id=result.trace_id,
            envelope_json=envelope.model_dump(mode="json"),
            status="PUBLISHED",
            attempts=1,
        )
    )
    db.commit()

    payload = result.model_dump(mode="json")
    if ctx.get("auto_approve") and result.approval_id is not None:
        from app.approvals.router import approve_request

        try:
            exec_res = approve_request(result.approval_id, user=user, db=db)
            payload["auto_approved"] = exec_res
            payload["final_status"] = exec_res["status"]
        except HTTPException as exc:
            payload["auto_approve_error"] = exc.detail
    return payload


@router.get("/roster")
def agents_roster(_user: CurrentUser = Depends(require_permission("agents.read"))):
    return {
        "orchestrator": "deterministic-python",
        "agents": [
            {
                **meta,
                "tools": sorted(AGENT_TOOL_ALLOWLISTS.get(meta["name"], frozenset())),
            }
            for meta in AGENT_METADATA
        ],
    }


@router.get("/health")
def agents_health(
    _user: CurrentUser = Depends(require_permission("agents.read")),
    db: Session = Depends(get_db),
):
    traces = db.scalars(select(AgentTrace).order_by(AgentTrace.created_at.desc()).limit(300)).all()
    agents_out = []
    for meta in AGENT_METADATA:
        name = meta["name"]
        agent_traces = [t for t in traces if t.agent_name.value == name]
        agents_out.append(
            {
                "name": name,
                "responsibilities": meta["responsibilities"],
                "status": "ONLINE",
                "tools": sorted(AGENT_TOOL_ALLOWLISTS.get(name, frozenset())),
                "task_count": len(agent_traces),
                "successful_count": sum(1 for t in agent_traces if t.execution_status.value != "FAILED"),
                "failed_count": sum(1 for t in agent_traces if t.execution_status.value == "FAILED"),
                "last_execution": agent_traces[0].created_at.isoformat() if agent_traces else None,
                "last_task": agent_traces[0].input_summary if agent_traces else None,
                "recent_tools": agent_traces[0].tool_calls[:5] if agent_traces else [],
            }
        )

    total_traces = db.scalar(select(func.count(AgentTrace.id))) or 0
    return {
        "orchestrator": "deterministic-python",
        "provider": settings.llm_provider,
        "total_traces": int(total_traces),
        "agents": agents_out,
    }


@router.get("/traces")
def list_agent_traces(
    agent_name: str | None = None,
    limit: int = 50,
    _user: CurrentUser = Depends(require_permission("agents.read")),
    db: Session = Depends(get_db),
):
    stmt = select(AgentTrace).order_by(AgentTrace.created_at.desc()).limit(min(limit, 200))
    rows = db.scalars(stmt).all()
    if agent_name:
        rows = [r for r in rows if r.agent_name.value == agent_name]
    return [
        {
            "id": str(r.id),
            "trace_id": r.trace_id,
            "request_id": r.request_id,
            "agent_name": r.agent_name.value,
            "input_summary": r.input_summary,
            "tool_calls": r.tool_calls,
            "tool_results": r.tool_results,
            "proposed_action": r.proposed_action,
            "policy_result": r.policy_result,
            "approval_id": str(r.approval_id) if r.approval_id else None,
            "execution_status": r.execution_status.value,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{agent_name}/detail")
def agent_detail(
    agent_name: str,
    _user: CurrentUser = Depends(require_permission("agents.read")),
    db: Session = Depends(get_db),
):
    meta = next((m for m in AGENT_METADATA if m["name"] == agent_name), None)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Unknown agent '{agent_name}'")
    traces = [
        t
        for t in db.scalars(select(AgentTrace).order_by(AgentTrace.created_at.desc()).limit(100)).all()
        if t.agent_name.value == agent_name
    ]
    approvals = [
        a
        for a in db.scalars(select(ApprovalRequest).order_by(ApprovalRequest.requested_at.desc()).limit(50)).all()
        if a.requesting_agent.value == agent_name
    ]
    return {
        **meta,
        "status": "ONLINE",
        "tools": sorted(AGENT_TOOL_ALLOWLISTS.get(agent_name, frozenset())),
        "traces": [
            {
                "id": str(t.id),
                "trace_id": t.trace_id,
                "input_summary": t.input_summary,
                "tool_calls": t.tool_calls,
                "proposed_action": t.proposed_action,
                "policy_result": t.policy_result,
                "execution_status": t.execution_status.value,
                "created_at": t.created_at.isoformat(),
            }
            for t in traces[:25]
        ],
        "approvals": [
            {
                "id": str(a.id),
                "action_type": a.action_type,
                "status": a.status.value,
                "risk_category": a.risk_category.value,
                "reason": a.reason,
                "requested_at": a.requested_at.isoformat(),
            }
            for a in approvals[:20]
        ],
    }
