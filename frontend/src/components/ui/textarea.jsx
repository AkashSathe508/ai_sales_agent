import React from "react";
import { cn } from "@/utils/cn";
import { baseInputClasses, errorInputClasses } from "./input";

const Textarea = React.forwardRef(
  ({ className, error, rows = 3, ...props }, ref) => (
    <textarea
      ref={ref}
      rows={rows}
      aria-invalid={Boolean(error) || undefined}
      className={cn(
        baseInputClasses,
        "h-auto min-h-[80px] py-2",
        error && errorInputClasses,
        className,
      )}
      {...props}
    />
  ),
);
Textarea.displayName = "Textarea";

export { Textarea };
