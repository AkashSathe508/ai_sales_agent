import React from "react";
import { cva } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { cn } from "@/utils/cn";

const buttonVariants = cva(
  [
    "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-md text-sm font-medium",
    "transition-all duration-fast ease-standard select-none cursor-pointer",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
    "active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50",
  ].join(" "),
  {
    variants: {
      variant: {
        default:
          "bg-[var(--brand-primary)] text-[var(--text-inverse)] shadow-glass-sm hover:bg-[var(--brand-primary-hover)] active:bg-[var(--brand-primary-active)] border border-[var(--glass-border)]",
        primary:
          "bg-[var(--brand-primary)] text-[var(--text-inverse)] shadow-glass-sm hover:bg-[var(--brand-primary-hover)] active:bg-[var(--brand-primary-active)] border border-[var(--glass-border)]",
        destructive:
          "bg-[var(--color-danger)] text-[var(--text-inverse)] shadow-glass-sm hover:brightness-110 border border-[var(--glass-border)]",
        danger:
          "bg-[var(--color-danger)] text-[var(--text-inverse)] shadow-glass-sm hover:brightness-110 border border-[var(--glass-border)]",
        outline:
          "glass-2 text-[var(--text-primary)] hover:bg-[var(--glass-bg-3)]",
        secondary:
          "glass-1 text-[var(--text-primary)] hover:bg-[var(--glass-bg-2)]",
        ghost:
          "text-[var(--text-secondary)] hover:bg-[var(--brand-soft)] hover:text-[var(--text-primary)]",
        link: "text-[var(--brand-primary)] underline-offset-4 hover:underline",
        glow: "bg-[var(--brand-primary)] text-[var(--text-inverse)] shadow-[0_0_18px_var(--brand-glow)] hover:bg-[var(--brand-primary-hover)] border border-[var(--glass-border)]",
      },
      size: {
        default: "h-9 px-4 py-2",
        xs: "h-8 rounded-sm px-2.5 text-xs",
        sm: "h-8 rounded-sm px-3 text-sm",
        lg: "h-10 rounded-md px-6 text-base",
        icon: "h-9 w-9",
        iconSm: "h-8 w-8",
        iconXs: "h-7 w-7",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

const Button = React.forwardRef(
  (
    {
      className,
      variant,
      size,
      loading = false,
      disabled,
      children,
      type = "button",
      ...props
    },
    ref,
  ) => {
    return (
      <button
        ref={ref}
        type={type}
        disabled={Boolean(disabled || loading)}
        aria-busy={loading || undefined}
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      >
        {loading && (
          <Loader2
            className="h-3.5 w-3.5 animate-spin shrink-0"
            aria-hidden="true"
          />
        )}
        {children}
      </button>
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
