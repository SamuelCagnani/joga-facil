import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CalendarDays, RefreshCw } from 'lucide-react';
import type { MatchDetail } from '../types';
import { matchesApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { matchTimestamp } from '../lib/format';
import { useAuth } from '../contexts/AuthContext';
import { Badge } from '../components/Badge';
import { Button, buttonClasses } from '../components/Button';
import { MatchCard } from '../components/MatchCard';
import { PageHeader } from '../components/PageHeader';
import {
  CardGridSkeleton,
  EmptyState,
  ErrorState,
} from '../components/States';

export function MyMatchesPage() {
  const { user } = useAuth();
  const userId = user?.id;

  const { data, loading, error, refetch } = useApiQuery(
    async () => {
      if (!userId) {
        return { upcoming: [], past: [], failed: 0 };
      }

      const matches = await matchesApi.list();
      const results = await Promise.all(
        matches.map(async (match) => {
          try {
            const detail = await matchesApi.get(match.id);
            return { detail };
          } catch (detailError) {
            return { error: detailError };
          }
        }),
      );

      const details: MatchDetail[] = [];
      let failed = 0;
      let firstError: unknown = null;

      results.forEach((result) => {
        if ('detail' in result && result.detail) {
          details.push(result.detail);
        } else {
          failed += 1;
          if (!firstError && 'error' in result) {
            firstError = result.error;
          }
        }
      });

      if (matches.length > 0 && details.length === 0 && firstError) {
        throw firstError;
      }

      const mine = details.filter(
        (detail) =>
          detail.match.organizer_id === userId ||
          detail.participants.some(
            (participant) => participant.user_id === userId,
          ),
      );

      const now = Date.now();
      const upcoming = mine
        .filter((detail) => matchTimestamp(detail.match) >= now)
        .sort(
          (a, b) => matchTimestamp(a.match) - matchTimestamp(b.match),
        );
      const past = mine
        .filter((detail) => matchTimestamp(detail.match) < now)
        .sort(
          (a, b) => matchTimestamp(b.match) - matchTimestamp(a.match),
        );

      return { upcoming, past, failed };
    },
    [userId],
    { enabled: Boolean(userId) },
  );

  const tagFor = useMemo(() => {
    return (detail: MatchDetail) =>
      detail.match.organizer_id === userId ? (
        <Badge tone="violet">Organizando</Badge>
      ) : (
        <Badge tone="emerald">Participando</Badge>
      );
  }, [userId]);

  if (!user) {
    return null;
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Sua agenda"
        title="Minhas partidas"
        description="Acompanhe as partidas que você organiza ou das quais participa, com data, horário e status de vagas."
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={refetch}
            disabled={loading}
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Atualizar
          </Button>
        }
      />

      {loading ? (
        <div className="mt-8">
          <CardGridSkeleton count={3} />
        </div>
      ) : error ? (
        <div className="mt-8">
          <ErrorState error={error} onRetry={refetch} />
        </div>
      ) : data && data.upcoming.length + data.past.length > 0 ? (
        <div className="mt-8 space-y-12">
          {data.failed > 0 ? (
            <div className="flex items-start gap-3 rounded-2xl border border-amber-400/20 bg-amber-500/10 px-4 py-3.5 text-sm text-amber-200">
              <AlertTriangle
                className="mt-0.5 h-4 w-4 shrink-0"
                aria-hidden="true"
              />
              <p>
                {data.failed}{' '}
                {data.failed === 1
                  ? 'partida não pôde ser carregada'
                  : 'partidas não puderam ser carregadas'}
                . Tente atualizar novamente em instantes.
              </p>
            </div>
          ) : null}

          <section>
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
                  Próximas
                </p>
                <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
                  Partidas que vêm aí
                </h2>
              </div>
              <span className="text-sm text-slate-500">
                {data.upcoming.length}{' '}
                {data.upcoming.length === 1 ? 'partida' : 'partidas'}
              </span>
            </div>

            {data.upcoming.length > 0 ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {data.upcoming.map((detail) => (
                  <MatchCard
                    key={detail.match.id}
                    match={detail.match}
                    tag={tagFor(detail)}
                  />
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<CalendarDays className="h-6 w-6" aria-hidden="true" />}
                title="Nenhuma partida futura"
                description="Entre em uma partida aberta ou organize o próximo jogo."
                action={
                  <Link
                    to="/partidas?open=1"
                    className={buttonClasses('secondary', 'sm')}
                  >
                    Ver partidas abertas
                  </Link>
                }
                className="py-10"
              />
            )}
          </section>

          {data.past.length > 0 ? (
            <section>
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500">
                    Histórico
                  </p>
                  <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
                    Partidas anteriores
                  </h2>
                </div>
                <span className="text-sm text-slate-500">
                  {data.past.length}{' '}
                  {data.past.length === 1 ? 'partida' : 'partidas'}
                </span>
              </div>
              <div className="grid gap-4 opacity-80 sm:grid-cols-2 lg:grid-cols-3">
                {data.past.map((detail) => (
                  <MatchCard
                    key={detail.match.id}
                    match={detail.match}
                    tag={tagFor(detail)}
                  />
                ))}
              </div>
            </section>
          ) : null}
        </div>
      ) : (
        <div className="mt-8">
          <EmptyState
            icon={<CalendarDays className="h-6 w-6" aria-hidden="true" />}
            title="Você ainda não tem partidas"
            description="Explore partidas abertas e garanta sua vaga no próximo jogo."
            action={
              <Link
                to="/partidas?open=1"
                className={buttonClasses('primary', 'md')}
              >
                Encontrar partidas
              </Link>
            }
          />
        </div>
      )}
    </div>
  );
}
