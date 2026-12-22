import React from "react";
import { cva } from "class-variance-authority";
import { cn } from "@/utils/cn";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-pill border px-2.5 py-0.5 text-xs font-medium leading-none transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-[var(--brand-soft)] text-[var(--brand-primary)]",
        secondary:
          "border-[var(--glass-border-subtle)] bg-[var(--glass-bg-2)] text-[var(--text-secondary)]",
        destructive:
          "border-[var(--color-danger-border)] bg-[var(--color-danger-soft)] text-[var(--color-danger)]",
        outline:
          "border-[var(--glass-border-subtle)] bg-transparent text-[var(--text-secondary)]",
        success:
          "border-[var(--color-success-border)] bg-[var(--color-success-soft)] text-[var(--color-success)]",
        warning:
          "border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] text-[var(--color-warning)]",
        info: "border-[var(--color-info-border)] bg-[var(--color-info-soft)] text-[var(--color-info)]",
        purple:
          "border-transparent bg-[var(--brand-soft)] text-[var(--brand-primary)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

const DOT_COLOR = {
  success: "bg-[var(--color-success)]",
  warning: "bg-[var(--color-warning)]",
  destructive: "bg-[var(--color-danger)]",
  info: "bg-[var(--color-info)]",
  secondary: "bg-[var(--text-muted)]",
  default: "bg-[var(--brand-primary)]",
  purple: "bg-[var(--brand-primary)]",
  outline: "bg-[var(--text-muted)]",
};

function Badge({
  className,
  variant = "default",
  children,
  icon: Icon,
  dot,
  ...props
}) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props}>
      {dot && (
        <span
          className={cn(
            "h-1.5 w-1.5 rounded-full",
            DOT_COLOR[variant] || DOT_COLOR.default,
          )}
          aria-hidden="true"
        />
      )}
      {Icon && <Icon className="h-3 w-3" aria-hidden="true" />}
      {children}
    </div>
  );
}

export { Badge, badgeVariants };
