import { AlertTriangle, Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { hospitalModules } from "../content/site";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Logo } from "./Logo";

type Level5Alert = {
  id: string;
  title: string;
  body: string;
};

export function HospitalShell() {
  const [open, setOpen] = useState(true);
  const [emergencyPop, setEmergencyPop] = useState<Level5Alert | null>(null);
  const [dismissedIds, setDismissedIds] = useState<Record<string, boolean>>({});
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (!user || user.account_type !== "STAFF") return;
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/live`);
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === "LEVEL_5_EMERGENCY_ALERT") {
          const p = msg.payload ?? {};
          setEmergencyPop({
            id: p.booking_code ?? String(Date.now()),
            title: `LEVEL 5 EMERGENCY: ${p.patient_name ?? "Patient"}`,
            body: `Symptoms: ${p.reason ?? "Critical"} • Doctor: ${p.doctor_name ?? ""} ${p.assigned_bed?.bed_code ? `• Bed: ${p.assigned_bed.bed_code}` : ""}`,
          });
        }
      } catch {
        // ignore parse error
      }
    };

    const timer = window.setInterval(async () => {
      try {
        const { data } = await api.get<{ id: string; title: string; body: string; category: string; read_at: string | null }[]>("/notifications");
        const unreadL5 = data.find((n) => n.category === "LEVEL_5_EMERGENCY_ALERT" && !n.read_at && !dismissedIds[n.id]);
        if (unreadL5) {
          setEmergencyPop({ id: unreadL5.id, title: unreadL5.title, body: unreadL5.body });
        }
      } catch {
        // ignore polling error
      }
    }, 6000);

    return () => {
      ws.close();
      window.clearInterval(timer);
    };
  }, [user, dismissedIds]);

  return (
    <div className="min-h-screen bg-canvas text-ink md:flex">
      <aside className={`${open ? "md:w-64" : "md:w-0 md:overflow-hidden"} border-r border-slate-200 bg-navy text-white md:min-h-screen`}>
        <div className="flex items-center justify-between px-4 py-4">
          <NavLink to="/" aria-label="Back to public site">
            <Logo light />
          </NavLink>
        </div>
        <nav className="flex gap-2 overflow-x-auto px-3 pb-4 md:flex-col md:overflow-visible" aria-label="Hospital ERP">
          {hospitalModules.map((item) => (
            <NavLink
              key={item.slug}
              to={item.slug}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold ${
                  isActive ? "bg-white text-navy" : "text-slate-200 hover:bg-white/10"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
          <button
            type="button"
            className="hidden rounded-lg border border-slate-200 p-2 md:inline-flex"
            aria-label={open ? "Collapse sidebar" : "Expand sidebar"}
            onClick={() => setOpen((value) => !value)}
          >
            {open ? <X size={16} /> : <Menu size={16} />}
          </button>
          <div className="flex items-center gap-3">
            {user ? (
              <>
                <span className="text-xs font-semibold uppercase tracking-wide text-teal">{user.role}</span>
                <span className="text-sm font-medium text-navy">{user.full_name}</span>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    navigate("/login");
                  }}
                  className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Sign out
                </button>
              </>
            ) : (
              <NavLink to="/login" className="text-sm font-semibold text-blue">
                Staff sign in
              </NavLink>
            )}
          </div>
        </header>
        <div className="p-4 md:p-6">
          {emergencyPop && (
            <div
              role="alert"
              className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-red-600 bg-red-600 px-4 py-3 text-white shadow-lg"
            >
              <div className="flex items-start gap-3">
                <AlertTriangle size={22} className="mt-0.5 shrink-0" />
                <div>
                  <p className="text-sm font-bold">{emergencyPop.title}</p>
                  <p className="text-xs text-red-100">{emergencyPop.body}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <NavLink
                  to="/hospital/beds"
                  className="rounded-lg bg-white px-3 py-1 text-xs font-bold text-red-700"
                >
                  View Beds
                </NavLink>
                <button
                  type="button"
                  onClick={async () => {
                    setDismissedIds((prev) => ({ ...prev, [emergencyPop.id]: true }));
                    try {
                      await api.post(`/notifications/${emergencyPop.id}/read`);
                    } catch {
                      // ignore if ws-only id
                    }
                    setEmergencyPop(null);
                  }}
                  className="rounded-lg border border-white/40 px-2.5 py-1 text-xs font-semibold hover:bg-white/10"
                >
                  Acknowledge
                </button>
              </div>
            </div>
          )}
          <Outlet />
        </div>
      </div>
    </div>
  );
}
