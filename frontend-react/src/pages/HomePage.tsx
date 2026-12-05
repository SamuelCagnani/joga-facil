import { useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CalendarDays,
  MapPin,
  Search,
  Sparkles,
  Trophy,
  Users,
} from 'lucide-react';
import { matchesApi, courtsApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import {
  isUpcomingMatch,
  matchTimestamp,
  sportLabel,
} from '../lib/format';
import { Badge } from '../components/Badge';
import { Button, buttonClasses } from '../components/Button';
import { CourtCard } from '../components/CourtCard';
import { Input, Select } from '../components/Field';
import { MatchCard } from '../components/MatchCard';
import {
  CardGridSkeleton,
  EmptyState,
  ErrorState,
  Skeleton,
} from '../components/States';

const steps = [
  {
    icon: Search,
    title: 'Encontre a quadra',
    description: 'Filtre por esporte e veja endereço, preço e horários livres.',
  },
  {
    icon: Users,
    title: 'Garanta sua vaga',
    description: 'Entre em uma partida aberta ou acompanhe os participantes.',
  },
  {
    icon: Trophy,
    title: 'Jogue',
    description: 'Combinado o horário, é só chegar na quadra e entrar em campo.',
  },
];

export function HomePage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [sport, setSport] = useState('');

  const { data, loading, error, refetch } = useApiQuery(async () => {
    const [courts, matches] = await Promise.all([
      courtsApi.list(),
      matchesApi.list({ open: true }),
    ]);
    return { courts, matches };
  }, []);

  const sports = useMemo(() => {
    const unique = new Set(
      (data?.courts ?? []).map((court) => court.sport).filter(Boolean),
    );
    return Array.from(unique).sort((a, b) =>
      a.localeCompare(b, 'pt-BR', { sensitivity: 'base' }),
    );
  }, [data]);

  const upcomingOpenMatches = useMemo(
    () =>
      (data?.matches ?? [])
        .filter(isUpcomingMatch)
        .sort((a, b) => matchTimestamp(a) - matchTimestamp(b)),
    [data],
  );

  const featuredCourts = data?.courts.slice(0, 3) ?? [];
  const featuredMatches = upcomingOpenMatches.slice(0, 6);

  const handleSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const params = new URLSearchParams();
    if (search.trim()) {
      params.set('q', search.trim());
    }
    if (sport) {
      params.set('sport', sport);
    }
    navigate(`/quadras${params.toString() ? `?${params.toString()}` : ''}`);
  };

  const statValue = (value: number | undefined) => {
    if (loading) {
      return <Skeleton className="h-7 w-12" />;
    }
    return value ?? '—';
  };

  return (
    <div>
      <section className="relative overflow-hidden">
        <div className="bg-grid absolute inset-0 opacity-70" aria-hidden="true" />
        <div
          className="absolute left-1/2 top-[-12rem] h-[26rem] w-[42rem] -translate-x-1/2 rounded-full bg-emerald-500/15 blur-3xl"
          aria-hidden="true"
        />
        <div className="container-page relative py-16 sm:py-24 lg:py-28">
          <div className="mx-auto max-w-4xl text-center">
            <div className="animate-fade-up">
              <Badge tone="emerald" className="gap-2 normal-case tracking-normal">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                A plataforma do seu jogo
              </Badge>
            </div>
            <h1 className="animate-fade-up mt-6 text-balance text-4xl font-bold leading-[1.08] tracking-tight text-white sm:text-5xl lg:text-6xl">
              Encontre sua quadra.
              <br />
              Monte seu time.{' '}
              <span className="text-gradient">Jogue.</span>
            </h1>
            <p className="animate-fade-up mx-auto mt-5 max-w-2xl text-balance text-base leading-7 text-slate-400 sm:text-lg">
              Descubra quadras perto de você, consulte horários disponíveis e
              entre em partidas abertas sem complicação.
            </p>

            <form
              onSubmit={handleSearch}
              className="card animate-fade-up mx-auto mt-9 grid max-w-3xl gap-3 p-3 text-left sm:grid-cols-[1.4fr_1fr_auto]"
            >
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500"
                  aria-hidden="true"
                />
                <label htmlFor="home-search" className="sr-only">
                  Buscar quadra por nome ou endereço
                </label>
                <Input
                  id="home-search"
                  placeholder="Nome da quadra ou endereço"
                  className="h-full border-transparent bg-night-950/50 pl-10"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </div>
              <div>
                <label htmlFor="home-sport" className="sr-only">
                  Filtrar por esporte
                </label>
                <Select
                  id="home-sport"
                  className="h-full border-transparent bg-night-950/50"
                  value={sport}
                  onChange={(event) => setSport(event.target.value)}
                >
                  <option value="">Todos os esportes</option>
                  {sports.map((item) => (
                    <option key={item} value={item}>
                      {sportLabel(item)}
                    </option>
                  ))}
                </Select>
              </div>
              <Button type="submit" size="md" className="h-full">
                Buscar quadras
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </form>

            <div className="mt-5 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-sm text-slate-400">
              <Link
                to="/partidas?open=1"
                className="inline-flex items-center gap-1.5 font-medium text-emerald-300 transition hover:text-emerald-200"
              >
                Ver partidas abertas
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <span className="hidden h-1 w-1 rounded-full bg-slate-700 sm:block" />
              <Link
                to="/cadastro-dono"
                className="transition hover:text-emerald-300"
              >
                Sou dono de estabelecimento
              </Link>
            </div>
          </div>

          <div className="mx-auto mt-14 grid max-w-4xl grid-cols-1 gap-3 sm:grid-cols-3">
            {[
              {
                label: 'Quadras na plataforma',
                value: statValue(data?.courts.length),
              },
              {
                label: 'Partidas abertas agora',
                value: statValue(
                  data ? upcomingOpenMatches.length : undefined,
                ),
              },
              {
                label: 'Esportes disponíveis',
                value: statValue(data ? sports.length : undefined),
              },
            ].map((stat) => (
              <div
                key={stat.label}
                className="panel flex items-center justify-between gap-3 px-5 py-4"
              >
                <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  {stat.label}
                </span>
                <span className="text-2xl font-bold text-emerald-300">
                  {stat.value}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <div className="container-page space-y-16 py-14 sm:space-y-20 sm:py-20">
        {error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : (
          <>
            <section>
              <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
                    Agenda
                  </p>
                  <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
                    Partidas abertas em destaque
                  </h2>
                  <p className="mt-2 text-sm text-slate-400">
                    Times incompletos procurando mais jogadores.
                  </p>
                </div>
                <Link
                  to="/partidas?open=1"
                  className={buttonClasses('outline', 'sm')}
                >
                  Ver todas
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>

              {loading ? (
                <CardGridSkeleton count={3} />
              ) : featuredMatches.length > 0 ? (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {featuredMatches.map((match) => (
                    <MatchCard key={match.id} match={match} />
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={<CalendarDays className="h-6 w-6" aria-hidden="true" />}
                  title="Nenhuma partida aberta no momento"
                  description="Quando um organizador criar uma partida, ela vai aparecer aqui."
                  action={
                    <Link
                      to="/partidas"
                      className={buttonClasses('secondary', 'sm')}
                    >
                      Explorar partidas
                    </Link>
                  }
                />
              )}
            </section>

            <section>
              <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
                    Quadras
                  </p>
                  <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
                    Espaços para o seu próximo jogo
                  </h2>
                  <p className="mt-2 text-sm text-slate-400">
                    Consulte estrutura, esporte e valor por hora.
                  </p>
                </div>
                <Link to="/quadras" className={buttonClasses('outline', 'sm')}>
                  Ver todas
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>

              {loading ? (
                <CardGridSkeleton count={3} />
              ) : featuredCourts.length > 0 ? (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {featuredCourts.map((court) => (
                    <CourtCard key={court.id} court={court} />
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={<MapPin className="h-6 w-6" aria-hidden="true" />}
                  title="Ainda não há quadras cadastradas"
                  description="Estabelecimentos podem cadastrar suas quadras e horários na plataforma."
                  action={
                    <Link
                      to="/cadastro-dono"
                      className={buttonClasses('secondary', 'sm')}
                    >
                      Cadastrar meu espaço
                    </Link>
                  }
                />
              )}
            </section>
          </>
        )}

        <section>
          <div className="mb-6 text-center">
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
              Simples assim
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Do planejamento ao apito inicial
            </h2>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {steps.map(({ icon: Icon, title, description }, index) => (
              <div key={title} className="card relative overflow-hidden p-6">
                <span className="absolute right-4 top-4 text-4xl font-black text-white/[0.04]">
                  0{index + 1}
                </span>
                <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="mt-4 text-base font-semibold text-white">
                  {title}
                </h3>
                <p className="mt-1.5 text-sm leading-6 text-slate-400">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="card relative overflow-hidden p-7 sm:p-10">
          <div
            className="absolute right-0 top-0 h-64 w-64 rounded-full bg-emerald-500/15 blur-3xl"
            aria-hidden="true"
          />
          <div className="relative flex flex-col items-start justify-between gap-6 lg:flex-row lg:items-center">
            <div className="max-w-2xl">
              <Badge tone="emerald">Para estabelecimentos</Badge>
              <h2 className="mt-3 text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Sua quadra pode estar no próximo jogo de muita gente.
              </h2>
              <p className="mt-2 text-sm leading-6 text-slate-400">
                Cadastre estabelecimentos, organize a grade semanal e acompanhe
                a ocupação em tempo real pelo painel.
              </p>
            </div>
            <Link
              to="/cadastro-dono"
              className={buttonClasses('primary', 'lg', 'shrink-0')}
            >
              Cadastrar meu espaço
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}
