import { useId } from 'react';
import { useSkillora } from '../context/SkilloraContext';

interface ThemeToggleProps {
  showLabel?: boolean;
}

export function ThemeToggle({ showLabel = false }: ThemeToggleProps) {
  const { theme, toggleTheme } = useSkillora();
  const isLight = theme === 'light';
  const inputId = useId();
  const actionLabel = isLight ? 'Switch to dark mode' : 'Switch to light mode';

  return (
    <div className="inline-flex items-center gap-2.5 shrink-0">
      <label
        htmlFor={inputId}
        className="skillora-theme-switch"
        title={actionLabel}
      >
        <input
          id={inputId}
          type="checkbox"
          role="switch"
          checked={isLight}
          onChange={toggleTheme}
          aria-label={actionLabel}
          aria-checked={isLight}
        />
        <span className="skillora-theme-slider" aria-hidden="true" />
      </label>
      {showLabel && (
        <span className="text-xs font-medium text-[#5C5549] dark:text-[#B5AEA1] whitespace-nowrap">
          {isLight ? 'Light' : 'Dark'}
        </span>
      )}
    </div>
  );
}
