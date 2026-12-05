import type { ReactNode } from 'react';
import {
  AlertTriangle,
  Inbox,
  Loader2,
  RotateCcw,
  ShieldAlert,
  WifiOff,
} from 'lucide-react';
import { ApiError, getErrorMessage, isNetworkError } from '../lib/api';
import { cn } from '../lib/cn';
import { Button } from './Button';

export function Spinner({ className }: { className?: string }) {
  return (
    <Loader2
      className={cn('h-5 w-5 animate-spin text-emerald-400', className)}
      aria-hidden="true"
    />
  );
}

export function LoadingState({
  label = 'Carregando...',
  className,
}: {
  label?: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center gap-3 px-6 py-16 text-center',
        className,
      )}
      role="status"
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-emerald-400/15 bg-emerald-500/10">
        <Spinner className="h-6 w-6" />
      </span>
      <p className="text-sm text-slate-400">{label}</p>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        'animate-pulse rounded-xl bg-emerald-500/10',
        className,
      )}
      aria-hidden="true"
    />
  );
}

export function CardGridSkeleton({ count = 6 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="card space-y-4 p-5">
          <div className="flex items-center justify-between">
            <Skeleton className="h-11 w-11 rounded-xl" />
            <Skeleton className="h-6 w-20 rounded-full" />
          </div>
          <div className="space-y-2">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-5 w-3/4" />
            <Skeleton className="h-3 w-full" />
          </div>
          <div className="flex items-center justify-between border-t border-white/5 pt-4">
            <Skeleton className="h-5 w-24" />
            <Skeleton className="h-4 w-20" />
          </div>
        </div>
      ))}
    </div>
  );
}

interface ErrorStateProps {
  error: unknown;
  onRetry?: () => void;
  className?: string;
}

export function ErrorState({ error, onRetry, className }: ErrorStateProps) {
  const offline = isNetworkError(error);
  const forbidden = error instanceof ApiError && error.status === 403;
  const notFound = error instanceof ApiError && error.status === 404;
  const Icon = offline ? WifiOff : forbidden ? ShieldAlert : AlertTriangle;

  const title = offline
    ? 'Não conseguimos falar com a API'
    : forbidden
      ? 'Acesso restrito'
      : notFound
        ? 'Conteúdo não encontrado'
        : 'Não foi possível carregar';

  const description = offline
    ? 'Verifique sua conexão ou se os serviços do JogaFácil estão no ar. Você pode tentar novamente em instantes.'
    : getErrorMessage(error);

  return (
    <div
      className={cn(
        'card flex flex-col items-center justify-center gap-4 px-6 py-12 text-center',
        className,
      )}
      role="alert"
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-rose-400/20 bg-rose-500/10 text-rose-300">
        <Icon className="h-6 w-6" aria-hidden="true" />
      </span>
      <div className="max-w-md space-y-1.5">
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        <p className="text-sm leading-6 text-slate-400">{description}</p>
      </div>
      {onRetry ? (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RotateCcw className="h-4 w-4" aria-hidden="true" />
          Tentar novamente
        </Button>
      ) : null}
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description?: string;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  title,
  description,
  icon,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center gap-4 rounded-2xl border border-dashed border-white/10 bg-white/[0.02] px-6 py-14 text-center',
        className,
      )}
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
        {icon ?? <Inbox className="h-6 w-6" aria-hidden="true" />}
      </span>
      <div className="max-w-md space-y-1.5">
        <h2 className="text-base font-semibold text-white">{title}</h2>
        {description ? (
          <p className="text-sm leading-6 text-slate-400">{description}</p>
        ) : null}
      </div>
      {action}
    </div>
  );
}

export function InlineError({ message }: { message: string | null }) {
  if (!message) {
    return null;
  }
  return (
    <div
      className="flex items-start gap-2.5 rounded-xl border border-rose-400/20 bg-rose-500/10 px-3.5 py-3 text-sm text-rose-200"
      role="alert"
    >
      <AlertTriangle
        className="mt-0.5 h-4 w-4 shrink-0"
        aria-hidden="true"
      />
      <span>{message}</span>
    </div>
  );
}
