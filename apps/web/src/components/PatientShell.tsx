import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { patientModules } from "../content/site";
import { useAuth } from "../lib/auth";
import { Logo } from "./Logo";

export function PatientShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <NavLink to="/" aria-label="Back to public site">
            <Logo />
          </NavLink>
          <div className="flex items-center gap-3 text-sm">
            {user ? (
              <>
                <span className="font-medium text-navy">{user.full_name}</span>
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
              <NavLink to="/login" className="font-semibold text-blue">
                Sign in
              </NavLink>
            )}
          </div>
        </div>
      </header>
      <div className="mx-auto grid max-w-6xl gap-6 px-4 py-6 md:grid-cols-[220px_1fr]">
        <nav className="flex gap-2 overflow-x-auto md:flex-col" aria-label="Patient">
          {patientModules.map((item) => (
            <NavLink
              key={item.slug}
              to={item.slug}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold ${
                  isActive ? "bg-navy text-white" : "bg-white text-ink hover:bg-slate-100"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div>
          <Outlet />
        </div>
      </div>
    </div>
  );
}
