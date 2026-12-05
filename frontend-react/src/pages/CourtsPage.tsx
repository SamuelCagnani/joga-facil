import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { MapPin, Search, SlidersHorizontal, X } from 'lucide-react';
import type { Court } from '../types';
import { courtsApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { sportLabel } from '../lib/format';
import { Button } from '../components/Button';
import { CourtCard } from '../components/CourtCard';
import { Input, Select } from '../components/Field';
import { PageHeader } from '../components/PageHeader';
import {
  CardGridSkeleton,
  EmptyState,
  ErrorState,
} from '../components/States';

function matchesCourt(court: Court, query: string, sport: string) {
  const normalizedQuery = query.trim().toLocaleLowerCase('pt-BR');
  const normalizedSport = sport.trim().toLocaleLowerCase('pt-BR');

  const matchesSport =
    !normalizedSport ||
    court.sport.toLocaleLowerCase('pt-BR') === normalizedSport;

  if (!matchesSport) {
    return false;
  }

  if (!normalizedQuery) {
    return true;
  }

  const haystack = [
    court.name,
    court.establishment_name,
    court.address,
    court.sport,
  ]
    .join(' ')
    .toLocaleLowerCase('pt-BR');

  return haystack.includes(normalizedQuery);
}

export function CourtsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [search, setSearch] = useState(searchParams.get('q') ?? '');
  const [sport, setSport] = useState(searchParams.get('sport') ?? '');

  const paramString = searchParams.toString();

  useEffect(() => {
    const params = new URLSearchParams(paramString);
    setSearch(params.get('q') ?? '');
    setSport(params.get('sport') ?? '');
  }, [paramString]);

  const { data, loading, error, refetch } = useApiQuery(
    () => courtsApi.list(),
    [],
  );

  const sports = useMemo(() => {
    const unique = new Set(
      (data ?? []).map((court) => court.sport).filter(Boolean),
    );
    return Array.from(unique).sort((a, b) =>
      a.localeCompare(b, 'pt-BR', { sensitivity: 'base' }),
    );
  }, [data]);

  const sportOptions =
    sport && !sports.includes(sport) ? [sport, ...sports] : sports;

  const filteredCourts = useMemo(
    () =>
      (data ?? []).filter((court) => matchesCourt(court, search, sport)),
    [data, search, sport],
  );

  const hasFilters = Boolean(search.trim() || sport);

  const updateSport = (value: string) => {
    setSport(value);
    const params = new URLSearchParams();
    if (search.trim()) {
      params.set('q', search.trim());
    }
    if (value) {
      params.set('sport', value);
    }
    setSearchParams(params, { replace: true });
  };

  const clearFilters = () => {
    setSearch('');
    setSport('');
    setSearchParams({}, { replace: true });
  };

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Quadras"
        title="Encontre o espaço certo para jogar"
        description="Explore quadras por esporte, endereço e estabelecimento. Abra a quadra para conferir a grade de horários e as partidas abertas."
        actions={
          <span className="inline-flex items-center gap-2 rounded-xl border border-emerald-400/15 bg-emerald-500/5 px-4 py-2.5 text-sm text-emerald-200">
            <MapPin className="h-4 w-4" aria-hidden="true" />
            {loading
              ? 'Buscando quadras...'
              : `${filteredCourts.length} ${
                  filteredCourts.length === 1
                    ? 'quadra encontrada'
                    : 'quadras encontradas'
                }`}
          </span>
        }
      />

      <div className="card mt-8 p-4 sm:p-5">
        <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr_auto] lg:items-end">
          <div>
            <label htmlFor="court-search" className="label-base">
              Buscar
            </label>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500"
                aria-hidden="true"
              />
              <Input
                id="court-search"
                placeholder="Nome da quadra, estabelecimento ou endereço"
                className="pl-10"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </div>
          </div>

          <div>
            <label htmlFor="sport-filter" className="label-base">
              Esporte
            </label>
            <Select
              id="sport-filter"
              value={sport}
              onChange={(event) => updateSport(event.target.value)}
            >
              <option value="">Todos os esportes</option>
              {sportOptions.map((item) => (
                <option key={item} value={item}>
                  {sportLabel(item)}
                </option>
              ))}
            </Select>
          </div>

          <Button
            variant="outline"
            onClick={clearFilters}
            disabled={!hasFilters}
            className="lg:mb-0"
          >
            <X className="h-4 w-4" aria-hidden="true" />
            Limpar filtros
          </Button>
        </div>

        {hasFilters ? (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
            Filtrando por:
            {search.trim() ? (
              <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-slate-300">
                “{search.trim()}”
              </span>
            ) : null}
            {sport ? (
              <span className="rounded-full border border-emerald-400/15 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
                {sportLabel(sport)}
              </span>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="mt-8">
        {loading ? (
          <CardGridSkeleton count={6} />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : filteredCourts.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {filteredCourts.map((court) => (
              <CourtCard key={court.id} court={court} />
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<Search className="h-6 w-6" aria-hidden="true" />}
            title={
              data && data.length > 0
                ? 'Nenhuma quadra para esses filtros'
                : 'Nenhuma quadra cadastrada ainda'
            }
            description={
              data && data.length > 0
                ? 'Tente outro esporte ou ajuste o texto da busca para encontrar mais opções.'
                : 'Quando estabelecimentos cadastrarem quadras, elas aparecerão aqui.'
            }
            action={
              data && data.length > 0 ? (
                <Button variant="secondary" size="sm" onClick={clearFilters}>
                  Limpar filtros
                </Button>
              ) : undefined
            }
          />
        )}
      </div>
    </div>
  );
}
