interface BrandLogoProps {
  onClick?: () => void;
  size?: 'sm' | 'md';
}

export function BrandLogo({ onClick, size = 'md' }: BrandLogoProps) {
  const markSize = size === 'sm' ? 'h-7 w-7' : 'h-8 w-8';
  const textSize = size === 'sm' ? 'text-base' : 'text-lg';

  const content = (
    <span className="inline-flex items-center gap-2.5 whitespace-nowrap shrink-0">
      <span
        className={`${markSize} inline-flex items-center justify-center rounded-lg bg-[#F5B82E] text-[#0C0B09] shrink-0`}
        aria-hidden="true"
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none">
          <path
            d="M12 3L20 7.5V16.5L12 21L4 16.5V7.5L12 3Z"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinejoin="round"
          />
          <path
            d="M9.2 14.4L11.3 11.4L14.8 9.6L12.7 12.6L9.2 14.4Z"
            fill="currentColor"
          />
        </svg>
      </span>
      <span
        className={`font-display ${textSize} font-bold tracking-tight text-[#171512] dark:text-[#F7F4ED]`}
      >
        Skillora
      </span>
    </span>
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="inline-flex items-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-[#F5B82E] rounded-lg cursor-pointer"
        aria-label="Skillora home"
      >
        {content}
      </button>
    );
  }

  return content;
}
