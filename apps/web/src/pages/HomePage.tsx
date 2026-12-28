import { Activity, ShieldCheck, Waypoints } from "lucide-react";
import { demoStats, serviceCatalog } from "../content/site";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { DemoStat } from "../components/DemoStat";

const agents = [
  {
    name: "Clinical Agent",
    body: "Explains symptom-assessment results, finds doctors, and prepares booking proposals. It never calculates the acuity score.",
  },
  {
    name: "Resource Agent",
    body: "Reads beds, oxygen, and ventilators, then proposes allocations. It cannot assign those resources itself.",
  },
  {
    name: "Safety Agent",
    body: "Checks policy and permissions, opens approval requests, and blocks execution until an authorized person decides.",
  },
];

export function HomePage() {
  return (
    <div>
      <section className="bg-navy text-white">
        <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
          <p className="text-sm font-semibold uppercase tracking-wide text-teal">Hospital operations platform</p>
          <h1 className="mt-4 max-w-3xl font-serif text-4xl leading-tight md:text-6xl">
            Smarter Hospital Operations. Safer Healthcare Coordination.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-slate-200">
            Connecting patients, clinical teams and hospital resources through intelligent, event-driven technology.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Button to="/login">Get Started</Button>
            <Button to="/login#patient" variant="ghost">
              Patient Login
            </Button>
            <Button to="/services" variant="ghost">
              Explore Hospital Services
            </Button>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-12" aria-labelledby="snapshot-title">
        <div className="mb-6 max-w-2xl">
          <h2 id="snapshot-title" className="font-serif text-3xl text-navy">
            Sample operational snapshot
          </h2>
          <p className="mt-2 text-slate-600">
            These figures are illustrative. They are not live hospital data and they are not read from the database.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {demoStats.map((stat) => (
            <DemoStat key={stat.label} label={stat.label} value={stat.value} detail={stat.detail} suffix={"suffix" in stat ? stat.suffix : ""} />
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-12">
        <h2 className="font-serif text-3xl text-navy">Hospital services</h2>
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {serviceCatalog.slice(0, 4).map((service) => (
            <Card key={service.title}>
              <h3 className="text-lg font-semibold text-navy">{service.title}</h3>
              <p className="mt-2 text-sm text-slate-600">{service.body}</p>
            </Card>
          ))}
        </div>
        <div className="mt-6">
          <Button to="/services" variant="secondary">
            View all services
          </Button>
        </div>
      </section>

      <section className="bg-white py-12">
        <div className="mx-auto max-w-6xl px-4">
          <div className="flex items-start gap-3">
            <Waypoints className="mt-1 text-teal" aria-hidden="true" />
            <div>
              <h2 className="font-serif text-3xl text-navy">Three-agent architecture</h2>
              <p className="mt-2 max-w-3xl text-slate-600">
                This is the design, not a live agent console. A deterministic orchestrator routes each request. There is
                no fourth agent.
              </p>
            </div>
          </div>
          <ol className="mt-6 grid gap-4 md:grid-cols-3">
            {agents.map((agent, index) => (
              <li key={agent.name}>
                <Card>
                  <p className="text-xs font-semibold uppercase tracking-wide text-teal">Agent {index + 1}</p>
                  <h3 className="mt-2 text-lg font-semibold text-navy">{agent.name}</h3>
                  <p className="mt-2 text-sm text-slate-600">{agent.body}</p>
                </Card>
              </li>
            ))}
          </ol>
          <p className="mt-4 text-sm text-slate-500">Request path: patient or staff → orchestrator → specialist agent → Safety Agent → human approval → backend execution.</p>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-4 py-12 md:grid-cols-2">
        <Card>
          <Activity className="text-blue" aria-hidden="true" />
          <h2 className="mt-3 font-serif text-2xl text-navy">Event-driven operations</h2>
          <p className="mt-2 text-sm text-slate-600">
            Bookings, triage, inventory, approvals, and notifications are planned as versioned events. PostgreSQL stays
            the source of truth for appointments and inventory.
          </p>
        </Card>
        <Card>
          <ShieldCheck className="text-teal" aria-hidden="true" />
          <h2 className="mt-3 font-serif text-2xl text-navy">Safety and human oversight</h2>
          <p className="mt-2 text-sm text-slate-600">
            Sensitive changes require an authorized person. Agents cannot approve their own proposals. Rejected actions
            do not execute, and an approved action executes once.
          </p>
        </Card>
      </section>
    </div>
  );
}
