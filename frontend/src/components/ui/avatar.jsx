import React from "react";
import { cn } from "@/utils/cn";

const SIZE_CLASSES = {
  sm: "h-7 w-7 text-xs",
  default: "h-8 w-8 text-xs",
  md: "h-9 w-9 text-sm",
  lg: "h-11 w-11 text-base",
};

const STATUS_STYLE = {
  online: { backgroundColor: "var(--color-success)" },
  busy: { backgroundColor: "var(--color-warning)" },
  offline: { backgroundColor: "var(--text-muted)" },
};

function Avatar({ name, src, size = "default", className, status }) {
  const initials = name
    ? name
        .split(" ")
        .map((n) => n[0])
        .slice(0, 2)
        .join("")
        .toUpperCase()
    : "AI";

  return (
    <div className="relative inline-block">
      <div
        className={cn(
          "flex shrink-0 items-center justify-center rounded-full font-medium select-none overflow-hidden",
          "bg-[var(--brand-soft)] text-[var(--brand-primary)] border border-[var(--glass-border)]",
          SIZE_CLASSES[size] || SIZE_CLASSES.default,
          className,
        )}
      >
        {src ? (
          <img
            src={src}
            alt={name || "Avatar"}
            className="h-full w-full object-cover"
          />
        ) : (
          <span>{initials}</span>
        )}
      </div>
      {status && (
        <span
          aria-label={`Status: ${status}`}
          style={STATUS_STYLE[status] || STATUS_STYLE.offline}
          className={cn(
            "absolute bottom-0 right-0 block rounded-full ring-2 ring-[var(--surface-canvas)]",
            size === "sm" ? "h-2 w-2" : "h-2.5 w-2.5",
          )}
        />
      )}
    </div>
  );
}

export { Avatar };
