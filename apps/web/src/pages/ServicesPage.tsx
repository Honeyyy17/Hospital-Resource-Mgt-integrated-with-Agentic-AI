import { serviceCatalog } from "../content/site";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";

export function ServicesPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-12">
      <Badge tone="warning">Demonstration information</Badge>
      <h1 className="mt-3 font-serif text-4xl text-navy">Hospital services</h1>
      <p className="mt-3 max-w-3xl text-slate-600">
        These descriptions explain the workflows MediFlow will coordinate. They are not a directory of a real hospital
        and they do not list live capacity.
      </p>
      <div className="mt-8 grid gap-4 md:grid-cols-2">
        {serviceCatalog.map((service) => (
          <Card key={service.title}>
            <h2 className="text-lg font-semibold text-navy">{service.title}</h2>
            <p className="mt-2 text-sm text-slate-600">{service.body}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
