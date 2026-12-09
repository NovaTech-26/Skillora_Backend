interface RadialScoreGaugeProps {
  score: number;
  label: string;
  sublabel?: string;
  size?: number;
  strokeWidth?: number;
}

export function RadialScoreGauge({
  score,
  label,
  sublabel,
  size = 168,
  strokeWidth = 10,
}: RadialScoreGaugeProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(score)));
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  const statusText =
    clamped >= 80
      ? 'Strong Ready'
      : clamped >= 60
        ? 'Developing'
        : 'Needs Focus';

  return (
    <figure
      className="flex flex-col items-center justify-center"
      aria-label={`${label}: ${clamped} percent (${statusText})`}
    >
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="-rotate-90"
          role="img"
          aria-hidden="true"
        >
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            className="stroke-[#E4DDD0] dark:stroke-[#29241D]"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            className="stroke-[#D99B0E] dark:stroke-[#F5B82E] transition-[stroke-dashoffset] duration-700 ease-out"
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-3">
          <span className="font-mono tabular-nums text-3xl font-semibold text-[#171512] dark:text-[#F7F4ED]">
            {clamped}%
          </span>
          <span className="mt-0.5 text-xs font-medium text-[#8C5E00] dark:text-[#F5B82E]">
            {statusText}
          </span>
        </div>
      </div>
      <figcaption className="mt-3 text-center">
        <p className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED]">{label}</p>
        {sublabel && (
          <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">{sublabel}</p>
        )}
      </figcaption>
    </figure>
  );
}
