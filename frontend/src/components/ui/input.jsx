import React from "react";
import { cn } from "@/utils/cn";

const baseInputClasses =
  "flex h-9 w-full rounded-sm border border-[var(--glass-border-subtle)] bg-[var(--glass-bg-3)] px-3 py-1.5 text-sm text-[var(--text-primary)] shadow-glass-sm transition-all duration-fast ease-standard placeholder:text-[var(--text-muted)] focus-visible:outline-none focus-visible:border-[var(--brand-primary)] focus-visible:ring-2 focus-visible:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-50";

const errorInputClasses =
  "border-[var(--color-danger)] focus-visible:border-[var(--color-danger)] focus-visible:ring-[var(--color-danger)]/25";

const Input = React.forwardRef(
  ({ className, type, icon: Icon, error, ...props }, ref) => {
    if (Icon) {
      return (
        <div className="relative flex items-center w-full">
          <Icon className="absolute left-3 h-4 w-4 text-[var(--text-muted)] pointer-events-none" />
          <input
            type={type}
            aria-invalid={Boolean(error) || undefined}
            className={cn(
              baseInputClasses,
              "pl-9",
              error && errorInputClasses,
              className,
            )}
            ref={ref}
            {...props}
          />
        </div>
      );
    }

    return (
      <input
        type={type}
        aria-invalid={Boolean(error) || undefined}
        className={cn(baseInputClasses, error && errorInputClasses, className)}
        ref={ref}
        {...props}
      />
    );
  },
);
Input.displayName = "Input";

export { Input, baseInputClasses, errorInputClasses };
