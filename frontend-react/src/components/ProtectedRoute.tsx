import type { ReactElement } from 'react';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { ArrowLeft, ShieldAlert } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { ROLE_LABELS } from '../lib/constants';
import type { Role } from '../types';
import { buttonClasses } from './Button';
import { LoadingState } from './States';

interface ProtectedRouteProps {
  children: ReactElement;
  roles?: Role[];
}

export function ProtectedRoute({ children, roles }: ProtectedRouteProps) {
  const { user, status } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div className="container-page py-20">
        <LoadingState label="Verificando sua sessão..." />
      </div>
    );
  }

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    );
  }

  if (roles && !roles.includes(user.role)) {
    const allowed = roles.map((role) => ROLE_LABELS[role]).join(' ou ');

    return (
      <div className="container-page flex min-h-[60vh] items-center justify-center py-16">
        <div className="card w-full max-w-lg p-8 text-center">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-rose-400/20 bg-rose-500/10 text-rose-300">
            <ShieldAlert className="h-7 w-7" aria-hidden="true" />
          </span>
          <h1 className="mt-5 text-2xl font-bold tracking-tight text-white">
            Acesso restrito
          </h1>
          <p className="mt-2 text-sm leading-6 text-slate-400">
            Esta área está disponível apenas para {allowed.toLowerCase()}. Sua
            conta atual é <strong className="text-slate-200">{ROLE_LABELS[user.role]}</strong>.
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Link to="/" className={buttonClasses('primary', 'md')}>
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Voltar ao início
            </Link>
            <Link to="/minhas-partidas" className={buttonClasses('outline', 'md')}>
              Minhas partidas
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return children;
}
