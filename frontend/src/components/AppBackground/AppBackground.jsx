import React, { useEffect, useRef, useState } from "react";
import "./AppBackground.css";

export const ROUTE_BACKGROUND_VARIANTS = [
  { pattern: /^\/(login|register)\/?$/i, variant: "vivid" },
  {
    pattern:
      /^\/(workspace|knowledge|documents|proposals\/[^/]+|leads\/[^/]+)\/?$/i,
    variant: "static",
  },
  {
    pattern: /^\/(|proposals|leads|reminders|settings|team)\/?$/i,
    variant: "calm",
  },
];

export function resolveBackgroundVariant(pathname) {
  const path = String(pathname || "/");
  for (const entry of ROUTE_BACKGROUND_VARIANTS) {
    if (entry.pattern.test(path)) {
      return entry.variant;
    }
  }
  return "calm";
}

function detectLowPowerDevice() {
  if (typeof window === "undefined") return false;
  const isSmallViewport =
    window.matchMedia?.("(max-width: 768px)")?.matches ?? false;
  const cores =
    typeof navigator !== "undefined"
      ? navigator.hardwareConcurrency
      : undefined;
  const mem =
    typeof navigator !== "undefined" ? navigator.deviceMemory : undefined;
  const lowCores = typeof cores === "number" && cores > 0 && cores <= 4;
  const lowMem = typeof mem === "number" && mem > 0 && mem <= 4;
  return Boolean(isSmallViewport || lowCores || lowMem);
}

function detectReducedMotion() {
  if (typeof window === "undefined" || !window.matchMedia) return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

const PARALLAX_FACTORS = [1.0, -0.75, 0.55, -0.45];

const AppBackgroundComponent = ({
  variant = "calm",
  showGrid,
  contained = false,
  className = "",
}) => {
  const containerRef = useRef(null);
  const [isPaused, setIsPaused] = useState(
    () =>
      typeof document !== "undefined" && document.visibilityState === "hidden",
  );
  const [isLowPower, setIsLowPower] = useState(() => detectLowPowerDevice());
  const [reducedMotion, setReducedMotion] = useState(() =>
    detectReducedMotion(),
  );

  useEffect(() => {
    const onVisibilityChange = () => {
      setIsPaused(document.visibilityState === "hidden");
    };
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, []);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return undefined;
    const motionMql = window.matchMedia("(prefers-reduced-motion: reduce)");
    const viewportMql = window.matchMedia("(max-width: 768px)");

    const onMotionChange = (e) => setReducedMotion(e.matches);
    const onViewportChange = () => setIsLowPower(detectLowPowerDevice());

    motionMql.addEventListener?.("change", onMotionChange);
    viewportMql.addEventListener?.("change", onViewportChange);
    return () => {
      motionMql.removeEventListener?.("change", onMotionChange);
      viewportMql.removeEventListener?.("change", onViewportChange);
    };
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (
      !el ||
      variant !== "vivid" ||
      reducedMotion ||
      isLowPower ||
      contained
    ) {
      return undefined;
    }
    if (
      typeof window === "undefined" ||
      !window.matchMedia?.("(pointer: fine)")?.matches
    ) {
      return undefined;
    }

    let rafId = null;
    const maxOffset = 20;

    const resetOffsets = () => {
      const wraps = el.querySelectorAll(".app-bg-blob-wrap");
      wraps.forEach((wrap) => {
        wrap.style.setProperty("--parallax-x", "0px");
        wrap.style.setProperty("--parallax-y", "0px");
      });
    };

    const onMouseMove = (event) => {
      if (rafId !== null) return;
      const { clientX, clientY } = event;
      rafId = window.requestAnimationFrame(() => {
        rafId = null;
        const vw = window.innerWidth || 1;
        const vh = window.innerHeight || 1;
        const nx = (clientX / vw - 0.5) * 2;
        const ny = (clientY / vh - 0.5) * 2;
        const wraps = el.querySelectorAll(".app-bg-blob-wrap");
        wraps.forEach((wrap, idx) => {
          const factor = PARALLAX_FACTORS[idx] ?? 0.5;
          wrap.style.setProperty(
            "--parallax-x",
            `${(nx * maxOffset * factor).toFixed(1)}px`,
          );
          wrap.style.setProperty(
            "--parallax-y",
            `${(ny * maxOffset * factor).toFixed(1)}px`,
          );
        });
      });
    };

    window.addEventListener("mousemove", onMouseMove, { passive: true });
    return () => {
      window.removeEventListener("mousemove", onMouseMove);
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
      resetOffsets();
    };
  }, [variant, reducedMotion, isLowPower, contained]);

  const effectiveGrid = showGrid ?? variant !== "static";
  const showFourthBlob = !isLowPower && variant !== "static";
  const showThirdBlob = !isLowPower;

  const classes = [
    "app-bg",
    `app-bg--${variant}`,
    contained ? "app-bg--contained" : "",
    isPaused ? "app-bg--paused" : "",
    isLowPower ? "app-bg--lowpower" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div
      ref={containerRef}
      data-testid="app-background"
      data-variant={variant}
      data-reduced-motion={reducedMotion ? "true" : "false"}
      data-paused={isPaused ? "true" : "false"}
      aria-hidden="true"
      className={classes}
    >
      <div className="app-bg-layer app-bg-flat-fallback" />

      <div className="app-bg-layer app-bg-blobs">
        <div className="app-bg-blob-wrap app-bg-blob-wrap--1">
          <div className="app-bg-blob app-bg-blob--primary" />
        </div>
        <div className="app-bg-blob-wrap app-bg-blob-wrap--2">
          <div className="app-bg-blob app-bg-blob--secondary" />
        </div>
        {showThirdBlob && (
          <div className="app-bg-blob-wrap app-bg-blob-wrap--3">
            <div className="app-bg-blob app-bg-blob--accent" />
          </div>
        )}
        {showFourthBlob && (
          <div className="app-bg-blob-wrap app-bg-blob-wrap--4">
            <div className="app-bg-blob app-bg-blob--optional" />
          </div>
        )}
      </div>

      <div className="app-bg-layer app-bg-noise" />
      {effectiveGrid && (
        <div
          data-testid="app-background-grid"
          className="app-bg-layer app-bg-grid"
        />
      )}
    </div>
  );
};

export const AppBackground = React.memo(AppBackgroundComponent);
AppBackground.displayName = "AppBackground";

export default AppBackground;
