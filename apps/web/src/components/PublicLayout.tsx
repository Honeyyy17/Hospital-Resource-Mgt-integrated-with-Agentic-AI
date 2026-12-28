import { Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { fetchHealth } from "../lib/api";
import { Button } from "./Button";
import { Logo } from "./Logo";

const links = [
  { to: "/", label: "Home" },
  { to: "/about", label: "About" },
  { to: "/services", label: "Services" },
  { to: "/doctors", label: "Find Doctors" },
  { to: "/login", label: "Login" },
];

export function PublicLayout() {
  const [open, setOpen] = useState(false);
  const [apiUp, setApiUp] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;
    fetchHealth().then((health) => {
      if (active) setApiUp(health?.status === "ok");
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <NavLink to="/" aria-label="MediFlow home">
            <Logo />
          </NavLink>
          <nav className="hidden items-center gap-6 md:flex" aria-label="Primary">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === "/"}
                className={({ isActive }) =>
                  `text-sm font-semibold ${isActive ? "text-blue" : "text-ink hover:text-blue"}`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
          <div className="hidden md:block">
            <Button to="/login">Get Started</Button>
          </div>
          <button
            type="button"
            className="rounded-lg border border-slate-200 p-2 md:hidden"
            aria-expanded={open}
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((value) => !value)}
          >
            {open ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
        {open && (
          <nav className="flex flex-col gap-2 border-t border-slate-200 px-4 py-3 md:hidden" aria-label="Mobile">
            {links.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.to === "/"} onClick={() => setOpen(false)} className="py-1 font-semibold">
                {link.label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>
      <main id="content" className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 bg-navy text-slate-100">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-10 md:grid-cols-3">
          <div>
            <Logo light />
            <p className="mt-3 text-sm text-slate-300">Intelligent Hospital Operations. Human-Controlled Decisions.</p>
          </div>
          <div className="text-sm text-slate-300">
            <p className="font-semibold text-white">Safety notice</p>
            <p className="mt-2">
              MediFlow provides educational and operational decision support. It does not diagnose medical conditions or
              replace qualified medical professionals.
            </p>
          </div>
          <div className="text-sm text-slate-300">
            <p className="font-semibold text-white">API status</p>
            <p className="mt-2">
              {apiUp === null && "Checking the local API."}
              {apiUp === true && "The API gateway health check succeeded."}
              {apiUp === false && "The API gateway is not reachable from this page."}
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
