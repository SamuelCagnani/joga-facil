import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BarChart3,
  CalendarDays,
  CheckCircle2,
  LayoutGrid,
  Lock,
  RefreshCw,
} from 'lucide-react';
import type { Court } from '../../types';
import { courtsApi, matchesApi } from '../../lib/services';
import { useApiQuery } from '../../hooks/useApiQuery';
import {
  formatCurrency,
  formatDate,
  formatLongDate,
  todayISO,
} from '../../lib/format';
import { Button } from '../../components/Button';
import { MatchStatusBadge } from '../../components/Badge';
import { Input, Select } from '../../components/Field';
import {
  EmptyState,
  ErrorState,
  Skeleton,
} from '../../components/States';

export function OccupancySection({ courts }: { courts: Court[] }) {
  const [courtId, setCourtId] = useState(courts[0]?.id ?? '');
  const [date, setDate] = useState(todayISO());

  useEffect(() => {
    if (!courtId && courts[0]) {
      setCourtId(courts[0].id);
    } else if (courtId && !courts.some((court) => court.id === courtId)) {
      setCourtId(courts[0]?.id ?? '');
    }
  }, [courts, courtId]);

  const { data, loading, error, refetch } = useApiQuery(
    async () => {
      const [availability, matches] = await Promise.all([
        courtsApi.getAvailability(courtId, date),
        matchesApi.list({ court_id: courtId, date }),
      ]);
      return { availability, matches };
    },
    [courtId, date],
    { enabled: Boolean(courtId) },
  );

  const slots = data?.availability.slots ?? [];
  const matches = data?.matches ?? [];

  const matchesById = useMemo(
    () => new Map(matches.map((match) => [match.id, match])),
    [matches],
  );

  const occupied = slots.filter((slot) => !slot.available).length;
  const free = slots.length - occupied;
  const occupancyRate = slots.length
    ? Math.round((occupied / slots.length) * 100)
    : 0;

  if (courts.length === 0) {
    return (
      <EmptyState
        icon={<BarChart3 className="h-6 w-6" aria-hidden="true" />}
        title="Cadastre uma quadra primeiro"
        description="A ocupação é calculada por quadra e data. Crie uma quadra na aba Quadras para acompanhar a agenda."
      />
    );
  }

  return (
    <section>
      <div className="mb-5">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
          Ocupação
        </p>
        <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
          Agenda do dia
        </h2>
        <p className="mt-1.5 text-sm text-slate-400">
          Veja quantos slots já estão reservados, quais estão livres e as
          partidas que ocupam a quadra.
        </p>
      </div>

      <div className="card mb-6 p-4 sm:p-5">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[1.2fr_180px_auto] lg:items-end">
          <div>
            <label htmlFor="occupancy-court" className="label-base">
              Quadra
            </label>
            <Select
              id="occupancy-court"
              value={courtId}
              onChange={(event) => setCourtId(event.target.value)}
            >
              {courts.map((court) => (
                <option key={court.id} value={court.id}>
                  {court.name} · {court.establishment_name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label htmlFor="occupancy-date" className="label-base">
              Data
            </label>
            <Input
              id="occupancy-date"
              type="date"
              value={date}
              onChange={(event) => {
                if (event.target.value) {
                  setDate(event.target.value);
                }
              }}
            />
          </div>
          <Button
            variant="outline"
            onClick={refetch}
            disabled={loading}
            className="sm:col-span-2 lg:col-span-1"
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Atualizar
          </Button>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {formatLongDate(date)}
        </p>
      </div>

      {error ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : loading && !data ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-28 rounded-2xl" />
            ))}
          </div>
          <Skeleton className="h-44 rounded-2xl" />
          <Skeleton className="h-64 rounded-2xl" />
        </div>
      ) : (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                <LayoutGrid className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Slots do dia
              </p>
              <p className="mt-1 text-2xl font-bold text-white">{slots.length}</p>
            </div>

            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-rose-400/15 bg-rose-500/10 text-rose-300">
                <Lock className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Reservados
              </p>
              <p className="mt-1 text-2xl font-bold text-white">{occupied}</p>
            </div>

            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Livres
              </p>
              <p className="mt-1 text-2xl font-bold text-white">{free}</p>
            </div>

            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-amber-400/15 bg-amber-500/10 text-amber-300">
                <BarChart3 className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Ocupação
              </p>
              <p className="mt-1 text-2xl font-bold text-white">
                {occupancyRate}%
              </p>
            </div>
          </div>

          <div className="card p-5">
            <div className="flex items-center justify-between gap-3 text-sm">
              <p className="font-semibold text-white">
                Ocupação de {formatDate(date)}
              </p>
              <p className="text-xs text-slate-500">
                {occupied} de {slots.length}{' '}
                {slots.length === 1 ? 'slot' : 'slots'} reservados
              </p>
            </div>
            <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-white/5">
              <div
                className={`h-full rounded-full transition-all ${
                  occupancyRate >= 100
                    ? 'bg-rose-400'
                    : occupancyRate >= 70
                      ? 'bg-amber-400'
                      : 'bg-emerald-400'
                }`}
                style={{ width: `${occupancyRate}%` }}
              />
            </div>
          </div>

          <div className="card p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold text-white">
                  Horários da quadra
                </h3>
                <p className="mt-0.5 text-xs text-slate-500">
                  Clique em um horário reservado para abrir a partida.
                </p>
              </div>
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
                {formatLongDate(date)}
              </span>
            </div>

            {slots.length > 0 ? (
              <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {slots.map((slot) => {
                  const match = slot.match_id
                    ? matchesById.get(slot.match_id)
                    : undefined;

                  const content = (
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-slate-100">
                          {slot.start} – {slot.end}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {slot.available
                            ? 'Livre para reserva'
                            : match
                              ? match.title
                              : 'Horário reservado'}
                        </p>
                      </div>
                      <span
                        className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border ${
                          slot.available
                            ? 'border-emerald-400/20 bg-emerald-500/10 text-emerald-300'
                            : 'border-rose-400/20 bg-rose-500/10 text-rose-300'
                        }`}
                      >
                        {slot.available ? (
                          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        ) : (
                          <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                      </span>
                    </div>
                  );

                  const className = `rounded-xl border px-3.5 py-3 transition ${
                    slot.available
                      ? 'border-emerald-400/15 bg-emerald-500/5'
                      : 'border-rose-400/15 bg-rose-500/5'
                  }`;

                  return slot.match_id ? (
                    <Link
                      key={`${slot.start}-${slot.end}`}
                      to={`/partidas/${slot.match_id}`}
                      className={`${className} hover:border-rose-400/30 hover:bg-rose-500/10`}
                    >
                      {content}
                    </Link>
                  ) : (
                    <div key={`${slot.start}-${slot.end}`} className={className}>
                      {content}
                    </div>
                  );
                })}
              </div>
            ) : (
              <EmptyState
                icon={<CalendarDays className="h-6 w-6" aria-hidden="true" />}
                title="Sem slots para esta data"
                description="Confira se a quadra tem grade semanal para este dia ou escolha outra data."
                className="mt-4 py-8"
              />
            )}
          </div>

          {matches.length > 0 ? (
            <div className="card p-5">
              <h3 className="text-lg font-semibold text-white">
                Partidas do dia
              </h3>
              <ul className="mt-4 divide-y divide-white/5">
                {matches.map((match) => (
                  <li key={match.id}>
                    <Link
                      to={`/partidas/${match.id}`}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 transition hover:text-emerald-300"
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-100">
                          {match.title}
                        </p>
                        <p className="mt-0.5 text-xs text-slate-500">
                          {match.start_time} – {match.end_time} ·{' '}
                          {match.participants_count}/{match.max_players}{' '}
                          jogadores
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="text-sm font-semibold text-emerald-300">
                          {formatCurrency(match.price_per_player)}
                        </span>
                        <MatchStatusBadge status={match.status} />
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}
