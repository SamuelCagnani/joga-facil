import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { CalendarDays, RefreshCw } from 'lucide-react';
import type { Match } from '../types';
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
        return { upcoming: [], past: [] };
      }

      const matches = await matchesApi.mine();
      const now = Date.now();

      const upcoming = matches
        .filter((match) => matchTimestamp(match) >= now)
        .sort((a, b) => matchTimestamp(a) - matchTimestamp(b));
      const past = matches
        .filter((match) => matchTimestamp(match) < now)
        .sort((a, b) => matchTimestamp(b) - matchTimestamp(a));

      return { upcoming, past };
    },
    [userId],
    { enabled: Boolean(userId) },
  );

  const tagFor = useMemo(() => {
    return (match: Match) =>
      match.organizer_id === userId ? (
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
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {data.upcoming.map((match) => (
                  <MatchCard
                    key={match.id}
                    match={match}
                    tag={tagFor(match)}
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
              <div className="grid grid-cols-1 gap-4 opacity-80 sm:grid-cols-2 lg:grid-cols-3">
                {data.past.map((match) => (
                  <MatchCard
                    key={match.id}
                    match={match}
                    tag={tagFor(match)}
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
