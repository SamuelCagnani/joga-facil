import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CalendarDays,
  Clock3,
  MapPin,
  Users,
} from 'lucide-react';
import type { Match } from '../types';
import { cn } from '../lib/cn';
import { formatCurrency, formatDate } from '../lib/format';
import { MatchStatusBadge } from './Badge';

interface MatchCardProps {
  match: Match;
  tag?: ReactNode;
}

export function MatchCard({ match, tag }: MatchCardProps) {
  const status = match.status ?? 'OPEN';
  const used = Math.max(0, match.participants_count ?? 0);
  const max = Math.max(1, match.max_players || 1);
  const percent = Math.min(100, Math.round((used / max) * 100));
  const price =
    Number(match.price_per_player) > 0
      ? formatCurrency(match.price_per_player)
      : 'Grátis';
  const cancelled = status === 'CANCELLED';

  return (
    <Link
      to={`/partidas/${match.id}`}
      className={cn(
        'card card-hover group flex h-full flex-col p-5',
        cancelled && 'opacity-70',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {tag}
          <MatchStatusBadge status={status} />
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] font-semibold text-slate-300">
          <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
          {formatDate(match.date)}
        </span>
      </div>

      <div className="mt-4 flex-1">
        <h3 className="line-clamp-2 text-lg font-semibold leading-snug text-white transition group-hover:text-emerald-200">
          {match.title}
        </h3>
        <p className="mt-1.5 flex items-center gap-1.5 text-sm text-slate-400">
          <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="truncate">
            {match.court_name}
            {match.establishment_name
              ? ` · ${match.establishment_name}`
              : ''}
          </span>
        </p>

        <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
          <div className="panel flex items-center gap-2 px-3 py-2.5">
            <Clock3
              className="h-4 w-4 shrink-0 text-emerald-400"
              aria-hidden="true"
            />
            <span className="truncate text-slate-300">
              {match.start_time} – {match.end_time}
            </span>
          </div>
          <div className="panel flex items-center gap-2 px-3 py-2.5">
            <Users
              className="h-4 w-4 shrink-0 text-emerald-400"
              aria-hidden="true"
            />
            <span className="truncate text-slate-300">
              {used}/{max}
            </span>
          </div>
        </div>

        <div className="mt-4">
          <div className="h-1.5 overflow-hidden rounded-full bg-white/5">
            <div
              className={cn(
                'h-full rounded-full transition-all',
                percent >= 100 ? 'bg-amber-400' : 'bg-emerald-400',
              )}
              style={{ width: `${percent}%` }}
            />
          </div>
          <p className="mt-1.5 text-[11px] text-slate-500">
            {percent >= 100
              ? 'Sem vagas disponíveis'
              : `${max - used} ${max - used === 1 ? 'vaga disponível' : 'vagas disponíveis'}`}
          </p>
        </div>
      </div>

      <div className="mt-5 flex items-center justify-between gap-3 border-t border-white/5 pt-4">
        <div>
          <p className="text-base font-semibold text-emerald-300">{price}</p>
          <p className="text-[11px] text-slate-500">por jogador</p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400 transition group-hover:text-emerald-300">
          Ver partida
          <ArrowUpRight
            className="h-4 w-4 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
            aria-hidden="true"
          />
        </span>
      </div>
    </Link>
  );
}
