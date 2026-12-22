import React from 'react';
import { AlertCircle, CheckCircle2, Info, AlertTriangle } from 'lucide-react';
import { cn } from '@/utils/cn';

const VARIANT_MAP = {
  info: {
    container:
      'border-[var(--color-info-border)] bg-[var(--color-info-soft)] text-[var(--text-primary)]',
    iconClass: 'text-[var(--color-info)]',
    Icon: Info,
  },
  success: {
    container:
      'border-[var(--color-success-border)] bg-[var(--color-success-soft)] text-[var(--text-primary)]',
    iconClass: 'text-[var(--color-success)]',
    Icon: CheckCircle2,
  },
  warning: {
    container:
      'border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] text-[var(--text-primary)]',
    iconClass: 'text-[var(--color-warning)]',
    Icon: AlertTriangle,
  },
  danger: {
    container:
      'border-[var(--color-danger-border)] bg-[var(--color-danger-soft)] text-[var(--text-primary)]',
    iconClass: 'text-[var(--color-danger)]',
    Icon: AlertCircle,
  },
};

function Alert({
  variant = 'info',
  title,
  children,
  action,
  className,
  role = 'status',
  ...props
}) {
  const cfg = VARIANT_MAP[variant] || VARIANT_MAP.info;
  const Icon = cfg.Icon;
  return (
    <div
      role={variant === 'danger' ? 'alert' : role}
      className={cn(
        'glass-2 flex items-start justify-between gap-3 rounded-md border p-4 text-xs',
        cfg.container,
        className
      )}
      {...props}
    >
      <div className="flex items-start gap-2.5 min-w-0">
        <Icon className={cn('h-4 w-4 shrink-0 mt-0.5', cfg.iconClass)} aria-hidden="true" />
        <div className="space-y-1">
          {title && <div className="font-semibold text-[var(--text-primary)]">{title}</div>}
          <div className="text-[var(--text-secondary)]">{children}</div>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export { Alert };
