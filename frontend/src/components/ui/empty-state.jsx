import React from "react";
import { Inbox } from "lucide-react";
import { cn } from "@/utils/cn";
import { GlassSurface } from "./glass-surface";

export function EmptyState({
  icon: Icon = Inbox,
  title = "Nothing here yet",
  description,
  action,
  className,
}) {
  return (
    <GlassSurface
      level={2}
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border-dashed p-8 text-center",
        className,
      )}
    >
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-[var(--brand-soft)] text-[var(--brand-primary)]">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <h4 className="text-base font-semibold text-[var(--text-primary)]">
        {title}
      </h4>
      {description && (
        <p className="mt-1.5 max-w-sm text-sm text-[var(--text-muted)]">
          {description}
        </p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </GlassSurface>
  );
}
