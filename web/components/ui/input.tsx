import * as React from 'react';
import { cn } from '@/lib/utils';

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => {
    return (
      <input
        ref={ref}
        className={cn(
          'h-11 w-full rounded-full border border-gray-300 bg-gray-50 px-4 text-sm text-gray-900 placeholder:text-gray-400 outline-none transition focus:border-mku-blue/40 focus:ring-2 focus:ring-mku-blue/20',
          className,
        )}
        {...props}
      />
    );
  },
);

Input.displayName = 'Input';
