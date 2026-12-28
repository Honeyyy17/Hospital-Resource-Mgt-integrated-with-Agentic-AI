import { FormEvent, useState } from "react";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";

const departments = ["All departments", "General Medicine", "Emergency", "ICU", "Cardiology"];

export function DoctorsPage() {
  const [message, setMessage] = useState("");

  function onSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("The doctor directory is not connected in this build. Phase 3 will query PostgreSQL.");
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-12">
      <Badge tone="teal">Directory not connected</Badge>
      <h1 className="mt-3 font-serif text-4xl text-navy">Find doctors</h1>
      <p className="mt-3 max-w-3xl text-slate-600">
        Search and department filters are in place. This page does not invent doctor profiles.
      </p>
      <Card className="mt-8">
        <form className="grid gap-4 md:grid-cols-[1fr_220px_auto]" onSubmit={onSearch}>
          <label className="block text-sm font-semibold">
            Doctor or specialty
            <input
              name="query"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-normal"
              placeholder="Search will be enabled with the API"
            />
          </label>
          <label className="block text-sm font-semibold">
            Department
            <select name="department" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-normal">
              {departments.map((department) => (
                <option key={department}>{department}</option>
              ))}
            </select>
          </label>
          <div className="self-end">
            <Button type="submit">Search</Button>
          </div>
        </form>
        {message && (
          <p className="mt-4 text-sm text-ink" role="status">
            {message}
          </p>
        )}
      </Card>
    </div>
  );
}
