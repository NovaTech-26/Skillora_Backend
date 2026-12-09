import React from 'react';
import { Zap } from 'lucide-react';

interface GetStartedBannerButtonProps {
  onClick: () => void;
  label?: string;
}

export function GetStartedBannerButton({
  onClick,
  label = 'GET STARTED',
}: GetStartedBannerButtonProps) {
  const characters = Array.from(label);

  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      className="skillora-gs-btn group whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-4 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-[#F5B82E] dark:focus-visible:ring-offset-[#0C0B09] rounded-xl"
    >
      <span className="skillora-gs-bg" aria-hidden="true" />
      <span className="skillora-gs-shine" aria-hidden="true" />

      <span className="relative z-10 inline-flex items-center gap-2.5" aria-hidden="true">
        <Zap
          className="h-4 w-4 text-[#0C0B09] fill-[#0C0B09]/20 transition-transform duration-200 group-hover:-rotate-12 group-hover:scale-110 shrink-0"
          strokeWidth={2.4}
        />

        <span className="inline-flex flex-col items-center">
          <span className="inline-flex items-baseline font-display text-sm font-extrabold tracking-[0.06em] leading-none text-[#0C0B09]">
            {characters.map((char, index) =>
              char === ' ' ? (
                <span key={`space-${index}`} className="inline-block w-1.5">
                  &nbsp;
                </span>
              ) : (
                <span
                  key={`${char}-${index}`}
                  className="skillora-gs-letter"
                  style={{ '--i': index } as React.CSSProperties}
                >
                  {char}
                </span>
              )
            )}
          </span>

          {/* Decorative hand-drawn underline */}
          <svg
            className="mt-1 w-full h-[5px] overflow-visible"
            viewBox="0 0 112 6"
            fill="none"
            preserveAspectRatio="none"
          >
            <path
              d="M 1 4.2 Q 56 0.6 111 3.8"
              stroke="#0C0B09"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </span>
      </span>
    </button>
  );
}
