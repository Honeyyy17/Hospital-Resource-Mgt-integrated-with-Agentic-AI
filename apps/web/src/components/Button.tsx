import { Link } from "react-router-dom";

type ButtonProps = {
  children: React.ReactNode;
  to?: string;
  variant?: "primary" | "secondary" | "ghost";
  type?: "button" | "submit";
  disabled?: boolean;
  onClick?: () => void;
};

const styles = {
  primary: "bg-blue text-white hover:bg-blue/90 disabled:opacity-50",
  secondary: "bg-white text-navy border border-slate-200 hover:border-slate-300 disabled:opacity-50",
  ghost: "bg-transparent text-white border border-white/30 hover:bg-white/10 disabled:opacity-50",
};

export function Button({ children, to, variant = "primary", type = "button", disabled, onClick }: ButtonProps) {
  const className = `inline-flex items-center justify-center rounded-lg px-4 py-2.5 text-sm font-semibold transition ${styles[variant]}`;
  if (to) {
    return (
      <Link to={to} className={className}>
        {children}
      </Link>
    );
  }
  return (
    <button type={type} disabled={disabled} onClick={onClick} className={className}>
      {children}
    </button>
  );
}
