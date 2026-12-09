import { ArrowUpRight } from 'lucide-react';

interface ExploreOutlineButtonProps {
  onClick: () => void;
  disabled?: boolean;
  loading?: boolean;
  label?: string;
}

export function ExploreOutlineButton({
  onClick,
  disabled = false,
  loading = false,
  label = 'Explore',
}: ExploreOutlineButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || loading}
      aria-label={loading ? 'Opening Demo Workspace' : 'Explore Demo Workspace'}
      className="skillora-explore-btn group relative inline-flex items-center justify-between gap-4 h-[52px] pl-6 pr-2.5 rounded-full bg-[#FFFFFF] dark:bg-[#14120F] text-[#171512] dark:text-[#F7F4ED] border border-[#E4DDD0] dark:border-[#2C261D] transition-all duration-200 hover:border-[#D99B0E]/60 dark:hover:border-[#F5B82E]/50 active:scale-[0.98] whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-[#F5B82E] dark:focus-visible:ring-offset-[#0C0B09]"
    >
      {/* Animated hand-drawn circular / elliptical golden outline */}
      <svg
        className="pointer-events-none absolute -inset-[5px] w-[calc(100%+10px)] h-[calc(100%+10px)] overflow-visible"
        viewBox="0 0 184 64"
        fill="none"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path
          d="M 32 4.5 C 74 2.2, 118 2.8, 152 4.8 C 171 5.9, 180.5 16.8, 180.2 32.5 C 179.9 47.5, 169.5 58.6, 150.5 59.5 C 112 61.3, 68 60.8, 33 59.2 C 14.5 58.3, 4 47.4, 4.2 32 C 4.4 16.5, 14.5 5.6, 32 4.5 Z"
          className="skillora-explore-stroke stroke-[#D99B0E] dark:stroke-[#F5B82E]"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <path
          d="M 35 6.8 C 79 4.5, 116 5.2, 149 6.6 C 167 7.4, 178 17.5, 178 32 C 178 46.2, 167.5 56.8, 148 57.6 C 110 59.1, 70 58.4, 34 57.2 C 16.5 56.6, 6.4 46.8, 6.2 32.2 C 6 17.6, 17 7.6, 35 6.8 Z"
          className="skillora-explore-stroke-alt stroke-[#D99B0E]/35 dark:stroke-[#F5B82E]/30"
          strokeWidth="1.2"
          strokeLinecap="round"
        />
      </svg>

      <span className="relative z-10 font-display text-sm font-semibold tracking-tight text-[#171512] dark:text-[#F7F4ED] group-hover:text-[#8C5E00] dark:group-hover:text-[#F5B82E] transition-colors">
        {loading ? 'Opening…' : label}
      </span>

      <span
        className="relative z-10 h-9 w-9 rounded-full bg-[#171512] dark:bg-[#F5B82E] text-[#F5B82E] dark:text-[#0C0B09] inline-flex items-center justify-center transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 shrink-0"
        aria-hidden="true"
      >
        <ArrowUpRight className="h-4 w-4" strokeWidth={2.2} />
      </span>
    </button>
  );
}
