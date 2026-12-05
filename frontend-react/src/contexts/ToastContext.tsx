import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { ReactNode } from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';
import { cn } from '../lib/cn';

type ToastType = 'success' | 'error' | 'info';

interface ToastItem {
  id: number;
  type: ToastType;
  message: string;
}

interface ToastContextValue {
  success: (message: string) => void;
  error: (message: string) => void;
  info: (message: string) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

const icons = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
};

const tones = {
  success: 'border-emerald-400/30 text-emerald-100',
  error: 'border-rose-400/30 text-rose-100',
  info: 'border-sky-400/30 text-sky-100',
};

const iconTones = {
  success: 'text-emerald-400',
  error: 'text-rose-400',
  info: 'text-sky-400',
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(0);
  const timers = useRef<number[]>([]);

  useEffect(() => {
    return () => {
      timers.current.forEach((timer) => window.clearTimeout(timer));
    };
  }, []);

  const push = useCallback((message: string, type: ToastType) => {
    const id = ++nextId.current;
    setToasts((previous) => [...previous, { id, type, message }]);
    const timer = window.setTimeout(() => {
      setToasts((previous) => previous.filter((toast) => toast.id !== id));
    }, 5200);
    timers.current.push(timer);
  }, []);

  const value = useMemo<ToastContextValue>(
    () => ({
      success: (message) => push(message, 'success'),
      error: (message) => push(message, 'error'),
      info: (message) => push(message, 'info'),
    }),
    [push],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 top-4 z-[80] flex flex-col items-end gap-2 px-4 sm:inset-x-auto sm:right-4"
      >
        {toasts.map((toast) => {
          const Icon = icons[toast.type];
          return (
            <div
              key={toast.id}
              role={toast.type === 'error' ? 'alert' : 'status'}
              className={cn(
                'toast-enter pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-2xl border bg-night-900/95 px-4 py-3 shadow-2xl shadow-black/40 backdrop-blur',
                tones[toast.type],
              )}
            >
              <Icon
                className={cn('mt-0.5 h-5 w-5 shrink-0', iconTones[toast.type])}
                aria-hidden="true"
              />
              <p className="flex-1 text-sm leading-6 text-slate-100">
                {toast.message}
              </p>
              <button
                type="button"
                onClick={() =>
                  setToasts((previous) =>
                    previous.filter((item) => item.id !== toast.id),
                  )
                }
                className="rounded-lg p-1 text-slate-400 transition hover:bg-white/5 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50"
                aria-label="Fechar aviso"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast precisa ser usado dentro de ToastProvider');
  }
  return context;
}
