"""Central Deterministic Orchestrator coordinating MediFlow's Six-Agent AI Network."""

import re
import time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from agents.alert_routing_agent import AlertRoutingAgent
from agents.appointment_agent import AppointmentAgent
from agents.providers import LLMProvider, MockProvider
from agents.resource_broker_agent import ResourceBrokerAgent
from agents.safety_agent import SafetyAgent
from agents.schemas import AgentOutput, OrchestratorResult, ProposedAction
from agents.surge_agent import SurgeAgent
from agents.tools.hospital_tools import build_tool_registry
from agents.triage_agent import TriageAgent
from database.models import AgentTrace
from database.models.enums import TraceActor, TraceStatus


def _has_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(k)}", text) for k in keywords)


def classify_intent(prompt: str, context: dict[str, Any] | None = None) -> str:
    ctx = context or {}
    if ctx.get("intent"):
        return str(ctx["intent"]).upper()
    text = prompt.lower()

    has_triage = _has_keyword(
        text,
        ("symptom", "pain", "fever", "breath", "cough", "triage", "dizzy", "headache", "seizure", "unconscious", "stroke", "bleeding", "fainting", "palpitation"),
    )
    has_appt = _has_keyword(text, ("doctor", "appointment", "book", "slot", "schedule", "reschedule"))
    has_resource = _has_keyword(text, ("bed", "icu", "ccu", "ward", "oxygen", "cylinder", "ventilator", "capacity", "shortage", "refill"))
    has_surge = _has_keyword(text, ("forecast", "surge", "trend", "bottleneck", "overload", "predict"))
    has_alert = _has_keyword(text, ("alert", "notify", "escalate", "on-duty"))

    if ctx.get("proposed_action_type") in ("bed.assign", "oxygen.refill", "ventilator.assign", "bed.status_update", "ventilator.status_update"):
        return "RESOURCE"
    if has_triage and has_resource:
        return "EMERGENCY_COORDINATED"
    if has_surge:
        return "SURGE"
    if has_alert and not has_triage and not has_resource:
        return "ALERT"
    if has_resource:
        return "RESOURCE"
    if has_appt and not has_triage:
        return "APPOINTMENT"
    if has_triage or ctx.get("symptoms"):
        return "TRIAGE"
    if ctx.get("doctor_id"):
        return "APPOINTMENT"
    return "RESOURCE"


class DeterministicOrchestrator:
    def __init__(self, db: Session, provider: LLMProvider | None = None, dedup_checker=None) -> None:
        self.db = db
        self.provider = provider or MockProvider()
        self.registry = build_tool_registry(db, dedup_checker=dedup_checker)
        self.triage_agent = TriageAgent(self.registry, self.provider)
        self.appointment_agent = AppointmentAgent(self.registry, self.provider)
        self.resource_broker_agent = ResourceBrokerAgent(self.registry, self.provider)
        self.surge_agent = SurgeAgent(self.registry, self.provider)
        self.alert_routing_agent = AlertRoutingAgent(self.registry, self.provider)
        self.safety_agent = SafetyAgent(self.registry, self.provider)

    def _record_trace(
        self,
        *,
        trace_id: str,
        request_id: str,
        agent_name: TraceActor,
        input_summary: str,
        output: AgentOutput,
        policy_result: str | None = None,
        approval_id: UUID | None = None,
        exec_status: TraceStatus = TraceStatus.RECORDED,
    ) -> None:
        self.db.add(
            AgentTrace(
                trace_id=trace_id,
                request_id=request_id,
                agent_name=agent_name,
                input_summary=input_summary[:500],
                tool_calls=[t.model_dump() for t in output.tool_calls],
                tool_results=[{"tool": t.tool_name, "ok": t.success, "summary": t.result_summary} for t in output.tool_calls],
                proposed_action=output.proposed_action.model_dump() if output.proposed_action else None,
                policy_result=policy_result,
                approval_id=approval_id,
                execution_status=exec_status,
            )
        )

    def run(
        self,
        *,
        prompt: str,
        context: dict[str, Any] | None = None,
        caller_role: str | None = None,
        caller_id: str | None = None,
    ) -> OrchestratorResult:
        started = time.perf_counter()
        ctx = context or {}
        trace_id = f"tr-{uuid4().hex[:12]}"
        request_id = f"req-{uuid4().hex[:12]}"
        intent = classify_intent(prompt, ctx)

        routed: list[str] = []
        handoffs: list[str] = []
        outputs: dict[str, AgentOutput] = {}
        warnings: list[str] = []
        proposal: ProposedAction | None = None
        emergency_guidance = False

        # 1. Triage path
        if intent in ("TRIAGE", "EMERGENCY_COORDINATED"):
            t_out = self.triage_agent.run(prompt, ctx)
            routed.append(self.triage_agent.name)
            outputs[self.triage_agent.name] = t_out
            emergency_guidance = bool(t_out.data.get("assessment", {}).get("emergency_guidance"))
            self._record_trace(
                trace_id=trace_id,
                request_id=request_id,
                agent_name=TraceActor.TRIAGE,
                input_summary=prompt,
                output=t_out,
            )
            if t_out.handoff_to == "AppointmentAgent":
                handoffs.append("TriageAgent->AppointmentAgent")

        # 2. Appointment path
        if intent == "APPOINTMENT" or (
            self.triage_agent.name in outputs and outputs[self.triage_agent.name].handoff_to == "AppointmentAgent"
        ):
            a_out = self.appointment_agent.run(prompt, ctx)
            routed.append(self.appointment_agent.name)
            outputs[self.appointment_agent.name] = a_out
            if a_out.proposed_action:
                proposal = a_out.proposed_action
            self._record_trace(
                trace_id=trace_id,
                request_id=request_id,
                agent_name=TraceActor.APPOINTMENT,
                input_summary=prompt,
                output=a_out,
                exec_status=TraceStatus.PROPOSED if a_out.proposed_action else TraceStatus.RECORDED,
            )

        # 3. ResourceBroker path
        need_resource = intent in ("RESOURCE", "EMERGENCY_COORDINATED", "SURGE") or (
            self.triage_agent.name in outputs and outputs[self.triage_agent.name].handoff_to == "ResourceBrokerAgent"
        )
        if need_resource:
            if self.triage_agent.name in outputs:
                handoffs.append("TriageAgent->ResourceBrokerAgent")
            rb_out = self.resource_broker_agent.run(prompt, ctx)
            routed.append(self.resource_broker_agent.name)
            outputs[self.resource_broker_agent.name] = rb_out
            warnings.extend(rb_out.data.get("warnings", []))
            if rb_out.proposed_action:
                proposal = rb_out.proposed_action
            self._record_trace(
                trace_id=trace_id,
                request_id=request_id,
                agent_name=TraceActor.RESOURCE_BROKER,
                input_summary=prompt,
                output=rb_out,
                exec_status=TraceStatus.PROPOSED if rb_out.proposed_action else TraceStatus.RECORDED,
            )

        # 4. Surge forecasting path
        if intent == "SURGE" or (
            self.resource_broker_agent.name in outputs and outputs[self.resource_broker_agent.name].handoff_to == "SurgeAgent"
        ):
            if self.resource_broker_agent.name in outputs:
                handoffs.append("ResourceBrokerAgent->SurgeAgent")
            sg_out = self.surge_agent.run(prompt, ctx)
            routed.append(self.surge_agent.name)
            outputs[self.surge_agent.name] = sg_out
            for w in sg_out.data.get("warnings", []):
                if w not in warnings:
                    warnings.append(w)
            self._record_trace(
                trace_id=trace_id,
                request_id=request_id,
                agent_name=TraceActor.SURGE,
                input_summary=prompt,
                output=sg_out,
            )

        # 5. AlertRouting path
        if intent == "ALERT" or warnings:
            if self.surge_agent.name in outputs:
                handoffs.append("SurgeAgent->AlertRoutingAgent")
            al_out = self.alert_routing_agent.run(prompt, warnings=warnings, context=ctx)
            routed.append(self.alert_routing_agent.name)
            outputs[self.alert_routing_agent.name] = al_out
            self._record_trace(
                trace_id=trace_id,
                request_id=request_id,
                agent_name=TraceActor.ALERT_ROUTING,
                input_summary=prompt,
                output=al_out,
            )

        # 6. Mandatory SafetyAgent gate
        routed.append(self.safety_agent.name)
        s_out = self.safety_agent.run(
            proposal=proposal,
            trace_id=trace_id,
            caller_role=caller_role,
            caller_id=caller_id,
        )
        outputs[self.safety_agent.name] = s_out

        approval_id_str = s_out.data.get("approval_id")
        approval_uuid = UUID(approval_id_str) if approval_id_str else None
        policy_decision = s_out.data.get("policy", {}).get("decision")
        safety_status = (
            TraceStatus.PENDING_APPROVAL
            if s_out.status == "PENDING_APPROVAL"
            else (TraceStatus.REJECTED if s_out.status == "REJECTED" else TraceStatus.RECORDED)
        )
        self._record_trace(
            trace_id=trace_id,
            request_id=request_id,
            agent_name=TraceActor.SAFETY,
            input_summary=proposal.action_type if proposal else "Safety validation",
            output=s_out,
            policy_result=policy_decision,
            approval_id=approval_uuid,
            exec_status=safety_status,
        )
        self.db.commit()

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        summary = " | ".join(outputs[name].summary for name in routed if name in outputs)
        return OrchestratorResult(
            trace_id=trace_id,
            request_id=request_id,
            intent=intent,
            routed_agents=routed,
            handoffs=handoffs,
            final_status=s_out.status,
            summary=summary,
            agent_outputs=outputs,
            approval_id=approval_uuid,
            policy_result=policy_decision,
            emergency_guidance=emergency_guidance,
            latency_ms=latency_ms,
        )
