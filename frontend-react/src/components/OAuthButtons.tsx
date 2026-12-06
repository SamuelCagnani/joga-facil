import { useEffect, useState } from 'react';
import type { RegisterRole } from '../types';
import { authApi } from '../lib/services';
import { buttonClasses } from './Button';

function GoogleIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      className="h-5 w-5"
      aria-hidden="true"
      focusable="false"
    >
      <path
        fill="#4285F4"
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      />
      <path
        fill="#34A853"
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      />
      <path
        fill="#FBBC05"
        d="M5.84 14.09A6.6 6.6 0 0 1 5.49 12c0-.73.13-1.43.35-2.09V7.07H2.18A11 11 0 0 0 1 12c0 1.78.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      />
      <path
        fill="#EA4335"
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      />
    </svg>
  );
}

interface OAuthButtonsProps {
  label: string;
  role?: RegisterRole;
}

export function OAuthButtons({
  label,
  role = 'PLAYER',
}: OAuthButtonsProps) {
  const [enabled, setEnabled] = useState(false);

  useEffect(() => {
    let cancelado = false;

    authApi
      .oauthConfig()
      .then((config) => {
        if (!cancelado) {
          setEnabled(Boolean(config.google));
        }
      })
      .catch(() => {
        if (!cancelado) {
          setEnabled(false);
        }
      });

    return () => {
      cancelado = true;
    };
  }, []);

  if (!enabled) {
    return null;
  }

  return (
    <div className="mb-6 space-y-4">
      <a
        href={authApi.googleStartUrl(role)}
        className={buttonClasses('outline', 'lg', 'w-full')}
        data-testid="google-oauth-button"
      >
        <GoogleIcon />
        {label}
      </a>

      <div className="flex items-center gap-3" aria-hidden="true">
        <span className="h-px flex-1 bg-white/10" />
        <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
          ou use seu e-mail
        </span>
        <span className="h-px flex-1 bg-white/10" />
      </div>
    </div>
  );
}
