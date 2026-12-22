import React from "react";
import { cn } from "@/utils/cn";

function Skeleton({ className, ...props }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "animate-pulse rounded-sm bg-[var(--glass-bg-1)] border border-[var(--glass-border-subtle)]",
        className,
      )}
      {...props}
    />
  );
}

export { Skeleton };
