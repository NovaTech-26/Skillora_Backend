import { TARGET_ROLES, type TargetRole } from '../types/skillora';

interface JobTitleBannerProps {
  onSelectRole?: (role: TargetRole) => void;
  activeRole?: TargetRole;
}

export function JobTitleBanner({ onSelectRole, activeRole }: JobTitleBannerProps) {
  const renderRoleItems = (duplicate: boolean) => (
    <div
      className="flex items-center shrink-0"
      aria-hidden={duplicate ? 'true' : undefined}
    >
      {TARGET_ROLES.map((role) => {
        const isActive = activeRole === role;
        return (
          <div
            key={`${duplicate ? 'dup-' : ''}${role}`}
            className="inline-flex items-center shrink-0"
          >
            {onSelectRole ? (
              <button
                type="button"
                tabIndex={duplicate ? -1 : 0}
                onClick={() => onSelectRole(role)}
                className={`px-6 md:px-9 py-2.5 font-display text-sm md:text-[15px] font-semibold tracking-tight transition-colors duration-150 whitespace-nowrap cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D99B0E] dark:focus-visible:ring-[#F5B82E] rounded-md ${
                  isActive
                    ? 'text-[#8C5E00] dark:text-[#F5B82E]'
                    : 'text-[#171512] dark:text-[#F7F4ED] hover:text-[#8C5E00] dark:hover:text-[#F5B82E]'
                }`}
              >
                {role}
              </button>
            ) : (
              <span className="px-6 md:px-9 py-2.5 font-display text-sm md:text-[15px] font-semibold tracking-tight text-[#171512] dark:text-[#F7F4ED] whitespace-nowrap">
                {role}
              </span>
            )}
            <span
              className="inline-block h-1.5 w-1.5 rotate-45 bg-[#D99B0E] dark:bg-[#F5B82E]/85 shrink-0"
              aria-hidden="true"
            />
          </div>
        );
      })}
    </div>
  );

  return (
    <section
      aria-label="Supported target career roles"
      data-testid="job-title-banner"
      className="relative w-full overflow-hidden border-y border-[#E4DDD0] dark:border-[#29241D] bg-[#F3EFE6]/90 dark:bg-[#13110E] py-3.5"
    >
      {/* Subtle golden hairline highlight along top edge */}
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#D99B0E]/45 dark:via-[#F5B82E]/40 to-transparent"
        aria-hidden="true"
      />

      {/* Smooth left/right fade masks matching canvas */}
      <div
        className="pointer-events-none absolute inset-y-0 left-0 z-10 w-12 sm:w-24 bg-gradient-to-r from-[#F3EFE6] dark:from-[#13110E] to-transparent"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute inset-y-0 right-0 z-10 w-12 sm:w-24 bg-gradient-to-l from-[#F3EFE6] dark:from-[#13110E] to-transparent"
        aria-hidden="true"
      />

      {/* Marquee track — smoothly pauses on hover/focus and stops cleanly under prefers-reduced-motion */}
      <div className="skillora-marquee-group relative flex items-center">
        <div className="skillora-marquee-track motion-reduce:flex-wrap motion-reduce:justify-center motion-reduce:w-full">
          {renderRoleItems(false)}
          <div className="motion-reduce:hidden flex items-center shrink-0">
            {renderRoleItems(true)}
          </div>
        </div>
      </div>
    </section>
  );
}
