import { useMemo, useState } from 'react';
import {
  Link,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom';
import {
  CalendarDays,
  Check,
  ChevronLeft,
  Clock3,
  LogIn,
  Lock,
  MapPin,
  Plus,
  Wallet,
} from 'lucide-react';
import type { AvailabilitySlot, Match } from '../types';
import { courtsApi, matchesApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { CreateMatchModal } from '../features/matches/CreateMatchModal';
import {
  dateChipLabel,
  formatCurrency,
  formatLongDate,
  isUpcomingMatch,
  matchTimestamp,
  sportLabel,
  todayISO,
  upcomingDates,
} from '../lib/format';
import { Badge } from '../components/Badge';
import { buttonClasses } from '../components/Button';
import { Input } from '../components/Field';
import { MatchCard } from '../components/MatchCard';
import { PageHeader } from '../components/PageHeader';
import {
  CardGridSkeleton,
  EmptyState,
  ErrorState,
  LoadingState,
  Skeleton,
} from '../components/States';
import { WEEKDAYS } from '../lib/constants';

export function CourtDetailPage() {
  const { id } = useParams<{ id: string }>();
  const courtId = id ?? '';
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [selectedDate, setSelectedDate] = useState(todayISO());
  const [selectedSlot, setSelectedSlot] = useState<AvailabilitySlot | null>(
    null,
  );

  const dates = useMemo(() => upcomingDates(7), []);

  const {
    data: court,
    loading: courtLoading,
    error: courtError,
    refetch: refetchCourt,
  } = useApiQuery(() => courtsApi.get(courtId), [courtId], {
    enabled: Boolean(courtId),
  });

  const {
    data: schedule,
    loading: scheduleLoading,
    error: scheduleError,
    refetch: refetchSchedule,
  } = useApiQuery(() => courtsApi.getSchedule(courtId), [courtId], {
    enabled: Boolean(courtId),
  });

  const {
    data: openMatches,
    loading: matchesLoading,
    error: matchesError,
    refetch: refetchMatches,
  } = useApiQuery(
    () => matchesApi.list({ court_id: courtId, open: true }),
    [courtId],
    { enabled: Boolean(courtId) },
  );

  const {
    data: availability,
    loading: availabilityLoading,
    error: availabilityError,
    refetch: refetchAvailability,
  } = useApiQuery(
    () => courtsApi.getAvailability(courtId, selectedDate),
    [courtId, selectedDate],
    { enabled: Boolean(courtId) },
  );

  if (!courtId) {
    return (
      <div className="container-page py-16">
        <EmptyState
          title="Quadra não encontrada"
          description="O endereço acessado não corresponde a uma quadra válida."
          action={
            <Link to="/quadras" className={buttonClasses('primary', 'md')}>
              Ver quadras
            </Link>
          }
        />
      </div>
    );
  }

  if (!court || court.id !== courtId) {
    if (courtLoading) {
      return (
        <div className="container-page py-20">
          <LoadingState label="Carregando quadra..." />
        </div>
      );
    }

    return (
      <div className="container-page py-12">
        <Link
          to="/quadras"
          className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-400 transition hover:text-emerald-300"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          Voltar para quadras
        </Link>
        <ErrorState
          error={
            courtError ?? new Error('A quadra solicitada não foi encontrada.')
          }
          onRetry={refetchCourt}
        />
      </div>
    );
  }

  const slots = availability?.slots ?? [];
  const availableCount = slots.filter((slot) => slot.available).length;
  const upcomingOpenMatches = (openMatches ?? [])
    .filter(isUpcomingMatch)
    .sort((a, b) => matchTimestamp(a) - matchTimestamp(b));
  const canCreateMatch =
    user?.role === 'PLAYER' ||
    user?.role === 'ORGANIZER' ||
    user?.role === 'OWNER' ||
    user?.role === 'ADMIN';
  const loginRedirectState = {
    from: `${location.pathname}${location.search}`,
  };

  const handleMatchCreated = (match: Match) => {
    setSelectedSlot(null);
    toast.success('Partida criada com sucesso. Bom jogo!');
    navigate(`/partidas/${match.id}`);
  };

  const handleSlotConflict = () => {
    void refetchAvailability();
    void refetchMatches();
  };

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        backTo="/quadras"
        backLabel="Voltar para quadras"
        eyebrow={court.establishment_name}
        title={
          <span className="flex flex-wrap items-center gap-3">
            {court.name}
            <Badge tone="emerald">{sportLabel(court.sport)}</Badge>
          </span>
        }
        description={court.address}
        actions={
          <div className="panel flex items-center gap-3 px-5 py-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
              <Wallet className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-lg font-semibold text-emerald-300">
                {formatCurrency(court.price_per_hour)}
              </p>
              <p className="text-[11px] uppercase tracking-wide text-slate-500">
                por hora
              </p>
            </div>
          </div>
        }
      />

      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <section className="card min-w-0 p-5 sm:p-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
                Disponibilidade
              </p>
              <h2 className="mt-1.5 text-xl font-semibold text-white">
                Escolha uma data
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                {formatLongDate(selectedDate)}
              </p>
            </div>
            <div>
              <label
                htmlFor="availability-date"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-500"
              >
                Outra data
              </label>
              <Input
                id="availability-date"
                type="date"
                min={todayISO()}
                value={selectedDate}
                onChange={(event) => {
                  if (event.target.value) {
                    setSelectedDate(event.target.value);
                  }
                }}
                className="w-auto"
              />
            </div>
          </div>

          <div className="hide-scrollbar -mx-1 mt-5 flex gap-2 overflow-x-auto px-1 pb-1">
            {dates.map((date) => {
              const active = date === selectedDate;
              return (
                <button
                  key={date}
                  type="button"
                  onClick={() => setSelectedDate(date)}
                  className={`shrink-0 rounded-xl border px-4 py-2.5 text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50 ${
                    active
                      ? 'border-emerald-400/50 bg-emerald-500/15 text-emerald-200'
                      : 'border-white/10 bg-white/[0.02] text-slate-400 hover:border-emerald-400/20 hover:text-slate-200'
                  }`}
                  aria-pressed={active}
                >
                  {dateChipLabel(date)}
                </button>
              );
            })}
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-4 text-[11px] text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              Disponível
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-rose-400" />
              Reservado
            </span>
            {!availabilityLoading && !availabilityError ? (
              <span className="ml-auto">
                {availableCount}{' '}
                {availableCount === 1 ? 'horário livre' : 'horários livres'}
              </span>
            ) : null}
          </div>

          <div className="mt-4">
            {availabilityLoading ? (
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {Array.from({ length: 9 }, (_, index) => (
                  <Skeleton key={index} className="h-[70px] rounded-xl" />
                ))}
              </div>
            ) : availabilityError ? (
              <ErrorState
                error={availabilityError}
                onRetry={refetchAvailability}
                className="border-0 bg-transparent px-2 py-8 shadow-none"
              />
            ) : slots.length > 0 ? (
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {slots.map((slot) => {
                  const slotKey = `${slot.start}-${slot.end}`;
                  const slotLabel = `${slot.start} às ${slot.end}`;
                  const baseClassName = `flex flex-col gap-1 rounded-xl border px-3.5 py-3 transition ${
                    slot.available
                      ? 'border-emerald-400/20 bg-emerald-500/5'
                      : 'border-rose-400/15 bg-rose-500/5'
                  }`;
                  const slotHeading = (
                    <span className="flex items-center gap-2 text-sm font-semibold">
                      {slot.available ? (
                        <Check
                          className="h-4 w-4 text-emerald-400"
                          aria-hidden="true"
                        />
                      ) : (
                        <Lock
                          className="h-4 w-4 text-rose-300"
                          aria-hidden="true"
                        />
                      )}
                      {slot.start} – {slot.end}
                    </span>
                  );

                  if (slot.available && canCreateMatch) {
                    return (
                      <button
                        key={slotKey}
                        type="button"
                        onClick={() => setSelectedSlot(slot)}
                        className={`${baseClassName} cursor-pointer text-left hover:border-emerald-400/40 hover:bg-emerald-500/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50`}
                        aria-label={`Criar partida em ${formatLongDate(selectedDate)}, das ${slotLabel}`}
                      >
                        {slotHeading}
                        <span className="flex items-center justify-between gap-2 text-[11px]">
                          <span className="text-emerald-300/80">Livre</span>
                          <span className="inline-flex items-center gap-1 font-semibold text-emerald-300">
                            <Plus className="h-3 w-3" aria-hidden="true" />
                            Criar partida
                          </span>
                        </span>
                      </button>
                    );
                  }

                  if (slot.available && !user) {
                    return (
                      <Link
                        key={slotKey}
                        to="/login"
                        state={loginRedirectState}
                        className={`${baseClassName} cursor-pointer hover:border-emerald-400/40 hover:bg-emerald-500/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50`}
                        aria-label={`Entrar para criar uma partida em ${formatLongDate(selectedDate)}, das ${slotLabel}`}
                      >
                        {slotHeading}
                        <span className="flex items-center justify-between gap-2 text-[11px]">
                          <span className="text-emerald-300/80">Livre</span>
                          <span className="inline-flex items-center gap-1 font-semibold text-emerald-300">
                            <LogIn className="h-3 w-3" aria-hidden="true" />
                            Entrar para criar
                          </span>
                        </span>
                      </Link>
                    );
                  }

                  if (slot.available) {
                    return (
                      <div key={slotKey} className={baseClassName}>
                        {slotHeading}
                        <span className="text-[11px] text-emerald-300/80">
                          Livre
                        </span>
                      </div>
                    );
                  }

                  const occupiedContent = (
                    <>
                      {slotHeading}
                      <span className="text-[11px] text-rose-300/80">
                        Reservado
                      </span>
                    </>
                  );

                  return slot.match_id ? (
                    <Link
                      key={slotKey}
                      to={`/partidas/${slot.match_id}`}
                      className={`${baseClassName} hover:border-rose-400/35 hover:bg-rose-500/10`}
                    >
                      {occupiedContent}
                    </Link>
                  ) : (
                    <div key={slotKey} className={baseClassName}>
                      {occupiedContent}
                    </div>
                  );
                })}
              </div>
            ) : (
              <EmptyState
                icon={
                  <CalendarDays className="h-6 w-6" aria-hidden="true" />
                }
                title="Sem horários para esta data"
                description="O estabelecimento pode não ter grade cadastrada para este dia ou todos os horários já foram reservados."
                className="py-10"
              />
            )}
          </div>

          <p className="mt-4 text-xs leading-5 text-slate-500">
            A disponibilidade considera a grade semanal e as reservas
            confirmadas pela plataforma. Jogadores, organizadores, donos de
            estabelecimento e administradores podem criar partidas nos horários
            livres.
          </p>
        </section>

        <aside className="card h-fit min-w-0 p-5 sm:p-6">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
                Funcionamento
              </p>
              <h2 className="mt-1.5 text-lg font-semibold text-white">
                Grade semanal
              </h2>
            </div>
            <Clock3 className="h-5 w-5 text-slate-500" aria-hidden="true" />
          </div>

          <div className="mt-5">
            {scheduleLoading ? (
              <div className="space-y-2">
                {Array.from({ length: 7 }, (_, index) => (
                  <Skeleton key={index} className="h-9" />
                ))}
              </div>
            ) : scheduleError ? (
              <div className="space-y-3 text-sm text-slate-400">
                <p>Não foi possível carregar a grade semanal.</p>
                <button
                  type="button"
                  onClick={refetchSchedule}
                  className="text-sm font-semibold text-emerald-300 transition hover:text-emerald-200"
                >
                  Tentar novamente
                </button>
              </div>
            ) : schedule ? (
              <ul className="divide-y divide-white/5">
                {WEEKDAYS.map((day) => {
                  const config = schedule.weekly[day.key];
                  return (
                    <li
                      key={day.key}
                      className="flex items-center justify-between gap-3 py-2.5 text-sm"
                    >
                      <span className="text-slate-400">{day.label}</span>
                      {config ? (
                        <span className="text-right">
                          <span className="block font-medium text-slate-200">
                            {config.open} – {config.close}
                          </span>
                          <span className="block text-[10px] text-slate-500">
                            slots de {config.slot_minutes} min
                          </span>
                        </span>
                      ) : (
                        <span className="text-xs font-medium uppercase tracking-wide text-slate-600">
                          Fechado
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            ) : null}
          </div>

          <div className="mt-5 border-t border-white/5 pt-4">
            <p className="flex items-start gap-2 text-xs leading-5 text-slate-500">
              <MapPin
                className="mt-0.5 h-3.5 w-3.5 shrink-0"
                aria-hidden="true"
              />
              {court.address}
            </p>
          </div>
        </aside>
      </div>

      <section className="mt-10">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
              Partidas
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-white">
              Partidas abertas nesta quadra
            </h2>
            <p className="mt-1.5 text-sm text-slate-400">
              Entre em um time ou confira os detalhes antes de reservar sua
              vaga.
            </p>
          </div>
          {openMatches ? (
            <span className="text-sm text-slate-500">
              {upcomingOpenMatches.length}{' '}
              {upcomingOpenMatches.length === 1
                ? 'partida aberta'
                : 'partidas abertas'}
            </span>
          ) : null}
        </div>

        {matchesLoading ? (
          <CardGridSkeleton count={3} />
        ) : matchesError ? (
          <ErrorState error={matchesError} onRetry={refetchMatches} />
        ) : upcomingOpenMatches.length > 0 ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {upcomingOpenMatches.map((match) => (
              <MatchCard key={match.id} match={match} />
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<CalendarDays className="h-6 w-6" aria-hidden="true" />}
            title="Nenhuma partida aberta nesta quadra"
            description="Ainda não há partidas públicas com vagas por aqui. Volte mais tarde ou explore outras quadras."
            action={
              <Link
                to="/quadras"
                className={buttonClasses('secondary', 'sm')}
              >
                Explorar quadras
              </Link>
            }
          />
        )}
      </section>

      {selectedSlot ? (
        <CreateMatchModal
          court={court}
          date={selectedDate}
          slot={selectedSlot}
          onClose={() => setSelectedSlot(null)}
          onCreated={handleMatchCreated}
          onSlotConflict={handleSlotConflict}
        />
      ) : null}
    </div>
  );
}
