import React, { useEffect, useRef } from 'react';
import { X } from 'lucide-react';

interface AutoResizeTextareaProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  placeholder?: string;
  align?: 'left' | 'center';
  minRows?: number;
  clearLabel?: string;
  ariaLabel?: string;
  testId?: string;
  className?: string;
  onFocusElement?: (el: HTMLTextAreaElement) => void;
  onKeyDownCell?: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
}

export function AutoResizeTextarea({
  value,
  onChange,
  disabled = false,
  placeholder = '',
  align = 'center',
  minRows = 1,
  clearLabel = 'Clear cell',
  ariaLabel,
  testId,
  className = '',
  onFocusElement,
  onKeyDownCell,
}: AutoResizeTextareaProps) {
  const ref = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    const minHeight = minRows * 16 + 4;
    el.style.height = `${Math.max(minHeight, el.scrollHeight)}px`;
  }, [value, minRows]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    onKeyDownCell?.(e);
    if (e.defaultPrevented) return;
    if (e.key === 'Escape') {
      e.currentTarget.blur();
    }
  };

  return (
    <div className="relative group w-full h-full flex items-center">
      <textarea
        ref={ref}
        rows={minRows}
        value={value}
        disabled={disabled}
        placeholder={placeholder}
        aria-label={ariaLabel}
        data-testid={testId}
        onFocus={(e) => onFocusElement?.(e.currentTarget)}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={handleKeyDown}
        className={`register-textarea ${align === 'left' ? 'text-left' : 'text-center'} ${
          !disabled && value ? 'pr-4' : ''
        } ${className}`}
      />
      {!disabled && value.length > 0 && (
        <button
          type="button"
          tabIndex={-1}
          title={clearLabel}
          aria-label={clearLabel}
          onClick={() => onChange('')}
          className="register-clear-btn opacity-0 group-hover:opacity-100 focus:opacity-100 absolute right-0.5 top-0.5 p-0.5 rounded bg-white/90 text-slate-600 hover:text-red-700 hover:bg-red-50 transition-opacity cursor-pointer"
        >
          <X className="w-2.5 h-2.5" />
        </button>
      )}
    </div>
  );
}
