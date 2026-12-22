import React, { useEffect, useRef, useState } from 'react';
import './AppBackground.css';

export type BackgroundVariant = 'vivid' | 'calm' | 'static';

export interface AppBackgroundProps {
  variant?: BackgroundVariant;
  showGrid?: boolean;
  contained?: boolean;
  className?: string;
}

export const ROUTE_BACKGROUND_VARIANTS: Array<{
  pattern: RegExp;
  variant: BackgroundVariant;
}> = [
  { pattern: /^\/(login|register)\/?$/i, variant: 'vivid' },
  {
    pattern: /^\/(workspace|knowledge|documents|proposals\/[^/]+|leads\/[^/]+)\/?$/i,
    variant: 'static',
  },
  { pattern: /^\/(|proposals|leads|reminders|settings|design-system)\/?$/i, variant: 'calm' },
];

export function resolveBackgroundVariant(pathname: string): BackgroundVariant {
  const path = String(pathname || '/');
  for (const entry of ROUTE_BACKGROUND_VARIANTS) {
    if (entry.pattern.test(path)) {
      return entry.variant;
    }
  }
  return 'calm';
}

function detectLowPowerDevice(): boolean {
  if (typeof window === 'undefined') return false;
  const isSmallViewport = window.matchMedia?.('(max-width: 768px)')?.matches ?? false;
  const cores = typeof navigator !== 'undefined' ? navigator.hardwareConcurrency : undefined;
  const mem = typeof navigator !== 'undefined' ? (navigator as { deviceMemory?: number }).deviceMemory : undefined;
  const lowCores = typeof cores === 'number' && cores > 0 && cores <= 4;
  const lowMem = typeof mem === 'number' && mem > 0 && mem <= 4;
  return Boolean(isSmallViewport || lowCores || lowMem);
}

function detectReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

const PARALLAX_FACTORS = [1.0, -0.75, 0.55, -0.45] as const;

const AppBackgroundComponent: React.FC<AppBackgroundProps> = ({
  variant = 'calm',
  showGrid,
  contained = false,
  className = '',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [isPaused, setIsPaused] = useState<boolean>(
    () => typeof document !== 'undefined' && document.visibilityState === 'hidden'
  );
  const [isLowPower, setIsLowPower] = useState<boolean>(() => detectLowPowerDevice());
  const [reducedMotion, setReducedMotion] = useState<boolean>(() => detectReducedMotion());

  useEffect(() => {
    const onVisibilityChange = () => {
      setIsPaused(document.visibilityState === 'hidden');
    };
    document.addEventListener('visibilitychange', onVisibilityChange);
    return () => {
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return undefined;
    const motionMql = window.matchMedia('(prefers-reduced-motion: reduce)');
    const viewportMql = window.matchMedia('(max-width: 768px)');

    const onMotionChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    const onViewportChange = () => setIsLowPower(detectLowPowerDevice());

    motionMql.addEventListener?.('change', onMotionChange);
    viewportMql.addEventListener?.('change', onViewportChange);
    return () => {
      motionMql.removeEventListener?.('change', onMotionChange);
      viewportMql.removeEventListener?.('change', onViewportChange);
    };
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || variant !== 'vivid' || reducedMotion || isLowPower || contained) {
      return undefined;
    }
    if (typeof window === 'undefined' || !window.matchMedia?.('(pointer: fine)')?.matches) {
      return undefined;
    }

    let rafId: number | null = null;
    const maxOffset = 20;

    const resetOffsets = () => {
      const wraps = el.querySelectorAll<HTMLElement>('.app-bg-blob-wrap');
      wraps.forEach((wrap) => {
        wrap.style.setProperty('--parallax-x', '0px');
        wrap.style.setProperty('--parallax-y', '0px');
      });
    };

    const onMouseMove = (event: MouseEvent) => {
      if (rafId !== null) return;
      const clientX = event.clientX;
      const clientY = event.clientY;
      rafId = window.requestAnimationFrame(() => {
        rafId = null;
        const vw = window.innerWidth || 1;
        const vh = window.innerHeight || 1;
        const nx = (clientX / vw - 0.5) * 2;
        const ny = (clientY / vh - 0.5) * 2;
        const wraps = el.querySelectorAll<HTMLElement>('.app-bg-blob-wrap');
        wraps.forEach((wrap, idx) => {
          const factor = PARALLAX_FACTORS[idx] ?? 0.5;
          wrap.style.setProperty('--parallax-x', `${(nx * maxOffset * factor).toFixed(1)}px`);
          wrap.style.setProperty('--parallax-y', `${(ny * maxOffset * factor).toFixed(1)}px`);
        });
      });
    };

    window.addEventListener('mousemove', onMouseMove, { passive: true });
    return () => {
      window.removeEventListener('mousemove', onMouseMove);
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
      resetOffsets();
    };
  }, [variant, reducedMotion, isLowPower, contained]);

  const effectiveGrid = showGrid ?? variant !== 'static';
  const showFourthBlob = !isLowPower && variant !== 'static';
  const showThirdBlob = !isLowPower;

  const classes = [
    'app-bg',
    `app-bg--${variant}`,
    contained ? 'app-bg--contained' : '',
    isPaused ? 'app-bg--paused' : '',
    isLowPower ? 'app-bg--lowpower' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div
      ref={containerRef}
      data-testid="app-background"
      data-variant={variant}
      data-reduced-motion={reducedMotion ? 'true' : 'false'}
      data-paused={isPaused ? 'true' : 'false'}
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
      {effectiveGrid && <div data-testid="app-background-grid" className="app-bg-layer app-bg-grid" />}
    </div>
  );
};

export const AppBackground = React.memo(AppBackgroundComponent);
AppBackground.displayName = 'AppBackground';

export default AppBackground;
