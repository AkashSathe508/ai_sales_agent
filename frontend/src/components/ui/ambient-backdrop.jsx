import React from 'react';
import { cn } from '@/utils/cn';

/**
 * Fixed GPU-friendly mesh gradient backdrop providing subtle ambient color
 * behind Liquid Glass surfaces. Disabled automatically under reduced-motion.
 */
export function AmbientBackdrop({ className }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        'pointer-events-none fixed inset-0 overflow-hidden select-none',
        className
      )}
      style={{ zIndex: 'var(--z-backdrop)' }}
    >
      <div
        className="ambient-blob absolute -top-28 -left-24 h-[34rem] w-[34rem] rounded-full blur-3xl opacity-75"
        style={{ background: 'radial-gradient(circle, var(--mesh-blob-1), transparent 70%)' }}
      />
      <div
        className="ambient-blob absolute top-1/3 -right-24 h-[30rem] w-[30rem] rounded-full blur-3xl opacity-70"
        style={{
          background: 'radial-gradient(circle, var(--mesh-blob-2), transparent 70%)',
          animationDelay: '-8s',
        }}
      />
      <div
        className="ambient-blob absolute -bottom-32 left-1/3 h-[28rem] w-[28rem] rounded-full blur-3xl opacity-60"
        style={{
          background: 'radial-gradient(circle, var(--mesh-blob-3), transparent 70%)',
          animationDelay: '-16s',
        }}
      />
    </div>
  );
}

export default AmbientBackdrop;
