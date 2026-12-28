import { Navigate, Route, Routes } from "react-router-dom";
import { HospitalShell } from "./components/HospitalShell";
import { PatientShell } from "./components/PatientShell";
import { PublicLayout } from "./components/PublicLayout";
import { AboutPage } from "./pages/AboutPage";
import { DoctorsPage } from "./pages/DoctorsPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { ServicesPage } from "./pages/ServicesPage";
import { HospitalModules } from "./pages/hospital/HospitalModules";
import { PatientModules } from "./pages/patient/PatientModules";
import { CommandCentrePage } from "./pages/CommandCentrePage";

export function App() {
  return (
    <Routes>
      <Route path="/command-centre" element={<CommandCentrePage />} />
      <Route element={<PublicLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/services" element={<ServicesPage />} />
        <Route path="/doctors" element={<DoctorsPage />} />
        <Route path="/login" element={<LoginPage />} />
      </Route>
      <Route path="/patient" element={<PatientShell />}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path=":module" element={<PatientModules />} />
      </Route>
      <Route path="/hospital" element={<HospitalShell />}>
        <Route index element={<Navigate to="overview" replace />} />
        <Route path=":module" element={<HospitalModules />} />
      </Route>
      <Route
        path="*"
        element={
          <div className="mx-auto max-w-xl px-4 py-16">
            <h1 className="font-serif text-3xl text-navy">Page not found</h1>
            <a href="/" className="mt-4 inline-flex font-semibold text-blue">
              Return home
            </a>
          </div>
        }
      />
    </Routes>
  );
}
