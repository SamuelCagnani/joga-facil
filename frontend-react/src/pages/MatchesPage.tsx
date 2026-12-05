import { useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CalendarDays, X } from 'lucide-react';
import { matchesApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { formatLongDate, matchTimestamp } from '../lib/format';
import { Button, buttonClasses } from '../components/Button';
import { Input, Switch } from '../components/Field';
import { MatchCard } from '../components/MatchCard';
import { PageHeader } from '../components/PageHeader';
import {
  CardGridSkeleton,
  EmptyState,
  ErrorState,
} from '../components/States';

export function MatchesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const date = searchParams.get('date') ?? '';
  const openOnly = searchParams.get('open') === '1';

  const { data, loading, error, refetch } = useApiQuery(
    () =>
      matchesApi.list({
        date: date || undefined,
        open: openOnly ? true : undefined,
      }),
    [date, openOnly],
  );

  const matches = useMemo(() => {
    const now = Date.now();
    return [...(data ?? [])].sort((a, b) => {
      const aPast = matchTimestamp(a) < now;
      const bPast = matchTimestamp(b) < now;
      if (aPast !== bPast) {
        return aPast ? 1 : -1;
      }
      return aPast
        ? matchTimestamp(b) - matchTimestamp(a)
        : matchTimestamp(a) - matchTimestamp(b);
    });
  }, [data]);

  const updateFilters = (nextDate: string, nextOpen: boolean) => {
    const params = new URLSearchParams();
    if (nextDate) {
      params.set('date', nextDate);
    }
    if (nextOpen) {
      params.set('open', '1');
    }
    setSearchParams(params, { replace: true });
  };

  const hasFilters = Boolean(date || openOnly);

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Partidas"
        title="Encontre seu próximo time"
        description="Veja partidas abertas, filtre por data e garanta sua vaga. Partidas lotadas ou canceladas também ficam visíveis para consulta."
        actions={
          <span className="inline-flex items-center gap-2 rounded-xl border border-emerald-400/15 bg-emerald-500/5 px-4 py-2.5 text-sm text-emerald-200">
            <CalendarDays className="h-4 w-4" aria-hidden="true" />
            {loading
              ? 'Buscando partidas...'
              : `${matches.length} ${
                  matches.length === 1 ? 'partida' : 'partidas'
                }`}
          </span>
        }
      />

      <div className="card mt-8 p-4 sm:p-5">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
            <div>
              <label htmlFor="match-date" className="label-base">
                Data
              </label>
              <Input
                id="match-date"
                type="date"
                value={date}
                onChange={(event) =>
                  updateFilters(event.target.value, openOnly)
                }
                className="w-auto"
              />
            </div>
            <div className="pb-2">
              <Switch
                checked={openOnly}
                onChange={(checked) => updateFilters(date, checked)}
                label="Somente abertas"
                description="Ocultar partidas lotadas ou canceladas"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {date ? (
              <span className="text-xs text-slate-500">
                Filtrando por {formatLongDate(date)}
              </span>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              onClick={() => setSearchParams({}, { replace: true })}
              disabled={!hasFilters}
            >
              <X className="h-4 w-4" aria-hidden="true" />
              Limpar filtros
            </Button>
          </div>
        </div>
      </div>

      <div className="mt-8">
        {loading ? (
          <CardGridSkeleton count={6} />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : matches.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {matches.map((match) => (
              <MatchCard key={match.id} match={match} />
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<CalendarDays className="h-6 w-6" aria-hidden="true" />}
            title={
              hasFilters
                ? 'Nenhuma partida para esses filtros'
                : 'Nenhuma partida cadastrada'
            }
            description={
              hasFilters
                ? 'Tente outra data ou remova o filtro de partidas abertas.'
                : 'Assim que organizadores criarem partidas, elas aparecerão aqui.'
            }
            action={
              hasFilters ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setSearchParams({}, { replace: true })}
                >
                  Limpar filtros
                </Button>
              ) : (
                <Link
                  to="/quadras"
                  className={buttonClasses('secondary', 'sm')}
                >
                  Explorar quadras
                </Link>
              )
            }
          />
        )}
      </div>
    </div>
  );
}
