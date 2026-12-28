type BadgeProps = {
  children: React.ReactNode;
  tone?: "neutral" | "warning" | "teal" | "danger" | "amber" | "navy";
};

const tones = {
  neutral: "bg-slate-100 text-ink",
  warning: "bg-amber-50 text-amber-800",
  amber: "bg-amber-50 text-amber-800",
  teal: "bg-teal/10 text-teal",
  danger: "bg-red-50 text-danger",
  navy: "bg-navy text-white",
};

export function Badge({ children, tone = "neutral" }: BadgeProps) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold ${tones[tone]}`}>
      {children}
    </span>
  );
}
