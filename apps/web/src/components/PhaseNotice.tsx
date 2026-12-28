type PhaseNoticeProps = {
  phase: string;
  children: React.ReactNode;
};

export function PhaseNotice({ phase, children }: PhaseNoticeProps) {
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-ink" role="status">
      <span className="font-semibold">Phase {phase}. </span>
      {children}
    </div>
  );
}
