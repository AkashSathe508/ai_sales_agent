import React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/utils/cn";
import { baseInputClasses, errorInputClasses } from "./input";

const Select = React.forwardRef(
  ({ className, children, error, ...props }, ref) => (
    <div className="relative flex items-center w-full">
      <select
        ref={ref}
        aria-invalid={Boolean(error) || undefined}
        className={cn(
          baseInputClasses,
          "appearance-none pr-8 cursor-pointer",
          error && errorInputClasses,
          className,
        )}
        {...props}
      >
        {children}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-2.5 h-4 w-4 text-[var(--text-muted)]"
        aria-hidden="true"
      />
    </div>
  ),
);
Select.displayName = "Select";

export { Select };
