import React from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/utils/cn";

function Progress({ value = 0, max = 100, label, className }) {
  const pct = Math.max(
    0,
    Math.min(100, (Number(value) / Math.max(1, Number(max))) * 100),
  );
  return (
    <div className={cn("w-full space-y-1", className)}>
      {label && (
        <div className="flex justify-between text-xs text-[var(--text-muted)]">
          <span>{label}</span>
          <span className="tabular-nums">{Math.round(pct)}%</span>
        </div>
      )}
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={Math.round(value)}
        className="h-2 w-full overflow-hidden rounded-pill bg-[var(--glass-bg-1)] border border-[var(--glass-border-subtle)]"
      >
        <div
          className="h-full rounded-pill bg-[var(--brand-primary)] transition-all duration-slow ease-standard"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function Spinner({ size = "default", className, label = "Loading" }) {
  const sizeClass =
    {
      sm: "h-3.5 w-3.5",
      default: "h-5 w-5",
      lg: "h-7 w-7",
    }[size] || "h-5 w-5";

  return (
    <span
      role="status"
      aria-label={label}
      className={cn("inline-flex items-center justify-center", className)}
    >
      <Loader2
        className={cn("animate-spin text-[var(--brand-primary)]", sizeClass)}
        aria-hidden="true"
      />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export { Progress, Spinner };
