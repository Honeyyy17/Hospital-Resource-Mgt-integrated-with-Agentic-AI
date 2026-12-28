import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { api, extractErrorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters"),
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  phone: z.string().optional(),
});

type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

export function LoginPage() {
  const navigate = useNavigate();
  const { loginSuccess } = useAuth();
  const [patientMode, setPatientMode] = useState<"login" | "register" | "forgot">("login");
  const [patientError, setPatientError] = useState<string | null>(null);
  const [patientMessage, setPatientMessage] = useState<string | null>(null);
  const [staffError, setStaffError] = useState<string | null>(null);
  const [forgotEmail, setForgotEmail] = useState("");

  const patientForm = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });
  const registerForm = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });
  const staffForm = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  async function onPatientLogin(values: LoginValues) {
    setPatientError(null);
    try {
      const { data } = await api.post("/auth/patient/login", values);
      loginSuccess(data.access_token, {
        ...data.user,
        role: data.role,
        account_type: "PATIENT",
        permissions: data.permissions ?? [],
      });
      navigate("/patient/dashboard");
    } catch (err) {
      setPatientError(extractErrorMessage(err));
    }
  }

  async function onPatientRegister(values: RegisterValues) {
    setPatientError(null);
    try {
      const { data } = await api.post("/auth/patient/register", values);
      loginSuccess(data.access_token, {
        ...data.user,
        role: "PATIENT",
        account_type: "PATIENT",
        permissions: [],
      });
      navigate("/patient/dashboard");
    } catch (err) {
      setPatientError(extractErrorMessage(err));
    }
  }

  async function onForgotPassword(e: React.FormEvent) {
    e.preventDefault();
    setPatientError(null);
    setPatientMessage(null);
    try {
      const { data } = await api.post("/auth/patient/forgot-password", { email: forgotEmail });
      setPatientMessage(
        data.reset_token_preview
          ? `${data.message} Token (dev preview): ${data.reset_token_preview}`
          : data.message,
      );
    } catch (err) {
      setPatientError(extractErrorMessage(err));
    }
  }

  async function onStaffLogin(values: LoginValues) {
    setStaffError(null);
    try {
      const { data } = await api.post("/auth/hospital/login", values);
      loginSuccess(data.access_token, {
        ...data.user,
        role: data.role,
        account_type: "STAFF",
        permissions: data.permissions ?? [],
      });
      navigate("/hospital/overview");
    } catch (err) {
      setStaffError(extractErrorMessage(err));
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-12">
      <h1 className="font-serif text-4xl text-navy">Portal Sign In</h1>
      <p className="mt-3 max-w-2xl text-slate-600">
        Patient and hospital staff use separate authentication endpoints and role-based permissions enforced by FastAPI.
      </p>

      <div className="mt-8 grid gap-6 md:grid-cols-2">
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="patient" className="text-xl font-semibold text-navy">
              {patientMode === "login"
                ? "Patient Login"
                : patientMode === "register"
                  ? "Patient Registration"
                  : "Reset Patient Password"}
            </h2>
            <div className="flex gap-2 text-xs font-semibold">
              <button
                type="button"
                onClick={() => {
                  setPatientMode("login");
                  setPatientError(null);
                }}
                className={`rounded px-2 py-1 ${patientMode === "login" ? "bg-navy text-white" : "text-blue"}`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => {
                  setPatientMode("register");
                  setPatientError(null);
                }}
                className={`rounded px-2 py-1 ${patientMode === "register" ? "bg-navy text-white" : "text-blue"}`}
              >
                Register
              </button>
              <button
                type="button"
                onClick={() => {
                  setPatientMode("forgot");
                  setPatientError(null);
                }}
                className={`rounded px-2 py-1 ${patientMode === "forgot" ? "bg-navy text-white" : "text-blue"}`}
              >
                Forgot
              </button>
            </div>
          </div>

          {patientError && (
            <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">
              {patientError}
            </p>
          )}
          {patientMessage && (
            <p className="mt-3 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-success">{patientMessage}</p>
          )}

          {patientMode === "login" && (
            <form onSubmit={patientForm.handleSubmit(onPatientLogin)} className="mt-4 space-y-3">
              <div>
                <label className="block text-sm font-medium text-ink">Email</label>
                <input
                  type="email"
                  {...patientForm.register("email")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  placeholder="patient@example.com"
                />
                {patientForm.formState.errors.email && (
                  <p className="mt-1 text-xs text-danger">{patientForm.formState.errors.email.message}</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium text-ink">Password</label>
                <input
                  type="password"
                  {...patientForm.register("password")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {patientForm.formState.errors.password && (
                  <p className="mt-1 text-xs text-danger">{patientForm.formState.errors.password.message}</p>
                )}
              </div>
              <Button type="submit" disabled={patientForm.formState.isSubmitting}>
                {patientForm.formState.isSubmitting ? "Signing in..." : "Sign in as Patient"}
              </Button>
            </form>
          )}

          {patientMode === "register" && (
            <form onSubmit={registerForm.handleSubmit(onPatientRegister)} className="mt-4 space-y-3">
              <div>
                <label className="block text-sm font-medium text-ink">Full Name</label>
                <input
                  type="text"
                  {...registerForm.register("full_name")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {registerForm.formState.errors.full_name && (
                  <p className="mt-1 text-xs text-danger">{registerForm.formState.errors.full_name.message}</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium text-ink">Email</label>
                <input
                  type="email"
                  {...registerForm.register("email")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {registerForm.formState.errors.email && (
                  <p className="mt-1 text-xs text-danger">{registerForm.formState.errors.email.message}</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium text-ink">Password (min 8 chars)</label>
                <input
                  type="password"
                  {...registerForm.register("password")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {registerForm.formState.errors.password && (
                  <p className="mt-1 text-xs text-danger">{registerForm.formState.errors.password.message}</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium text-ink">Phone (optional)</label>
                <input
                  type="text"
                  {...registerForm.register("phone")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <Button type="submit" disabled={registerForm.formState.isSubmitting}>
                {registerForm.formState.isSubmitting ? "Creating account..." : "Create Patient Account"}
              </Button>
            </form>
          )}

          {patientMode === "forgot" && (
            <form onSubmit={onForgotPassword} className="mt-4 space-y-3">
              <div>
                <label className="block text-sm font-medium text-ink">Registered Email</label>
                <input
                  type="email"
                  required
                  value={forgotEmail}
                  onChange={(e) => setForgotEmail(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <Button type="submit">Request Reset Token</Button>
            </form>
          )}
        </Card>

        <Card>
          <h2 id="staff" className="text-xl font-semibold text-navy">
            Hospital Staff Login
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Role-based access for Admin, Doctor, Nurse, Resource Manager, and Receptionist.
          </p>
          {staffError && (
            <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">
              {staffError}
            </p>
          )}
          <form onSubmit={staffForm.handleSubmit(onStaffLogin)} className="mt-4 space-y-3">
            <div>
              <label className="block text-sm font-medium text-ink">Staff Email</label>
              <input
                type="email"
                {...staffForm.register("email")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="staff@mediflow.local"
              />
              {staffForm.formState.errors.email && (
                <p className="mt-1 text-xs text-danger">{staffForm.formState.errors.email.message}</p>
              )}
            </div>
            <div>
              <label className="block text-sm font-medium text-ink">Password</label>
              <input
                type="password"
                {...staffForm.register("password")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {staffForm.formState.errors.password && (
                <p className="mt-1 text-xs text-danger">{staffForm.formState.errors.password.message}</p>
              )}
            </div>
            <Button type="submit" disabled={staffForm.formState.isSubmitting}>
              {staffForm.formState.isSubmitting ? "Signing in..." : "Sign in to Hospital ERP"}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
