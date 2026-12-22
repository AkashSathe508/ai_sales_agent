import React from 'react';
import { cn } from '@/utils/cn';

export function Divider({ orientation = 'horizontal', label, className }) {
  if (orientation === 'vertical') {
    return (
      <div
        role="separator"
        aria-orientation="vertical"
        className={cn('h-full w-px bg-[var(--glass-border-subtle)]', className)}
      />
    );
  }
  if (label) {
    return (
      <div role="separator" className={cn('flex items-center gap-3 text-xs text-[var(--text-muted)]', className)}>
        <span className="h-px flex-1 bg-[var(--glass-border-subtle)]" />
        <span>{label}</span>
        <span className="h-px flex-1 bg-[var(--glass-border-subtle)]" />
      </div>
    );
  }
  return (
    <hr
      role="separator"
      className={cn('h-px w-full border-0 bg-[var(--glass-border-subtle)]', className)}
    />
  );
}
