import { Link } from 'react-router-dom';
import { ArrowUpRight, Goal, MapPin } from 'lucide-react';
import type { Court } from '../types';
import { formatCurrency, sportLabel } from '../lib/format';
import { Badge } from './Badge';

export function CourtCard({ court }: { court: Court }) {
  return (
    <Link
      to={`/quadras/${court.id}`}
      className="card card-hover group flex h-full flex-col p-5"
    >
      <div className="flex items-start justify-between gap-3">
        <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
          <Goal className="h-5 w-5" aria-hidden="true" />
        </span>
        <Badge tone="emerald">{sportLabel(court.sport)}</Badge>
      </div>

      <div className="mt-4 flex-1">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-emerald-400/80">
          {court.establishment_name}
        </p>
        <h3 className="mt-1 text-lg font-semibold text-white transition group-hover:text-emerald-200">
          {court.name}
        </h3>
        <p className="mt-2 flex items-start gap-1.5 text-sm leading-6 text-slate-400">
          <MapPin
            className="mt-1 h-3.5 w-3.5 shrink-0"
            aria-hidden="true"
          />
          <span className="line-clamp-2">{court.address}</span>
        </p>
      </div>

      <div className="mt-5 flex items-center justify-between gap-3 border-t border-white/5 pt-4">
        <div>
          <span className="text-lg font-semibold text-emerald-300">
            {formatCurrency(court.price_per_hour)}
          </span>
          <span className="ml-1 text-xs text-slate-500">/hora</span>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400 transition group-hover:text-emerald-300">
          Ver horários
          <ArrowUpRight
            className="h-4 w-4 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
            aria-hidden="true"
          />
        </span>
      </div>
    </Link>
  );
}
