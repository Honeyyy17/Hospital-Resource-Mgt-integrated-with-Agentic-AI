import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Calendar, Download, Search, Stethoscope } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { api, extractErrorMessage } from "../../lib/api";
import { useAuth } from "../../lib/auth";

type DoctorItem = {
  id: string;
  department_id: string;
  department_name: string;
  full_name: string;
  specialization: string;
  biography: string;
  consultation_minutes: number;
};

type AppointmentItem = {
  id: string;
  booking_code: string;
  doctor_name: string;
  department_name: string;
  starts_at: string;
  status: string;
  reason: string;
  risk_level?: number;
  risk_label?: string;
  assigned_bed?: { bed_code: string; ward_type: string; status: string } | null;
  agent_trace_id?: string | null;
};

type TriageResult = {
  acuity_score: number;
  risk_level: number;
  risk_label: string;
  level: string;
  label: string;
  indicators: { code: string; label: string; severity: string }[];
  emergency_guidance: boolean;
  guidance: string;
  recommended_department: string;
  explanation: string;
  disclaimer: string;
};

export function PatientModules() {
  const { module } = useParams();
  const { user } = useAuth();

  if (module === "assessment") return <SymptomAssessmentModule />;
  if (module === "doctors") return <FindDoctorsModule />;

  if (!user || user.account_type !== "PATIENT") {
    return (
      <Card>
        <h1 className="font-serif text-2xl text-navy">Patient Sign-In Required</h1>
        <p className="mt-2 text-sm text-slate-600">
          Please sign in with a patient account to access your dashboard, bookings, history, and profile.
        </p>
        <Link to="/login" className="mt-4 inline-flex font-semibold text-blue">
          Go to Patient Login
        </Link>
      </Card>
    );
  }

  switch (module) {
    case "dashboard":
      return <PatientDashboardModule />;
    case "book":
      return <BookAppointmentModule />;
    case "history":
      return <AppointmentHistoryModule />;
    case "profile":
      return <PatientProfileModule />;
    case "notifications":
      return <PatientNotificationsModule />;
    default:
      return (
        <Card>
          <h1 className="font-serif text-2xl text-navy">Module not found</h1>
        </Card>
      );
  }
}

function PatientDashboardModule() {
  const { user } = useAuth();
  const { data: appts = [], isLoading, error } = useQuery({
    queryKey: ["patient-appointments"],
    queryFn: async () => (await api.get<AppointmentItem[]>("/appointments")).data,
  });
  const { data: notifs = [] } = useQuery({
    queryKey: ["patient-notifications"],
    queryFn: async () => (await api.get<{ id: string; title: string; body: string; created_at: string }[]>("/notifications")).data,
  });

  const upcoming = appts.filter((a) => a.status === "CONFIRMED" || a.status === "REQUESTED");
  const past = appts.filter((a) => a.status !== "CONFIRMED" && a.status !== "REQUESTED");

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-teal">Patient Portal</p>
        <h1 className="mt-1 font-serif text-3xl text-navy">Welcome, {user?.full_name}</h1>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-sm text-slate-500">Upcoming Appointments</p>
          <p className="mt-1 text-3xl font-bold text-navy">{upcoming.length}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-500">Past / Cancelled</p>
          <p className="mt-1 text-3xl font-bold text-navy">{past.length}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-500">Notifications</p>
          <p className="mt-1 text-3xl font-bold text-navy">{notifs.length}</p>
        </Card>
      </div>

      <div className="flex flex-wrap gap-3">
        <Link to="/patient/book">
          <Button>Book Appointment</Button>
        </Link>
        <Link to="/patient/assessment">
          <Button variant="secondary">Run Symptom Assessment</Button>
        </Link>
      </div>

      <Card>
        <h2 className="text-lg font-semibold text-navy">Upcoming Appointments</h2>
        {isLoading && <p className="mt-3 text-sm text-slate-500">Loading appointments...</p>}
        {error && <p className="mt-3 text-sm text-danger">{extractErrorMessage(error)}</p>}
        {!isLoading && upcoming.length === 0 && (
          <p className="mt-3 text-sm text-slate-600">No upcoming appointments scheduled.</p>
        )}
        <div className="mt-3 space-y-2">
          {upcoming.map((a) => (
            <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
              <div>
                <p className="font-semibold text-navy">
                  {a.booking_code} — {a.doctor_name}
                </p>
                <p className="text-xs text-slate-600">
                  {a.department_name} • {new Date(a.starts_at).toLocaleString()}
                </p>
              </div>
              <Badge tone="teal">{a.status}</Badge>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

function FindDoctorsModule() {
  const [search, setSearch] = useState("");
  const [deptId, setDeptId] = useState("");

  const { data: departments = [] } = useQuery({
    queryKey: ["departments"],
    queryFn: async () => (await api.get<{ id: string; name: string }[]>("/departments")).data,
  });

  const { data: doctors = [], isLoading, error } = useQuery({
    queryKey: ["doctors", search, deptId],
    queryFn: async () =>
      (
        await api.get<DoctorItem[]>("/doctors", {
          params: {
            search: search || undefined,
            department_id: deptId || undefined,
          },
        })
      ).data,
  });

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Find Doctors</h1>
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by doctor name or specialization..."
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <select
          value={deptId}
          onChange={(e) => setDeptId(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
      </div>

      {isLoading && <p className="text-sm text-slate-500">Loading doctors...</p>}
      {error && <p className="text-sm text-danger">{extractErrorMessage(error)}</p>}
      {!isLoading && doctors.length === 0 && (
        <Card>
          <p className="text-sm text-slate-600">No active doctors match your filter.</p>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {doctors.map((doc) => (
          <Card key={doc.id}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="text-lg font-semibold text-navy">{doc.full_name}</h2>
                <p className="text-sm text-teal">{doc.specialization}</p>
                <p className="text-xs text-slate-500">{doc.department_name}</p>
              </div>
              <Stethoscope size={20} className="text-navy" />
            </div>
            <p className="mt-2 text-sm text-slate-600">{doc.biography || "Outpatient consultation specialist."}</p>
            <div className="mt-4 flex items-center justify-between">
              <span className="text-xs text-slate-500">{doc.consultation_minutes} min slot</span>
              <Link to={`/patient/book?doctor=${doc.id}`} className="text-sm font-semibold text-blue">
                Book Slot →
              </Link>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function BookAppointmentModule() {
  const queryClient = useQueryClient();
  const [doctorId, setDoctorId] = useState("");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [selectedSlot, setSelectedSlot] = useState("");
  const [reason, setReason] = useState("normal checking");
  const [riskPreview, setRiskPreview] = useState<TriageResult | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [booked, setBooked] = useState<AppointmentItem | null>(null);

  async function checkRisk(text: string) {
    if (text.trim().length < 2) return;
    try {
      const { data } = await api.post<TriageResult>("/triage/score", { symptoms: text });
      setRiskPreview(data);
    } catch {
      // ignore preview error
    }
  }

  const { data: doctors = [] } = useQuery({
    queryKey: ["doctors-all"],
    queryFn: async () => (await api.get<DoctorItem[]>("/doctors")).data,
  });

  const { data: slotsData, isFetching: loadingSlots } = useQuery({
    queryKey: ["doctor-slots", doctorId, date],
    enabled: Boolean(doctorId && date),
    queryFn: async () =>
      (await api.get<{ slots: { starts_at: string; ends_at: string; available: boolean }[] }>(`/appointments/doctors/${doctorId}/slots`, { params: { date } })).data,
  });

  async function confirmBooking() {
    if (!doctorId || !selectedSlot) return;
    setSubmitting(true);
    setError(null);
    try {
      const { data } = await api.post<AppointmentItem>("/appointments", {
        doctor_id: doctorId,
        starts_at: selectedSlot,
        reason,
        idempotency_key: `ui-${doctorId}-${selectedSlot}`,
      });
      setBooked(data);
      queryClient.invalidateQueries({ queryKey: ["patient-appointments"] });
      queryClient.invalidateQueries({ queryKey: ["doctor-slots", doctorId, date] });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Book Appointment</h1>

      {booked && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <Badge tone="teal">Confirmed</Badge>
              <h2 className="mt-2 text-xl font-semibold text-navy">Booking {booked.booking_code}</h2>
              <p className="text-sm text-slate-600">
                {booked.doctor_name} • {new Date(booked.starts_at).toLocaleString()}
              </p>
              {booked.risk_level && (
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                  <Badge tone={booked.risk_level >= 5 ? "danger" : booked.risk_level >= 3 ? "amber" : "teal"}>
                    Risk Level {booked.risk_level}/5 — {booked.risk_label}
                  </Badge>
                  {booked.assigned_bed && (
                    <Badge tone="navy">
                      Bed Assigned: {booked.assigned_bed.bed_code} ({booked.assigned_bed.ward_type} • {booked.assigned_bed.status})
                    </Badge>
                  )}
                </div>
              )}
            </div>
            <a
              href={`/appointments/${booked.id}/confirmation-pdf`}
              onClick={async (e) => {
                e.preventDefault();
                const res = await api.get(`/appointments/${booked.id}/confirmation-pdf`, { responseType: "blob" });
                const url = URL.createObjectURL(res.data);
                const a = document.createElement("a");
                a.href = url;
                a.download = `${booked.booking_code}.pdf`;
                a.click();
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-navy px-4 py-2 text-sm font-semibold text-white"
            >
              <Download size={16} /> Download PDF
            </a>
          </div>
        </Card>
      )}

      <Card>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-ink">Select Doctor</label>
            <select
              value={doctorId}
              onChange={(e) => {
                setDoctorId(e.target.value);
                setSelectedSlot("");
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Choose a doctor...</option>
              {doctors.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.full_name} ({d.specialization})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-ink">Date</label>
            <input
              type="date"
              value={date}
              onChange={(e) => {
                setDate(e.target.value);
                setSelectedSlot("");
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="mt-4">
          <label className="block text-sm font-medium text-ink">Reason / Symptoms (e.g. normal checking, fever, chest pain, accident)</label>
          <div className="mt-1 flex gap-2">
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              onBlur={() => checkRisk(reason)}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="button"
              onClick={() => checkRisk(reason)}
              className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs font-semibold text-navy hover:bg-slate-100"
            >
              Measure Risk (1–5)
            </button>
          </div>
          {riskPreview && (
            <div className={`mt-2 rounded-lg border p-3 text-xs ${riskPreview.risk_level >= 5 ? "border-red-300 bg-red-50 text-danger" : riskPreview.risk_level >= 3 ? "border-amber-300 bg-amber-50 text-amber-900" : "border-emerald-200 bg-emerald-50 text-emerald-900"}`}>
              <p className="font-bold">Risk Level {riskPreview.risk_level} / 5 ({riskPreview.risk_label}) — Score {riskPreview.acuity_score}/100</p>
              <p className="mt-0.5">{riskPreview.guidance}</p>
              {riskPreview.risk_level >= 3 && (
                <p className="mt-1 font-semibold">Agent will automatically coordinate {riskPreview.risk_level >= 4 ? "ICU" : "General Ward"} bed allocation on booking.</p>
              )}
            </div>
          )}
        </div>

        {doctorId && (
          <div className="mt-4">
            <p className="text-sm font-medium text-ink">Available Slots (UTC)</p>
            {loadingSlots && <p className="mt-2 text-xs text-slate-500">Checking slot locks...</p>}
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {slotsData?.slots.map((slot) => (
                <button
                  key={slot.starts_at}
                  type="button"
                  disabled={!slot.available}
                  onClick={() => setSelectedSlot(slot.starts_at)}
                  className={`rounded-lg border px-3 py-2 text-xs font-semibold ${
                    !slot.available
                      ? "cursor-not-allowed border-slate-200 bg-slate-100 text-slate-400 line-through"
                      : selectedSlot === slot.starts_at
                        ? "border-navy bg-navy text-white"
                        : "border-slate-300 bg-white text-ink hover:border-blue"
                  }`}
                >
                  <Calendar size={12} className="mr-1 inline" />
                  {new Date(slot.starts_at).toISOString().slice(11, 16)}
                </button>
              ))}
            </div>
          </div>
        )}

        {error && <p className="mt-3 text-sm text-danger">{error}</p>}

        <div className="mt-5">
          <Button onClick={confirmBooking} disabled={!doctorId || !selectedSlot || submitting}>
            {submitting ? "Booking..." : "Confirm Appointment"}
          </Button>
        </div>
      </Card>
    </div>
  );
}

function SymptomAssessmentModule() {
  const { user } = useAuth();
  const [symptoms, setSymptoms] = useState("");
  const [duration, setDuration] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TriageResult | null>(null);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.post<TriageResult>("/triage/score", {
        symptoms,
        duration,
        context,
        patient_id: user?.account_type === "PATIENT" ? user.id : undefined,
      });
      setResult(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Symptom Assessment</h1>
      <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
        <strong>Non-Diagnostic Notice:</strong> MediFlow provides educational and operational decision support. It does
        not diagnose medical conditions or replace qualified medical professionals. If you have a medical emergency,
        seek immediate care without waiting.
      </div>

      <Card>
        <form onSubmit={onSubmit} className="space-y-3">
          <div>
            <label className="block text-sm font-medium text-ink">Describe your symptoms</label>
            <textarea
              required
              rows={3}
              value={symptoms}
              onChange={(e) => setSymptoms(e.target.value)}
              placeholder="e.g. fever and cough for 2 days, or chest pain and shortness of breath"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-ink">Duration</label>
              <input
                type="text"
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
                placeholder="e.g. sudden, 2 hours, 3 days"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-ink">Relevant context (optional)</label>
              <input
                type="text"
                value={context}
                onChange={(e) => setContext(e.target.value)}
                placeholder="e.g. asthma, diabetic, pregnant"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          {error && <p className="text-sm text-danger">{error}</p>}
          <Button type="submit" disabled={loading}>
            {loading ? "Scoring..." : "Submit Assessment"}
          </Button>
        </form>
      </Card>

      {result && (
        <Card>
          {result.emergency_guidance && (
            <div className="mb-4 flex items-start gap-3 rounded-xl border border-red-300 bg-red-50 p-4 text-danger">
              <AlertTriangle size={20} className="mt-0.5 shrink-0" />
              <div>
                <p className="font-bold">Emergency Care Guidance</p>
                <p className="text-sm">{result.guidance}</p>
              </div>
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-semibold uppercase text-slate-500">Deterministic Acuity Score</p>
              <p className="text-3xl font-bold text-navy">
                {result.acuity_score} / 100 — {result.level}
              </p>
            </div>
            <Badge tone={result.emergency_guidance ? "danger" : "teal"}>{result.recommended_department}</Badge>
          </div>
          <p className="mt-3 text-sm text-slate-700">{result.explanation}</p>
          {result.indicators.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {result.indicators.map((ind) => (
                <Badge key={ind.code} tone={ind.severity === "CRITICAL" ? "danger" : "amber"}>
                  {ind.label}
                </Badge>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}

function AppointmentHistoryModule() {
  const queryClient = useQueryClient();
  const { data: appts = [], isLoading, error } = useQuery({
    queryKey: ["patient-appointments"],
    queryFn: async () => (await api.get<AppointmentItem[]>("/appointments")).data,
  });

  async function cancelBooking(id: string) {
    await api.put(`/appointments/${id}/cancel`);
    queryClient.invalidateQueries({ queryKey: ["patient-appointments"] });
  }

  async function downloadPdf(id: string, code: string) {
    const res = await api.get(`/appointments/${id}/confirmation-pdf`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${code}.pdf`;
    a.click();
  }

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Appointment History</h1>
      {isLoading && <p className="text-sm text-slate-500">Loading history...</p>}
      {error && <p className="text-sm text-danger">{extractErrorMessage(error)}</p>}
      {!isLoading && appts.length === 0 && (
        <Card>
          <p className="text-sm text-slate-600">No appointments found.</p>
        </Card>
      )}
      <div className="space-y-3">
        {appts.map((a) => (
          <Card key={a.id}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-semibold text-navy">
                  {a.booking_code} • {a.doctor_name} ({a.department_name})
                </p>
                <p className="text-xs text-slate-600">{new Date(a.starts_at).toLocaleString()}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={a.status === "CANCELLED" ? "danger" : "teal"}>{a.status}</Badge>
                <button
                  type="button"
                  onClick={() => downloadPdf(a.id, a.booking_code)}
                  className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-navy hover:bg-slate-50"
                >
                  PDF
                </button>
                {a.status !== "CANCELLED" && (
                  <button
                    type="button"
                    onClick={() => cancelBooking(a.id)}
                    className="rounded-lg border border-red-200 px-3 py-1 text-xs font-semibold text-danger hover:bg-red-50"
                  >
                    Cancel
                  </button>
                )}
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function PatientProfileModule() {
  const { data, isLoading } = useQuery({
    queryKey: ["patient-me"],
    queryFn: async () => (await api.get("/auth/patient/me")).data,
  });
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [saved, setSaved] = useState(false);

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    await api.put("/auth/patient/profile", { phone: phone || data?.phone, address: address || data?.address });
    setSaved(true);
  }

  if (isLoading) return <p className="text-sm text-slate-500">Loading profile...</p>;

  return (
    <Card>
      <h1 className="font-serif text-2xl text-navy">Patient Profile</h1>
      <p className="mt-1 text-sm text-slate-600">
        {data?.full_name} • {data?.email} • MRN: {data?.mrn}
      </p>
      <form onSubmit={saveProfile} className="mt-4 space-y-3">
        <div>
          <label className="block text-sm font-medium text-ink">Phone</label>
          <input
            type="text"
            defaultValue={data?.phone ?? ""}
            onChange={(e) => setPhone(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-ink">Address</label>
          <input
            type="text"
            defaultValue={data?.address ?? ""}
            onChange={(e) => setAddress(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        {saved && <p className="text-sm text-success">Profile updated.</p>}
        <Button type="submit">Save Profile</Button>
      </form>
    </Card>
  );
}

function PatientNotificationsModule() {
  const queryClient = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ["patient-notifications"],
    queryFn: async () =>
      (await api.get<{ id: string; title: string; body: string; read_at: string | null; created_at: string }[]>("/notifications")).data,
  });

  async function markRead(id: string) {
    await api.post(`/notifications/${id}/read`);
    queryClient.invalidateQueries({ queryKey: ["patient-notifications"] });
  }

  return (
    <div className="space-y-4">
      <h1 className="font-serif text-3xl text-navy">Notifications</h1>
      {isLoading && <p className="text-sm text-slate-500">Loading...</p>}
      {rows.length === 0 && !isLoading && <Card><p className="text-sm text-slate-600">No notifications yet.</p></Card>}
      {rows.map((n) => (
        <Card key={n.id}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-semibold text-navy">{n.title}</p>
              <p className="mt-1 text-sm text-slate-600">{n.body}</p>
            </div>
            {!n.read_at && (
              <button
                type="button"
                onClick={() => markRead(n.id)}
                className="text-xs font-semibold text-blue"
              >
                Mark read
              </button>
            )}
          </div>
        </Card>
      ))}
    </div>
  );
}
