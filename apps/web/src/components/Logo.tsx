type LogoProps = {
  light?: boolean;
};

export function Logo({ light = false }: LogoProps) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold ${light ? "text-white" : "text-navy"}`}>
      <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill={light ? "#1E3A5F" : "#102A43"} />
        <path
          d="M8 16h4l2-5 3 10 2-5h5"
          fill="none"
          stroke="#2DD4BF"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      MediFlow
    </span>
  );
}
