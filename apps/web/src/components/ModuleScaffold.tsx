import { useParams } from "react-router-dom";
import { hospitalModules, patientModules } from "../content/site";
import { PhaseNotice } from "./PhaseNotice";

type ModuleScaffoldProps = {
  area: "patient" | "hospital";
};

export function ModuleScaffold({ area }: ModuleScaffoldProps) {
  const { module } = useParams();
  const items = area === "hospital" ? hospitalModules : patientModules;
  const current = items.find((item) => item.slug === module);

  if (!current) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-card p-6 shadow-card">
        <h1 className="font-serif text-3xl text-navy">Section not found</h1>
        <p className="mt-2 text-slate-600">That path is not part of this portal.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-teal">
          {area === "hospital" ? "Hospital ERP" : "Patient portal"}
        </p>
        <h1 className="mt-1 font-serif text-3xl text-navy">{current.label}</h1>
      </div>
      <PhaseNotice phase="2–3">
        This module is part of the application shell. It does not load operational records yet. Live data will come from
        the MediFlow API and PostgreSQL.
      </PhaseNotice>
    </div>
  );
}
