import { Card } from "../components/Card";

const points = [
  {
    title: "Project vision",
    body: "MediFlow is a hospital operations platform that keeps patient access, clinical coordination, and resource control in one auditable system.",
  },
  {
    title: "The operational problem",
    body: "Registration, appointments, beds, oxygen, ventilators, and alerts are often split across tools. That split delays action and hides conflicts.",
  },
  {
    title: "Event-driven architecture",
    body: "Services publish versioned events for bookings, triage, slots, inventory, alerts, traces, approvals, and notifications. The database remains authoritative.",
  },
  {
    title: "Three-agent network",
    body: "Clinical, Resource, and Safety are the only AI agents. A normal Python orchestrator chooses the specialist and passes a validated handoff.",
  },
  {
    title: "Human in the loop",
    body: "Policy is deterministic. A person with the right role approves sensitive changes. The model that wrote a proposal cannot approve it.",
  },
  {
    title: "Technology stack",
    body: "React, FastAPI, PostgreSQL, Redis, Kafka, TimescaleDB, MinIO, Prometheus, and Grafana. Language models explain; they do not score acuity or approve actions.",
  },
];

export function AboutPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-12">
      <p className="text-sm font-semibold uppercase tracking-wide text-teal">About MediFlow</p>
      <h1 className="mt-2 max-w-3xl font-serif text-4xl text-navy">
        Event-driven hospital operations with human-controlled decisions.
      </h1>
      <p className="mt-4 max-w-3xl text-slate-600">
        MediFlow is an academic engineering platform. It is not a licensed clinical device and it does not provide a
        diagnosis.
      </p>
      <div className="mt-8 grid gap-4 md:grid-cols-2">
        {points.map((point) => (
          <Card key={point.title}>
            <h2 className="text-lg font-semibold text-navy">{point.title}</h2>
            <p className="mt-2 text-sm text-slate-600">{point.body}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
