import React from 'react';

interface SkilloraNeoCardProps {
  headerTitle: string;
  headerMeta?: string;
  children: React.ReactNode;
}

export function SkilloraNeoCard({
  headerTitle,
  headerMeta,
  children,
}: SkilloraNeoCardProps) {
  return (
    <article className="skillora-neo-card" data-testid="skillora-neo-card">
      <div className="skillora-neo-head">
        <span className="truncate">{headerTitle}</span>
        {headerMeta && (
          <span className="font-mono tabular-nums text-[11px] font-bold opacity-85 shrink-0">
            {headerMeta}
          </span>
        )}
      </div>
      <div className="skillora-neo-content">{children}</div>
    </article>
  );
}
