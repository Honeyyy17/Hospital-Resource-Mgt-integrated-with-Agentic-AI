import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowRight, Bot, CheckCircle2, RefreshCw, ShieldAlert, Terminal, Wrench } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, extractErrorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

type AgentSummary = {
  name: string;
  responsibilities: string;
  status: string;
  tools: string[];
  task_count: number;
  successful_count: number;
  failed_count: number;
  last_execution: string | null;
  last_task: string | null;
};

export function CommandCentrePage() {
  const { user, loginSuccess } = useAuth();
  const queryClient = useQueryClient();
  const [selectedAgent, setSelectedAgent] = useState<string>("TriageAgent");
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginError, setLoginError] = useState<string | null>(null);
  const [loggingIn, setLoggingIn] = useState(false);
  const [prompt, setPrompt] = useState("Check ICU bed availability and oxygen status, auto-restock if low.");
  const [proposedAction, setProposedAction] = useState("");
  const [autoApprove, setAutoApprove] = useState(false);
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const { data: health } = useQuery({
    queryKey: ["cmd-agents-health"],
    enabled: Boolean(user && user.account_type === "STAFF"),
    queryFn: async () => (await api.get<{ orchestrator: string; provider: string; total_traces: number; agents: AgentSummary[] }>("/agents/health")).data,
    refetchInterval: 8000,
  });

  const { data: detail } = useQuery({
    queryKey: ["cmd-agent-detail", selectedAgent],
    enabled: Boolean(user && user.account_type === "STAFF" && selectedAgent),
    queryFn: async () => (await api.get(`/agents/${selectedAgent}/detail`)).data,
  });

  const { data: outbox = [] } = useQuery({
    queryKey: ["cmd-outbox"],
    enabled: Boolean(user && user.account_type === "STAFF"),
    queryFn: async () => (await api.get<{ id: string; topic: string; aggregate_id: string; status: string; attempts: number }[]>("/analytics/outbox")).data,
  });

  useEffect(() => {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/live`);
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    return () => ws.close();
  }, []);

  async function runCommand(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const { data } = await api.post("/agents/run", {
        prompt,
        context: proposedAction
          ? { proposed_action_type: proposedAction, reference: "command-centre", auto_approve: autoApprove }
          : { auto_propose_refill: true, auto_restock: true, auto_approve: autoApprove },
      });
      setRunResult(data);
      queryClient.invalidateQueries({ queryKey: ["cmd-agents-health"] });
      queryClient.invalidateQueries({ queryKey: ["cmd-agent-detail"] });
      queryClient.invalidateQueries({ queryKey: ["cmd-outbox"] });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRunning(false);
    }
  }

  async function replayOutbox(id: string) {
    await api.post(`/analytics/outbox/${id}/replay`);
    queryClient.invalidateQueries({ queryKey: ["cmd-outbox"] });
  }

  async function handleStaffLogin(e: React.FormEvent) {
    e.preventDefault();
    setLoggingIn(true);
    setLoginError(null);
    try {
      const { data } = await api.post("/auth/hospital/login", {
        email: loginEmail,
        password: loginPassword,
      });
      loginSuccess(data.access_token, {
        ...data.user,
        role: data.role,
        account_type: "STAFF",
        permissions: data.permissions ?? [],
      });
    } catch (err) {
      setLoginError(extractErrorMessage(err));
    } finally {
      setLoggingIn(false);
    }
  }

  if (!user || user.account_type !== "STAFF") {
    return (
      <div className="min-h-screen bg-slate-950 px-6 py-16 text-slate-100">
        <div className="mx-auto max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8">
          <div className="flex items-center gap-2">
            <Bot className="text-teal" size={22} />
            <h1 className="text-xl font-bold">AI Agent Operations Command Centre</h1>
          </div>
          <p className="mt-2 text-sm text-slate-400">
            Sign in with your Hospital Staff credentials to operate the six-agent command centre.
          </p>
          {loginError && (
            <p role="alert" className="mt-3 rounded-lg bg-red-950/70 px-3 py-2 text-xs text-red-300 border border-red-800">
              {loginError}
            </p>
          )}
          <form onSubmit={handleStaffLogin} className="mt-4 space-y-3">
            <div>
              <label className="block text-xs font-medium text-slate-300">Staff Email</label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="admin@mediflow.local"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300">Password</label>
              <input
                type="password"
                required
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
            </div>
            <button
              type="submit"
              disabled={loggingIn}
              className="w-full rounded-lg bg-teal px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal/90 disabled:opacity-50"
            >
              {loggingIn ? "Signing in..." : "Sign in to Command Centre"}
            </button>
          </form>
          <div className="mt-4 text-center">
            <Link to="/login#staff" className="text-xs text-slate-400 hover:text-slate-200">
              Or use the main Portal Login page
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const routedAgents = (runResult?.routed_agents as string[] | undefined) ?? [];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Bot className="text-teal" size={24} />
            <div>
              <h1 className="text-lg font-bold tracking-tight">MediFlow AI Command Centre</h1>
              <p className="text-xs text-slate-400">Six-Agent Network • Deterministic Orchestrator • SafetyAgent Gate</p>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className={`rounded-full px-3 py-1 font-semibold ${wsConnected ? "bg-emerald-950 text-emerald-300 border border-emerald-700" : "bg-slate-800 text-slate-300"}`}>
              {wsConnected ? "WebSocket Live" : "Polling Active"}
            </span>
            <Link to="/hospital/overview" className="rounded-lg border border-slate-700 px-3 py-1.5 font-semibold text-slate-200 hover:bg-slate-800">
              Hospital ERP
            </Link>
            <Link to="/hospital/approvals" className="rounded-lg bg-blue px-3 py-1.5 font-semibold text-white">
              Approval Center
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {/* 6 Agent Cards */}
        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {health?.agents.map((a) => (
            <button
              key={a.name}
              type="button"
              onClick={() => setSelectedAgent(a.name)}
              className={`rounded-2xl border p-4 text-left transition ${
                selectedAgent === a.name
                  ? "border-teal bg-slate-900 ring-1 ring-teal"
                  : "border-slate-800 bg-slate-900/60 hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold text-white">{a.name}</span>
                <span className="rounded-full bg-emerald-950 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                  {a.status}
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-400">{a.responsibilities}</p>
              <div className="mt-3 flex flex-wrap items-center justify-between text-[11px] text-slate-300">
                <span>Tools: {a.tools.length}</span>
                <span>Tasks: {a.task_count} (OK: {a.successful_count})</span>
              </div>
            </button>
          ))}
        </section>

        {/* Live Orchestrator Runner + Execution Timeline */}
        <section className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Terminal size={16} className="text-teal" /> Execute Deterministic Orchestrator
            </div>
            <form onSubmit={runCommand} className="mt-3 space-y-3">
              <textarea
                rows={3}
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
              <div className="flex flex-wrap gap-3">
                <select
                  value={proposedAction}
                  onChange={(e) => setProposedAction(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200"
                >
                  <option value="">Auto-detect proposal (incl. auto-restock)</option>
                  <option value="oxygen.refill">Propose oxygen.refill</option>
                  <option value="bed.assign">Propose bed.assign</option>
                  <option value="ventilator.assign">Propose ventilator.assign</option>
                </select>
                <label className="inline-flex items-center gap-1.5 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={autoApprove}
                    onChange={(e) => setAutoApprove(e.target.checked)}
                    className="rounded border-slate-600"
                  />
                  Auto-Approve (Authorized Staff)
                </label>
                <button
                  type="submit"
                  disabled={running}
                  className="rounded-lg bg-teal px-4 py-2 text-xs font-semibold text-white hover:bg-teal/90 disabled:opacity-50"
                >
                  {running ? "Running..." : "Run Six-Agent Pipeline"}
                </button>
              </div>
            </form>
            {error && <p className="mt-2 text-xs text-red-400">{error}</p>}
            {runResult && (
              <div className="mt-4 space-y-2 rounded-xl border border-slate-800 bg-slate-950 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-teal">{String(runResult.trace_id)}</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5">{String(runResult.final_status)} • {String(runResult.latency_ms)} ms</span>
                </div>
                <p className="text-slate-300">{String(runResult.summary)}</p>
                <div className="flex flex-wrap items-center gap-1 pt-1 text-[11px] text-slate-400">
                  <span>Request</span>
                  <ArrowRight size={12} />
                  <span>Orchestrator ({String(runResult.intent)})</span>
                  {routedAgents.map((ag) => (
                    <span key={ag} className="inline-flex items-center gap-1">
                      <ArrowRight size={12} />
                      <span className="text-emerald-300">{ag}</span>
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Individual Agent Detail Panel */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold text-white">
                <Wrench size={16} className="text-blue" /> Agent Detail: {selectedAgent}
              </div>
              <span className="text-xs text-slate-400">{detail?.tools?.length ?? 0} allowlisted tools</span>
            </div>
            <p className="mt-2 text-xs text-slate-400">{detail?.responsibilities}</p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {detail?.tools?.map((t: string) => (
                <span key={t} className="rounded-md border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-200">
                  {t}()
                </span>
              ))}
            </div>
            <h3 className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-400">Recent Traces</h3>
            <div className="mt-2 max-h-48 space-y-2 overflow-y-auto">
              {detail?.traces?.length ? (
                detail.traces.slice(0, 6).map((tr: { id: string; trace_id: string; input_summary: string; execution_status: string }) => (
                  <div key={tr.id} className="rounded-lg border border-slate-800 bg-slate-950 p-2 text-xs">
                    <div className="flex justify-between font-mono text-[11px] text-slate-400">
                      <span>{tr.trace_id}</span>
                      <span className="text-teal">{tr.execution_status}</span>
                    </div>
                    <p className="mt-1 truncate text-slate-200">{tr.input_summary}</p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-500">No traces recorded for this agent yet.</p>
              )}
            </div>
          </div>
        </section>

        {/* Transactional Outbox & Failed-Event Recovery */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Activity size={16} className="text-teal" /> Transactional Outbox & Event Recovery
            </div>
            <span className="text-xs text-slate-400">{outbox.length} recorded outbox events</span>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-4">Topic</th>
                  <th className="py-2 pr-4">Aggregate</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Attempts</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {outbox.slice(0, 10).map((ev) => (
                  <tr key={ev.id} className="border-b border-slate-800/60">
                    <td className="py-2 pr-4 font-mono text-teal">{ev.topic}</td>
                    <td className="py-2 pr-4 font-mono">{ev.aggregate_id}</td>
                    <td className="py-2 pr-4">
                      {ev.status === "PUBLISHED" ? (
                        <span className="inline-flex items-center gap-1 text-emerald-300"><CheckCircle2 size={12} /> {ev.status}</span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-amber-300"><ShieldAlert size={12} /> {ev.status}</span>
                      )}
                    </td>
                    <td className="py-2 pr-4">{ev.attempts}</td>
                    <td className="py-2">
                      <button type="button" onClick={() => replayOutbox(ev.id)} className="inline-flex items-center gap-1 text-blue hover:underline">
                        <RefreshCw size={12} /> Replay
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  );
}
