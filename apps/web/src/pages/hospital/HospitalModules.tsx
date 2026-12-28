import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Bot, CheckCircle2, Download, ShieldCheck, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { api, extractErrorMessage } from "../../lib/api";
import { useAuth } from "../../lib/auth";

export function HospitalModules() {
  const { module } = useParams();
  const { user } = useAuth();

  if (!user || user.account_type !== "STAFF") {
    return (
      <Card>
        <h1 className="font-serif text-2xl text-navy">Hospital Staff Sign-In Required</h1>
        <p className="mt-2 text-sm text-slate-600">
          Please sign in with an authorized hospital staff account to access the ERP modules.
        </p>
        <Link to="/login#staff" className="mt-4 inline-flex font-semibold text-blue">
          Go to Hospital Staff Login
        </Link>
      </Card>
    );
  }

  switch (module) {
    case "overview":
      return <OverviewModule />;
    case "patients":
      return <PatientsModule />;
    case "appointments":
      return <AppointmentsModule />;
    case "doctors":
      return <DoctorsManageModule />;
    case "beds":
      return <BedsModule wardFilter="" title="Bed Management" />;
    case "icu":
      return <BedsModule wardFilter="ICU" title="ICU Management" />;
    case "oxygen":
      return <OxygenModule />;
    case "ventilators":
      return <VentilatorsModule />;
    case "agents":
      return <AgentOperationsModule />;
    case "approvals":
      return <ApprovalCenterModule />;
    case "notifications":
      return <StaffNotificationsModule />;
    case "analytics":
      return <AnalyticsModule />;
    case "audit":
      return <AuditLogsModule />;
    case "staff":
      return <StaffManagementModule />;
    case "settings":
      return <SettingsModule />;
    default:
      return (
        <Card>
          <h1 className="font-serif text-2xl text-navy">Module not found</h1>
        </Card>
      );
  }
}

function OverviewModule() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["erp-overview"],
    queryFn: async () => (await api.get("/analytics/overview")).data,
  });

  if (isLoading) return <p className="text-sm text-slate-500">Loading operational overview...</p>;
  if (error) return <p className="text-sm text-danger">{extractErrorMessage(error)}</p>;

  const k = data.kpis;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="font-serif text-3xl text-navy">Hospital Overview</h1>
          <p className="text-sm text-slate-600">Live operational metrics from PostgreSQL.</p>
        </div>
        <Badge tone="teal">PostgreSQL Authoritative</Badge>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card><p className="text-xs text-slate-500">Registered Patients</p><p className="mt-1 text-2xl font-bold text-navy">{k.total_patients}</p></Card>
        <Card><p className="text-xs text-slate-500">Appointments</p><p className="mt-1 text-2xl font-bold text-navy">{k.total_appointments}</p></Card>
        <Card><p className="text-xs text-slate-500">Available / Total Beds</p><p className="mt-1 text-2xl font-bold text-navy">{k.available_beds} / {k.total_beds}</p></Card>
        <Card><p className="text-xs text-slate-500">ICU Occupancy</p><p className="mt-1 text-2xl font-bold text-navy">{k.icu_occupied} / {k.icu_total}</p></Card>
        <Card><p className="text-xs text-slate-500">Oxygen Low Alerts</p><p className="mt-1 text-2xl font-bold text-danger">{k.oxygen_low_alerts}</p></Card>
        <Card><p className="text-xs text-slate-500">Available Ventilators</p><p className="mt-1 text-2xl font-bold text-navy">{k.available_ventilators} / {k.total_ventilators}</p></Card>
        <Card><p className="text-xs text-slate-500">Pending Approvals</p><p className="mt-1 text-2xl font-bold text-amber-600">{k.pending_approvals}</p></Card>
      </div>

      <Card>
        <h2 className="mb-4 text-lg font-semibold text-navy">Ward Occupancy</h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.ward_occupancy}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="ward" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="occupied" fill="#102A43" name="Occupied" />
              <Bar dataKey="available" fill="#0D9488" name="Available" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}

function PatientsModule() {
  const [search, setSearch] = useState("");
  const { data: rows = [], isLoading, error } = useQuery({
    queryKey: ["erp-patients", search],
    queryFn: async () => (await api.get("/patients", { params: { search: search || undefined } })).data,
  });

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Patient Management</h1>
      <input
        type="text"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search by name, email, or MRN..."
        className="w-full max-w-md rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
      />
      {isLoading && <p className="text-sm text-slate-500">Loading patients...</p>}
      {error && <p className="text-sm text-danger">{extractErrorMessage(error)}</p>}
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">MRN</th>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Email</th>
                <th className="py-2 pr-4">Origin</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((p: { id: string; mrn: string; full_name: string; email: string; origin: string }) => (
                <tr key={p.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4 font-mono text-xs">{p.mrn || "—"}</td>
                  <td className="py-2 pr-4 font-medium text-navy">{p.full_name}</td>
                  <td className="py-2 pr-4 text-slate-600">{p.email}</td>
                  <td className="py-2 pr-4"><Badge>{p.origin}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function AppointmentsModule() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const { data: rows = [], isLoading, error } = useQuery({
    queryKey: ["erp-appointments", statusFilter],
    queryFn: async () => (await api.get("/appointments", { params: { status_filter: statusFilter || undefined } })).data,
  });

  async function cancel(id: string) {
    await api.put(`/appointments/${id}/cancel`);
    queryClient.invalidateQueries({ queryKey: ["erp-appointments"] });
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-serif text-3xl text-navy">Appointments</h1>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="CONFIRMED">CONFIRMED</option>
          <option value="REQUESTED">REQUESTED</option>
          <option value="CANCELLED">CANCELLED</option>
          <option value="RESCHEDULED">RESCHEDULED</option>
        </select>
      </div>
      {isLoading && <p className="text-sm text-slate-500">Loading...</p>}
      {error && <p className="text-sm text-danger">{extractErrorMessage(error)}</p>}
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">Code</th>
                <th className="py-2 pr-4">Patient</th>
                <th className="py-2 pr-4">Doctor</th>
                <th className="py-2 pr-4">Start</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a: { id: string; booking_code: string; patient_name: string; doctor_name: string; starts_at: string; status: string }) => (
                <tr key={a.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4 font-mono text-xs">{a.booking_code}</td>
                  <td className="py-2 pr-4">{a.patient_name}</td>
                  <td className="py-2 pr-4">{a.doctor_name}</td>
                  <td className="py-2 pr-4 text-xs">{new Date(a.starts_at).toLocaleString()}</td>
                  <td className="py-2 pr-4"><Badge tone={a.status === "CANCELLED" ? "danger" : "teal"}>{a.status}</Badge></td>
                  <td className="py-2">
                    {a.status !== "CANCELLED" && (
                      <button type="button" onClick={() => cancel(a.id)} className="text-xs font-semibold text-danger">
                        Cancel
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function DoctorsManageModule() {
  const queryClient = useQueryClient();
  const { data: doctors = [], isLoading } = useQuery({
    queryKey: ["erp-doctors"],
    queryFn: async () => (await api.get("/doctors", { params: { include_inactive: true } })).data,
  });
  const { data: depts = [] } = useQuery({
    queryKey: ["departments"],
    queryFn: async () => (await api.get("/departments")).data,
  });
  const [name, setName] = useState("");
  const [spec, setSpec] = useState("");
  const [deptId, setDeptId] = useState("");
  const [err, setErr] = useState<string | null>(null);

  async function addDoctor(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      await api.post("/doctors", { full_name: name, specialization: spec, department_id: deptId });
      setName("");
      setSpec("");
      queryClient.invalidateQueries({ queryKey: ["erp-doctors"] });
    } catch (e2) {
      setErr(extractErrorMessage(e2));
    }
  }

  async function deactivate(id: string) {
    await api.delete(`/doctors/${id}`);
    queryClient.invalidateQueries({ queryKey: ["erp-doctors"] });
  }

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Doctor Management</h1>
      <Card>
        <form onSubmit={addDoctor} className="grid gap-3 md:grid-cols-4">
          <input required placeholder="Full name" value={name} onChange={(e) => setName(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input required placeholder="Specialization" value={spec} onChange={(e) => setSpec(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <select required value={deptId} onChange={(e) => setDeptId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option value="">Department...</option>
            {depts.map((d: { id: string; name: string }) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
          <Button type="submit">Add Doctor</Button>
        </form>
        {err && <p className="mt-2 text-xs text-danger">{err}</p>}
      </Card>
      {isLoading && <p className="text-sm text-slate-500">Loading doctors...</p>}
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Specialization</th>
                <th className="py-2 pr-4">Department</th>
                <th className="py-2 pr-4">Appointments</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {doctors.map((d: { id: string; full_name: string; specialization: string; department_name: string; appointment_count: number; is_active: boolean }) => (
                <tr key={d.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4 font-medium text-navy">{d.full_name}</td>
                  <td className="py-2 pr-4">{d.specialization}</td>
                  <td className="py-2 pr-4">{d.department_name}</td>
                  <td className="py-2 pr-4">{d.appointment_count}</td>
                  <td className="py-2 flex items-center gap-2">
                    <Badge tone={d.is_active ? "teal" : "danger"}>{d.is_active ? "ACTIVE" : "INACTIVE"}</Badge>
                    {d.is_active && (
                      <button type="button" onClick={() => deactivate(d.id)} className="text-xs text-danger">Deactivate</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function BedsModule({ wardFilter, title }: { wardFilter: string; title: string }) {
  const queryClient = useQueryClient();
  const { data: beds = [], isLoading, error } = useQuery({
    queryKey: ["erp-beds", wardFilter],
    queryFn: async () => (await api.get("/resources/beds", { params: { ward_type: wardFilter || undefined } })).data,
  });
  const [err, setErr] = useState<string | null>(null);
  const [dischargeNotes, setDischargeNotes] = useState("Patient treated, stabilized, and cleared for discharge.");
  const [dischargeResult, setDischargeResult] = useState<{
    bed_code: string;
    patient_name: string;
    discharge_notes: string;
    suggestions: string[];
  } | null>(null);

  async function setStatus(bedId: string, status: string) {
    setErr(null);
    try {
      await api.post(`/resources/beds/${bedId}/status`, { status });
      queryClient.invalidateQueries({ queryKey: ["erp-beds"] });
    } catch (e) {
      setErr(extractErrorMessage(e));
    }
  }

  async function dischargePatient(bedId: string) {
    setErr(null);
    try {
      const { data } = await api.post(`/resources/beds/${bedId}/discharge`, {
        discharge_notes: dischargeNotes,
        next_bed_status: "CLEANING",
      });
      setDischargeResult(data);
      queryClient.invalidateQueries({ queryKey: ["erp-beds"] });
      queryClient.invalidateQueries({ queryKey: ["erp-overview"] });
    } catch (e) {
      setErr(extractErrorMessage(e));
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-serif text-3xl text-navy">{title}</h1>
        <input
          type="text"
          value={dischargeNotes}
          onChange={(e) => setDischargeNotes(e.target.value)}
          placeholder="Discharge note for treated patients..."
          className="w-full max-w-sm rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
        />
      </div>
      {dischargeResult && (
        <Card>
          <div className="flex items-start justify-between gap-2">
            <div>
              <Badge tone="teal">Discharged — {dischargeResult.bed_code}</Badge>
              <h2 className="mt-2 text-lg font-semibold text-navy">
                {dischargeResult.patient_name || "Patient"} Discharged with Post-Treatment Suggestions
              </h2>
              <p className="mt-1 text-xs text-slate-600">{dischargeResult.discharge_notes}</p>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-ink">
                {dischargeResult.suggestions.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
            </div>
            <button type="button" onClick={() => setDischargeResult(null)} className="text-xs font-semibold text-slate-500">
              Dismiss
            </button>
          </div>
        </Card>
      )}
      {err && <p className="text-sm text-danger">{err}</p>}
      {isLoading && <p className="text-sm text-slate-500">Loading beds...</p>}
      {error && <p className="text-sm text-danger">{extractErrorMessage(error)}</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {beds.map((b: { id: string; bed_code: string; ward_name: string; ward_type: string; status: string; patient_name: string | null }) => (
          <Card key={b.id}>
            <div className="flex items-center justify-between">
              <p className="font-semibold text-navy">{b.bed_code}</p>
              <Badge tone={b.status === "AVAILABLE" ? "teal" : b.status === "OCCUPIED" ? "danger" : "amber"}>
                {b.status}
              </Badge>
            </div>
            <p className="mt-1 text-xs text-slate-600">{b.ward_name} ({b.ward_type})</p>
            {b.patient_name && <p className="mt-2 text-xs font-medium text-ink">Patient: {b.patient_name}</p>}
            {b.status === "OCCUPIED" && b.patient_name && (
              <button
                type="button"
                onClick={() => dischargePatient(b.id)}
                className="mt-3 w-full rounded-lg bg-teal px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal/90"
              >
                Discharge & Suggest Care
              </button>
            )}
            <div className="mt-3 flex flex-wrap gap-2">
              {(["AVAILABLE", "CLEANING", "MAINTENANCE"] as const).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setStatus(b.id, s)}
                  className="rounded border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                >
                  {s}
                </button>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function OxygenModule() {
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["erp-oxygen"],
    queryFn: async () => (await api.get("/resources/oxygen")).data,
  });
  const [delta, setDelta] = useState("10");
  const [reason, setReason] = useState("Scheduled refill");

  async function refill(id: string) {
    await api.post(`/resources/oxygen/${id}/transaction`, { quantity_delta: Number(delta), reason });
    queryClient.invalidateQueries({ queryKey: ["erp-oxygen"] });
  }

  async function autoRestockAll() {
    await api.post("/resources/oxygen/auto-restock");
    queryClient.invalidateQueries({ queryKey: ["erp-oxygen"] });
  }

  if (isLoading) return <p className="text-sm text-slate-500">Loading oxygen inventory...</p>;
  if (error) return <p className="text-sm text-danger">{extractErrorMessage(error)}</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-serif text-3xl text-navy">Oxygen Management</h1>
        <Button onClick={autoRestockAll}>Auto-Restock Low Oxygen</Button>
      </div>
      <div className="flex flex-wrap gap-3">
        <input type="number" value={delta} onChange={(e) => setDelta(e.target.value)} className="w-28 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" />
        <input type="text" value={reason} onChange={(e) => setReason(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" placeholder="Transaction reason" />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {data.items.map((o: { id: string; name: string; item_type: string; available: number; capacity: number; unit: string; status: string; location: string }) => (
          <Card key={o.id}>
            <div className="flex items-center justify-between">
              <p className="font-semibold text-navy">{o.name}</p>
              <Badge tone={o.status === "LOW" || o.status === "EMPTY" ? "danger" : "teal"}>{o.status}</Badge>
            </div>
            <p className="mt-1 text-xs text-slate-500">{o.item_type} • {o.location}</p>
            <p className="mt-3 text-lg font-bold text-navy">{o.available} / {o.capacity} {o.unit}</p>
            <button type="button" onClick={() => refill(o.id)} className="mt-3 rounded-lg bg-navy px-3 py-1.5 text-xs font-semibold text-white">
              Apply Transaction ({delta})
            </button>
          </Card>
        ))}
      </div>
    </div>
  );
}

function VentilatorsModule() {
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["erp-ventilators"],
    queryFn: async () => (await api.get("/resources/ventilators")).data,
  });

  async function setStatus(id: string, status: string) {
    await api.post(`/resources/ventilators/${id}/status`, { status });
    queryClient.invalidateQueries({ queryKey: ["erp-ventilators"] });
  }

  if (isLoading) return <p className="text-sm text-slate-500">Loading ventilators...</p>;
  if (error) return <p className="text-sm text-danger">{extractErrorMessage(error)}</p>;

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Ventilator Management</h1>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data.items.map((v: { id: string; asset_tag: string; model: string; status: string; location: string }) => (
          <Card key={v.id}>
            <div className="flex items-center justify-between">
              <p className="font-semibold text-navy">{v.asset_tag}</p>
              <Badge tone={v.status === "AVAILABLE" ? "teal" : v.status === "IN_USE" ? "amber" : "danger"}>{v.status}</Badge>
            </div>
            <p className="mt-1 text-xs text-slate-600">{v.model} • {v.location}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {(["AVAILABLE", "IN_USE", "MAINTENANCE"] as const).map((s) => (
                <button key={s} type="button" onClick={() => setStatus(v.id, s)} className="rounded border border-slate-200 px-2 py-1 text-[11px] font-semibold">
                  {s}
                </button>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function AgentOperationsModule() {
  const queryClient = useQueryClient();
  const [prompt, setPrompt] = useState("Check ICU bed availability and oxygen status, propose oxygen refill if low.");
  const [proposedAction, setProposedAction] = useState("");
  const [runResult, setRunResult] = useState<Record<string, unknown> | null>(null);
  const [running, setRunning] = useState(false);

  const { data: health } = useQuery({
    queryKey: ["agents-health"],
    queryFn: async () => (await api.get("/agents/health")).data,
  });
  const { data: traces = [] } = useQuery({
    queryKey: ["agents-traces"],
    queryFn: async () => (await api.get("/agents/traces")).data,
  });

  async function runOrchestrator(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    try {
      const { data } = await api.post("/agents/run", {
        prompt,
        context: proposedAction ? { proposed_action_type: proposedAction, reference: "operator-console" } : { auto_propose_refill: true },
      });
      setRunResult(data);
      queryClient.invalidateQueries({ queryKey: ["agents-health"] });
      queryClient.invalidateQueries({ queryKey: ["agents-traces"] });
      queryClient.invalidateQueries({ queryKey: ["erp-approvals"] });
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-serif text-3xl text-navy">AI Agent Operations</h1>
        <div className="flex items-center gap-2">
          <Badge tone="teal">6 Specialist Agents + Deterministic Orchestrator</Badge>
          <Link to="/command-centre" className="rounded-lg bg-navy px-3 py-1.5 text-xs font-semibold text-white">
            Open Dark-Mode Command Centre
          </Link>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {health?.agents.map((a: { name: string; responsibilities: string; status: string; task_count: number; successful_count: number; failed_count: number }) => (
          <Card key={a.name}>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Bot size={18} className="text-navy" />
                <h2 className="font-semibold text-navy">{a.name}</h2>
              </div>
              <Badge tone="teal">{a.status}</Badge>
            </div>
            <p className="mt-2 text-xs text-slate-600">{a.responsibilities}</p>
            <p className="mt-3 text-xs font-semibold text-ink">
              Tasks: {a.task_count} • Success: {a.successful_count} • Failed: {a.failed_count}
            </p>
          </Card>
        ))}
      </div>

      <Card>
        <h2 className="text-lg font-semibold text-navy">Run Deterministic Orchestrator</h2>
        <p className="text-xs text-slate-500">Flow: Request → Orchestrator → ClinicalAgent / ResourceAgent → SafetyAgent → Approval Center</p>
        <form onSubmit={runOrchestrator} className="mt-3 space-y-3">
          <textarea rows={2} value={prompt} onChange={(e) => setPrompt(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <div className="flex flex-wrap items-center gap-3">
            <select value={proposedAction} onChange={(e) => setProposedAction(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">
              <option value="">Auto-detect proposal</option>
              <option value="oxygen.refill">Propose oxygen.refill</option>
              <option value="bed.assign">Propose bed.assign</option>
              <option value="ventilator.assign">Propose ventilator.assign</option>
            </select>
            <Button type="submit" disabled={running}>{running ? "Running..." : "Execute Orchestrator"}</Button>
          </div>
        </form>
        {runResult && (
          <div className="mt-4 rounded-xl bg-slate-50 p-3 text-xs">
            <p className="font-semibold text-navy">Trace {String(runResult.trace_id)} • Intent: {String(runResult.intent)} • Status: {String(runResult.final_status)}</p>
            <p className="mt-1 text-slate-700">{String(runResult.summary)}</p>
          </div>
        )}
      </Card>

      <Card>
        <h2 className="mb-3 text-lg font-semibold text-navy">Structured Agent Traces</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 uppercase text-slate-500">
                <th className="py-2 pr-3">Trace ID</th>
                <th className="py-2 pr-3">Agent</th>
                <th className="py-2 pr-3">Input Summary</th>
                <th className="py-2 pr-3">Policy</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {traces.map((t: { id: string; trace_id: string; agent_name: string; input_summary: string; policy_result: string | null; execution_status: string }) => (
                <tr key={t.id} className="border-b border-slate-100">
                  <td className="py-2 pr-3 font-mono">{t.trace_id}</td>
                  <td className="py-2 pr-3 font-semibold text-navy">{t.agent_name}</td>
                  <td className="py-2 pr-3 max-w-xs truncate">{t.input_summary}</td>
                  <td className="py-2 pr-3">{t.policy_result || "—"}</td>
                  <td className="py-2"><Badge>{t.execution_status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function ApprovalCenterModule() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const { data: approvals = [], isLoading } = useQuery({
    queryKey: ["erp-approvals", statusFilter],
    queryFn: async () => (await api.get("/agents/approvals", { params: { status_filter: statusFilter || undefined } })).data,
  });

  async function approve(id: string) {
    setErr(null);
    try {
      await api.post(`/agents/approvals/${id}/approve`);
      queryClient.invalidateQueries({ queryKey: ["erp-approvals"] });
    } catch (e) {
      setErr(extractErrorMessage(e));
    }
  }

  async function confirmReject(e: React.FormEvent) {
    e.preventDefault();
    if (!rejectId) return;
    setErr(null);
    try {
      await api.post(`/agents/approvals/${rejectId}/reject`, { reason: rejectReason });
      setRejectId(null);
      setRejectReason("");
      queryClient.invalidateQueries({ queryKey: ["erp-approvals"] });
    } catch (e2) {
      setErr(extractErrorMessage(e2));
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="text-navy" />
          <h1 className="font-serif text-3xl text-navy">Human Approval Center</h1>
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">All States</option>
          <option value="PENDING">PENDING</option>
          <option value="EXECUTED">EXECUTED</option>
          <option value="REJECTED">REJECTED</option>
          <option value="EXPIRED">EXPIRED</option>
        </select>
      </div>

      {err && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{err}</p>}
      {isLoading && <p className="text-sm text-slate-500">Loading approvals...</p>}

      {rejectId && (
        <Card>
          <form onSubmit={confirmReject} className="space-y-3">
            <p className="font-semibold text-navy">Provide Rejection Reason (Required)</p>
            <input required minLength={3} value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Reason for rejecting this proposal..." />
            <div className="flex gap-2">
              <Button type="submit">Confirm Reject</Button>
              <button type="button" onClick={() => setRejectId(null)} className="text-sm text-slate-600">Cancel</button>
            </div>
          </form>
        </Card>
      )}

      <div className="space-y-3">
        {approvals.map((a: { id: string; action_type: string; requesting_agent: string; reference: string; reason: string; risk_category: string; status: string; requested_at: string; rejection_reason: string | null }) => (
          <Card key={a.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-navy">{a.action_type}</span>
                  <Badge tone={a.risk_category === "CRITICAL" || a.risk_category === "HIGH" ? "danger" : "amber"}>{a.risk_category}</Badge>
                  <Badge tone={a.status === "EXECUTED" ? "teal" : a.status === "REJECTED" ? "danger" : "navy"}>{a.status}</Badge>
                </div>
                <p className="mt-1 text-sm text-slate-700">{a.reason}</p>
                <p className="mt-1 text-xs text-slate-500">Agent: {a.requesting_agent} • Ref: {a.reference} • {new Date(a.requested_at).toLocaleString()}</p>
                {a.rejection_reason && <p className="mt-1 text-xs text-danger">Rejected: {a.rejection_reason}</p>}
              </div>
              {a.status === "PENDING" && (
                <div className="flex gap-2">
                  <button type="button" onClick={() => approve(a.id)} className="inline-flex items-center gap-1 rounded-lg bg-success px-3 py-1.5 text-xs font-semibold text-white">
                    <CheckCircle2 size={14} /> Approve
                  </button>
                  <button type="button" onClick={() => setRejectId(a.id)} className="inline-flex items-center gap-1 rounded-lg bg-danger px-3 py-1.5 text-xs font-semibold text-white">
                    <XCircle size={14} /> Reject
                  </button>
                </div>
              )}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function StaffNotificationsModule() {
  const [wsConnected, setWsConnected] = useState(false);
  const { data: rows = [] } = useQuery({
    queryKey: ["erp-notifications"],
    queryFn: async () => (await api.get("/notifications")).data,
  });

  useEffect(() => {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/live`);
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    return () => ws.close();
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="font-serif text-3xl text-navy">Notifications</h1>
        <Badge tone={wsConnected ? "teal" : "amber"}>{wsConnected ? "WebSocket Live" : "Polling Mode"}</Badge>
      </div>
      {rows.map((n: { id: string; title: string; body: string; category: string }) => (
        <Card key={n.id}>
          <div className="flex items-center justify-between">
            <p className="font-semibold text-navy">{n.title}</p>
            <Badge>{n.category}</Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600">{n.body}</p>
        </Card>
      ))}
    </div>
  );
}

function AnalyticsModule() {
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["erp-analytics"],
    queryFn: async () => (await api.get("/analytics/summary")).data,
  });
  const { data: intel } = useQuery({
    queryKey: ["erp-intelligence"],
    queryFn: async () => (await api.get("/analytics/intelligence")).data,
  });
  const { data: reports = [] } = useQuery({
    queryKey: ["erp-daily-reports"],
    queryFn: async () => (await api.get("/analytics/daily-reports")).data,
  });

  async function generateDailyReport() {
    await api.post("/analytics/daily-report");
    queryClient.invalidateQueries({ queryKey: ["erp-daily-reports"] });
  }

  async function downloadCsv() {
    const res = await api.get("/analytics/export.csv", { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = "mediflow-analytics.csv";
    a.click();
  }

  if (isLoading) return <p className="text-sm text-slate-500">Loading analytics...</p>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-serif text-3xl text-navy">Operational Analytics & Intelligence</h1>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={generateDailyReport}>Generate Daily Report</Button>
          <Button onClick={downloadCsv}><Download size={14} className="mr-1 inline" /> Export CSV</Button>
        </div>
      </div>
      {intel && (
        <div className="grid gap-4 sm:grid-cols-3">
          <Card>
            <p className="text-xs text-slate-500">Predictive Bed Occupancy (24h)</p>
            <p className="mt-1 text-2xl font-bold text-navy">
              {intel.predictive_bed_occupancy.current_pct}% → {intel.predictive_bed_occupancy.projected_24h_pct}%
            </p>
          </Card>
          <Card>
            <p className="text-xs text-slate-500">Appointment Cancellation Rate</p>
            <p className="mt-1 text-2xl font-bold text-navy">{intel.cancellation_analytics.cancellation_rate_pct}%</p>
          </Card>
          <Card>
            <p className="text-xs text-slate-500">Ventilator Maintenance Reminders</p>
            <p className="mt-1 text-2xl font-bold text-navy">{intel.ventilator_maintenance_reminders.in_maintenance_count} in maintenance</p>
          </Card>
        </div>
      )}
      {reports.length > 0 && (
        <Card>
          <h2 className="mb-2 font-semibold text-navy">Daily Hospital Intelligence Reports</h2>
          <div className="space-y-2 text-xs">
            {reports.slice(0, 3).map((r: { id: string; report_date: string; summary: string }) => (
              <div key={r.id} className="rounded-lg border border-slate-200 p-2">
                <span className="font-semibold text-navy">{r.report_date}: </span>
                <span className="text-slate-700">{r.summary}</span>
              </div>
            ))}
          </div>
        </Card>
      )}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <h2 className="mb-3 font-semibold text-navy">Doctor Utilization</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.doctor_utilization}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="doctor" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="appointments" fill="#2563EB" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <h2 className="mb-3 font-semibold text-navy">Approval Statistics</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.approval_statistics}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="status" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="count" fill="#0D9488" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}

function AuditLogsModule() {
  const { data: logs = [], isLoading, error } = useQuery({
    queryKey: ["erp-audit"],
    queryFn: async () => (await api.get("/audit-logs")).data,
  });
  if (isLoading) return <p className="text-sm text-slate-500">Loading audit logs...</p>;
  if (error) return <p className="text-sm text-danger">{extractErrorMessage(error)}</p>;

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Append-Only Audit Logs</h1>
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 uppercase text-slate-500">
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Entity</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l: { id: string; created_at: string; actor_type: string; action: string; entity_type: string }) => (
                <tr key={l.id} className="border-b border-slate-100">
                  <td className="py-2 pr-3">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="py-2 pr-3">{l.actor_type}</td>
                  <td className="py-2 pr-3 font-semibold text-navy">{l.action}</td>
                  <td className="py-2 pr-3">{l.entity_type}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function StaffManagementModule() {
  const { data: staff = [], isLoading, error } = useQuery({
    queryKey: ["erp-staff"],
    queryFn: async () => (await api.get("/staff")).data,
  });
  if (isLoading) return <p className="text-sm text-slate-500">Loading staff...</p>;
  if (error) return <p className="text-sm text-danger">{extractErrorMessage(error)}</p>;

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Staff Management</h1>
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Email</th>
                <th className="py-2 pr-4">Role</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {staff.map((s: { id: string; full_name: string; email: string; role: string; is_active: boolean }) => (
                <tr key={s.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4 font-medium text-navy">{s.full_name}</td>
                  <td className="py-2 pr-4">{s.email}</td>
                  <td className="py-2 pr-4"><Badge>{s.role}</Badge></td>
                  <td className="py-2"><Badge tone={s.is_active ? "teal" : "danger"}>{s.is_active ? "ACTIVE" : "INACTIVE"}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function SettingsModule() {
  const { data: cap } = useQuery({
    queryKey: ["api-cap"],
    queryFn: async () => (await api.get("/api/v1")).data,
  });
  return (
    <Card>
      <div className="flex items-center gap-2">
        <Activity className="text-navy" />
        <h1 className="font-serif text-2xl text-navy">System Settings & Capabilities</h1>
      </div>
      <pre className="mt-4 overflow-x-auto rounded-lg bg-slate-50 p-4 text-xs text-ink">
        {JSON.stringify(cap, null, 2)}
      </pre>
    </Card>
  );
}
