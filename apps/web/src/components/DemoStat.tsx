import { useEffect, useState } from "react";

type DemoStatProps = {
  label: string;
  value: number;
  detail: string;
  suffix?: string;
};

export function DemoStat({ label, value, detail, suffix = "" }: DemoStatProps) {
  const [shown, setShown] = useState(0);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) {
      setShown(value);
      return;
    }
    const start = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / 700);
      setShown(Math.round(value * progress));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value]);

  return (
    <div className="rounded-2xl border border-slate-200 bg-card p-5 shadow-card">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Demonstration data</p>
      <p className="mt-3 font-serif text-4xl text-navy">
        {shown}
        {suffix}
      </p>
      <p className="mt-1 font-semibold text-ink">{label}</p>
      <p className="mt-1 text-sm text-slate-600">{detail}</p>
    </div>
  );
}
