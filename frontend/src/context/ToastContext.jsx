import React, { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

const ToastContext = createContext({ addToast: () => {} });

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (message, variant = "success", action = null) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, message, variant, action }]);
      setTimeout(() => removeToast(id), 4500);
    },
    [removeToast],
  );

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-[var(--z-toast)] flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0"
      >
        {toasts.map((t) => {
          const isError = t.variant === "error";
          const isInfo = t.variant === "info";
          return (
            <div
              key={t.id}
              role="status"
              style={{
                borderColor: isError
                  ? "var(--color-danger-border)"
                  : isInfo
                    ? "var(--color-info-border)"
                    : "var(--color-success-border)",
              }}
              className="glass-3 pointer-events-auto flex items-center justify-between gap-3 rounded-md border px-4 py-3 text-xs font-medium text-[var(--text-primary)] shadow-glass-lg"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                {isError ? (
                  <AlertCircle className="h-4 w-4 shrink-0 text-[var(--color-danger)]" />
                ) : isInfo ? (
                  <Info className="h-4 w-4 shrink-0 text-[var(--color-info)]" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--color-success)]" />
                )}
                <span className="truncate">{t.message}</span>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                {t.action && (
                  <button
                    type="button"
                    onClick={() => {
                      t.action.onClick?.();
                      removeToast(t.id);
                    }}
                    className="rounded px-2 py-0.5 text-[11px] font-semibold text-[var(--brand-primary)] hover:bg-[var(--brand-soft)]"
                  >
                    {t.action.label}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => removeToast(t.id)}
                  aria-label="Dismiss notification"
                  className="rounded p-0.5 text-[var(--text-muted)] hover:bg-[var(--brand-soft)] hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
