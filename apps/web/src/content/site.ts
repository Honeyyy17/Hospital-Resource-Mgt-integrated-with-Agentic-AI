export const hospitalModules = [
  { slug: "overview", label: "Overview" },
  { slug: "patients", label: "Patient Management" },
  { slug: "appointments", label: "Appointments" },
  { slug: "doctors", label: "Doctor Management" },
  { slug: "beds", label: "Bed Management" },
  { slug: "icu", label: "ICU Management" },
  { slug: "oxygen", label: "Oxygen Management" },
  { slug: "ventilators", label: "Ventilator Management" },
  { slug: "agents", label: "AI Agent Operations" },
  { slug: "approvals", label: "Approval Center" },
  { slug: "notifications", label: "Notifications" },
  { slug: "analytics", label: "Analytics" },
  { slug: "audit", label: "Audit Logs" },
  { slug: "staff", label: "Staff Management" },
  { slug: "settings", label: "Settings" },
] as const;

export const patientModules = [
  { slug: "dashboard", label: "Dashboard" },
  { slug: "doctors", label: "Find Doctors" },
  { slug: "book", label: "Book Appointment" },
  { slug: "assessment", label: "Symptom Assessment" },
  { slug: "history", label: "Appointment History" },
  { slug: "profile", label: "Profile" },
  { slug: "notifications", label: "Notifications" },
] as const;

export const serviceCatalog = [
  {
    title: "Outpatient consultations",
    body: "Scheduled department visits. Booking, reminders, and confirmation documents will be persisted in PostgreSQL.",
  },
  {
    title: "Emergency services",
    body: "Warning indicators surface emergency guidance immediately. Assessment never delays that guidance.",
  },
  {
    title: "ICU",
    body: "Intensive care capacity is tracked as beds with an ICU ward type and a separate occupancy view.",
  },
  {
    title: "CCU",
    body: "Coronary care beds are inventoried beside general wards so transfers stay visible.",
  },
  {
    title: "General wards",
    body: "Bed status moves through available, occupied, reserved, cleaning, and maintenance.",
  },
  {
    title: "Ventilator support",
    body: "Each ventilator is an asset with status, location, and a maintenance history.",
  },
  {
    title: "Oxygen management",
    body: "Cylinders, bulk tanks, and manifold banks are inventory records with transaction history.",
  },
] as const;

export const demoStats = [
  { label: "Sample beds", value: 48, detail: "Illustrative ward capacity" },
  { label: "Sample ICU beds", value: 12, detail: "Illustrative critical-care capacity" },
  { label: "Sample cylinder availability", value: 86, suffix: "%", detail: "Illustrative inventory level" },
  { label: "Specialized agents", value: 3, detail: "Clinical, Resource, and Safety" },
] as const;
