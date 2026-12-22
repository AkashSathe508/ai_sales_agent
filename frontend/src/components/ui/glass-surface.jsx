import React, { useCallback, useRef } from "react";
import { cn } from "@/utils/cn";

const LEVEL_CLASS = {
  1: "glass-1",
  2: "glass-2",
  3: "glass-3",
};

const GlassSurface = React.forwardRef(
  (
    {
      level = 2,
      interactive = false,
      cursorGlow = false,
      noise = true,
      as: Component = "div",
      className,
      onMouseMove,
      children,
      ...props
    },
    ref,
  ) => {
    const rafRef = useRef(null);

    const handleMouseMove = useCallback(
      (e) => {
        onMouseMove?.(e);
        if (!cursorGlow || typeof window === "undefined") return;
        const reducedMotion = window.matchMedia?.(
          "(prefers-reduced-motion: reduce)",
        )?.matches;
        if (reducedMotion || rafRef.current) return;

        const target = e.currentTarget;
        const clientX = e.clientX;
        const clientY = e.clientY;
        rafRef.current = window.requestAnimationFrame(() => {
          rafRef.current = null;
          if (!target) return;
          const rect = target.getBoundingClientRect();
          if (rect.width > 0 && rect.height > 0) {
            const x = ((clientX - rect.left) / rect.width) * 100;
            const y = ((clientY - rect.top) / rect.height) * 100;
            target.style.setProperty("--cursor-x", `${x.toFixed(1)}%`);
            target.style.setProperty("--cursor-y", `${y.toFixed(1)}%`);
          }
        });
      },
      [cursorGlow, onMouseMove],
    );

    return (
      <Component
        ref={ref}
        onMouseMove={cursorGlow ? handleMouseMove : onMouseMove}
        className={cn(
          LEVEL_CLASS[level] || "glass-2",
          noise && "glass-noise",
          interactive && "glass-interactive",
          cursorGlow && "glass-cursor-glow",
          className,
        )}
        {...props}
      >
        {children}
      </Component>
    );
  },
);
GlassSurface.displayName = "GlassSurface";

export { GlassSurface };
