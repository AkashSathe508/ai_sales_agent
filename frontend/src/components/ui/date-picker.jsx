import React from 'react';
import { Calendar } from 'lucide-react';
import { cn } from '@/utils/cn';
import { baseInputClasses, errorInputClasses } from './input';

const DatePicker = React.forwardRef(
  ({ className, type = 'date', error, ...props }, ref) => (
    <div className="relative flex items-center w-full">
      <Calendar
        className="pointer-events-none absolute left-3 h-4 w-4 text-[var(--text-muted)]"
        aria-hidden="true"
      />
      <input
        ref={ref}
        type={type}
        aria-invalid={Boolean(error) || undefined}
        className={cn(baseInputClasses, 'pl-9', error && errorInputClasses, className)}
        {...props}
      />
    </div>
  )
);
DatePicker.displayName = 'DatePicker';

export { DatePicker };
