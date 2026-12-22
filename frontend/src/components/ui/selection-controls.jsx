import React from "react";
import { Check } from "lucide-react";
import { cn } from "@/utils/cn";

const Checkbox = React.forwardRef(
  ({ className, checked, onChange, disabled, label, id, ...props }, ref) => (
    <label
      htmlFor={id}
      className={cn(
        "inline-flex items-center gap-2 text-sm text-[var(--text-primary)] select-none",
        disabled ? "cursor-not-allowed opacity-50" : "cursor-pointer",
        className,
      )}
    >
      <span className="relative flex h-4 w-4 shrink-0 items-center justify-center">
        <input
          ref={ref}
          id={id}
          type="checkbox"
          checked={Boolean(checked)}
          disabled={disabled}
          onChange={(e) => onChange?.(e)}
          className="peer sr-only"
          {...props}
        />
        <span
          aria-hidden="true"
          className={cn(
            "flex h-4 w-4 items-center justify-center rounded-[4px] border transition-all duration-fast",
            "border-[var(--glass-border-subtle)] bg-[var(--glass-bg-3)]",
            "peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-1",
            "peer-checked:border-[var(--brand-primary)] peer-checked:bg-[var(--brand-primary)] peer-checked:text-[var(--text-inverse)]",
          )}
        >
          {checked && <Check className="h-3 w-3 stroke-[2.5]" />}
        </span>
      </span>
      {label && <span>{label}</span>}
    </label>
  ),
);
Checkbox.displayName = "Checkbox";

const Radio = React.forwardRef(
  ({ className, checked, onChange, disabled, label, id, ...props }, ref) => (
    <label
      htmlFor={id}
      className={cn(
        "inline-flex items-center gap-2 text-sm text-[var(--text-primary)] select-none",
        disabled ? "cursor-not-allowed opacity-50" : "cursor-pointer",
        className,
      )}
    >
      <span className="relative flex h-4 w-4 shrink-0 items-center justify-center">
        <input
          ref={ref}
          id={id}
          type="radio"
          checked={Boolean(checked)}
          disabled={disabled}
          onChange={(e) => onChange?.(e)}
          className="peer sr-only"
          {...props}
        />
        <span
          aria-hidden="true"
          className={cn(
            "flex h-4 w-4 items-center justify-center rounded-full border transition-all duration-fast",
            "border-[var(--glass-border-subtle)] bg-[var(--glass-bg-3)]",
            "peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-1",
            "peer-checked:border-[var(--brand-primary)]",
          )}
        >
          {checked && (
            <span className="h-2 w-2 rounded-full bg-[var(--brand-primary)]" />
          )}
        </span>
      </span>
      {label && <span>{label}</span>}
    </label>
  ),
);
Radio.displayName = "Radio";

const Switch = React.forwardRef(
  (
    {
      className,
      checked = false,
      onCheckedChange,
      disabled = false,
      label,
      id,
      ...props
    },
    ref,
  ) => (
    <div className={cn("inline-flex items-center gap-2.5", className)}>
      <button
        ref={ref}
        id={id}
        type="button"
        role="switch"
        aria-checked={Boolean(checked)}
        disabled={disabled}
        onClick={() => !disabled && onCheckedChange?.(!checked)}
        className={cn(
          "relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-pill border transition-colors duration-base ease-standard",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50",
          checked
            ? "border-[var(--brand-primary)] bg-[var(--brand-primary)]"
            : "border-[var(--glass-border-subtle)] bg-[var(--glass-bg-1)]",
        )}
        {...props}
      >
        <span
          aria-hidden="true"
          className={cn(
            "pointer-events-none block h-3.5 w-3.5 rounded-full bg-[var(--text-inverse)] shadow-glass-sm transition-transform duration-base ease-standard",
            checked ? "translate-x-4" : "translate-x-0.5",
          )}
        />
      </button>
      {label && (
        <label
          htmlFor={id}
          className={cn(
            "text-sm text-[var(--text-primary)] select-none",
            disabled ? "opacity-50 cursor-not-allowed" : "cursor-pointer",
          )}
        >
          {label}
        </label>
      )}
    </div>
  ),
);
Switch.displayName = "Switch";

const Slider = React.forwardRef(
  (
    {
      className,
      min = 0,
      max = 100,
      step = 1,
      value,
      onChange,
      disabled,
      ...props
    },
    ref,
  ) => (
    <input
      ref={ref}
      type="range"
      min={min}
      max={max}
      step={step}
      value={value}
      disabled={disabled}
      onChange={onChange}
      className={cn(
        "h-1.5 w-full cursor-pointer appearance-none rounded-pill bg-[var(--glass-bg-1)] accent-[var(--brand-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...props}
    />
  ),
);
Slider.displayName = "Slider";

export { Checkbox, Radio, Switch, Slider };
