import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { cn } from '@/utils/cn';
import { Button } from './button';

export function Pagination({ page = 1, totalPages = 1, onPageChange, className }) {
  const safeTotal = Math.max(1, totalPages);
  const safePage = Math.max(1, Math.min(safeTotal, page));

  return (
    <nav
      aria-label="Pagination"
      className={cn('flex items-center justify-between gap-2 text-xs text-[var(--text-muted)]', className)}
    >
      <span>
        Page <strong className="text-[var(--text-primary)]">{safePage}</strong> of{' '}
        <strong className="text-[var(--text-primary)]">{safeTotal}</strong>
      </span>
      <div className="flex items-center gap-1.5">
        <Button
          size="xs"
          variant="outline"
          disabled={safePage <= 1}
          onClick={() => onPageChange?.(safePage - 1)}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
          Prev
        </Button>
        <Button
          size="xs"
          variant="outline"
          disabled={safePage >= safeTotal}
          onClick={() => onPageChange?.(safePage + 1)}
          aria-label="Next page"
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" />
        </Button>
      </div>
    </nav>
  );
}
