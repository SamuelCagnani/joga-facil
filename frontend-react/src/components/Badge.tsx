import type { ReactNode } from 'react';
import type { MatchStatus, Role } from '../types';
import { roleLabel } from '../lib/format';
import { matchStatusLabel } from '../lib/format';
import { cn } from '../lib/cn';

export type BadgeTone =
  | 'emerald'
  | 'amber'
  | 'rose'
  | 'slate'
  | 'sky'
  | 'violet';

const tones: Record<BadgeTone, string> = {
  emerald: 'border-emerald-400/20 bg-emerald-500/10 text-emerald-300',
  amber: 'border-amber-400/20 bg-amber-500/10 text-amber-300',
  rose: 'border-rose-400/20 bg-rose-500/10 text-rose-300',
  slate: 'border-white/10 bg-white/5 text-slate-300',
  sky: 'border-sky-400/20 bg-sky-500/10 text-sky-300',
  violet: 'border-violet-400/20 bg-violet-500/10 text-violet-300',
};

interface BadgeProps {
  children: ReactNode;
  tone?: BadgeTone;
  className?: string;
  dot?: boolean;
}

export function Badge({
  children,
  tone = 'slate',
  className,
  dot = false,
}: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide',
        tones[tone],
        className,
      )}
    >
      {dot ? <span className="h-1.5 w-1.5 rounded-full bg-current" /> : null}
      {children}
    </span>
  );
}

const statusTones: Record<MatchStatus, BadgeTone> = {
  OPEN: 'emerald',
  FULL: 'amber',
  CANCELLED: 'rose',
};

export function MatchStatusBadge({ status }: { status: MatchStatus }) {
  const normalized = status in statusTones ? status : 'OPEN';
  return (
    <Badge tone={statusTones[normalized]} dot>
      {matchStatusLabel(normalized)}
    </Badge>
  );
}

const roleTones: Record<Role, BadgeTone> = {
  PLAYER: 'emerald',
  ORGANIZER: 'amber',
  OWNER: 'sky',
  ADMIN: 'violet',
};

export function RoleBadge({ role }: { role: Role }) {
  return <Badge tone={roleTones[role]}>{roleLabel(role)}</Badge>;
}
