import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CalendarDays,
  Clock3,
  Crown,
  MapPin,
  UserMinus,
  UserPlus,
  Users,
  Wallet,
  XCircle,
} from 'lucide-react';
import type { MatchStatus } from '../types';
import { matchesApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { getErrorMessage } from '../lib/api';
import {
  formatCurrency,
  formatDate,
  formatLongDate,
} from '../lib/format';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { Badge, MatchStatusBadge } from '../components/Badge';
import { Button, buttonClasses } from '../components/Button';
import { ConfirmDialog } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { UserAvatar } from '../components/UserAvatar';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components/States';

type MatchAction = 'join' | 'leave' | 'cancel' | null;

export function MatchDetailPage() {
  const { id } = useParams<{ id: string }>();
  const matchId = id ?? '';
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [action, setAction] = useState<MatchAction>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  const { data, loading, error, refetch } = useApiQuery(
    () => matchesApi.get(matchId),
    [matchId],
    { enabled: Boolean(matchId) },
  );

  if (!matchId) {
    return (
      <div className="container-page py-16">
        <EmptyState
          title="Partida não encontrada"
          description="O endereço acessado não corresponde a uma partida válida."
          action={
            <Link to="/partidas" className={buttonClasses('primary', 'md')}>
              Ver partidas
            </Link>
          }
        />
      </div>
    );
  }

  if (!data || data.match.id !== matchId) {
    if (loading) {
      return (
        <div className="container-page py-20">
          <LoadingState label="Carregando partida..." />
        </div>
      );
    }

    return (
      <div className="container-page py-12">
        <Link
          to="/partidas"
          className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-400 transition hover:text-emerald-300"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Voltar para partidas
        </Link>
        <ErrorState
          error={
            error ?? new Error('A partida solicitada não foi encontrada.')
          }
          onRetry={refetch}
        />
      </div>
    );
  }

  const { match } = data;
  const participants = data.participants ?? [];
  const status = (match.status ?? 'OPEN') as MatchStatus;
  const used = Math.max(
    participants.length,
    Number.isFinite(match.participants_count)
      ? match.participants_count
      : participants.length,
  );
  const max = Math.max(1, match.max_players || 1);
  const percent = Math.min(100, Math.round((used / max) * 100));
  const isParticipant = Boolean(
    user && participants.some((participant) => participant.user_id === user.id),
  );
  const isOrganizer = Boolean(user && match.organizer_id === user.id);
  const isCourtOwner = Boolean(
    user && match.court_owner_id && match.court_owner_id === user.id,
  );
  const canManage = isOrganizer || isCourtOwner || user?.role === 'ADMIN';
  const isCancelled = status === 'CANCELLED';
  const isFull = status === 'FULL' || used >= max;
  const canJoin =
    Boolean(user) &&
    !isParticipant &&
    !isCancelled &&
    status === 'OPEN' &&
    !isFull;

  const handleJoin = async () => {
    setAction('join');
    try {
      await matchesApi.join(matchId);
      toast.success('Sua vaga foi confirmada. Bom jogo!');
      await refetch();
    } catch (joinError) {
      toast.error(getErrorMessage(joinError));
    } finally {
      setAction(null);
    }
  };

  const handleLeave = async () => {
    setAction('leave');
    try {
      await matchesApi.leave(matchId);
      toast.success('Você saiu da partida.');
      await refetch();
    } catch (leaveError) {
      toast.error(getErrorMessage(leaveError));
    } finally {
      setAction(null);
    }
  };

  const handleCancel = async () => {
    setAction('cancel');
    try {
      await matchesApi.cancel(matchId);
      setConfirmCancel(false);
      toast.success('Partida cancelada e horário liberado.');
      navigate('/partidas');
    } catch (cancelError) {
      toast.error(getErrorMessage(cancelError));
      setAction(null);
    }
  };

  const price =
    Number(match.price_per_player) > 0
      ? formatCurrency(match.price_per_player)
      : 'Grátis';

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        backTo="/partidas"
        backLabel="Voltar para partidas"
        eyebrow={`Organizada por ${match.organizer_name}`}
        title={
          <span className="flex flex-wrap items-center gap-3">
            {match.title}
            <MatchStatusBadge status={status} />
          </span>
        }
        description={
          match.establishment_name
            ? `${match.court_name} · ${match.establishment_name}`
            : match.court_name
        }
        actions={
          <div className="panel flex items-center gap-3 px-5 py-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
              <Wallet className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-lg font-semibold text-emerald-300">{price}</p>
              <p className="text-[11px] uppercase tracking-wide text-slate-500">
                por jogador
              </p>
            </div>
          </div>
        }
      />

      {isCancelled ? (
        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3.5 text-sm text-rose-200">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            Esta partida foi cancelada pelo organizador. O horário já foi
            liberado na quadra.
          </p>
        </div>
      ) : null}

      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0 space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                <CalendarDays className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Data
              </p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {formatLongDate(match.date)}
              </p>
            </div>

            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                <Clock3 className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Horário
              </p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {match.start_time} – {match.end_time}
              </p>
            </div>

            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                <MapPin className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Local
              </p>
              <Link
                to={`/quadras/${match.court_id}`}
                className="mt-1 block text-sm font-semibold text-slate-100 transition hover:text-emerald-300"
              >
                {match.court_name}
              </Link>
            </div>

            <div className="card p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                <Users className="h-4 w-4" aria-hidden="true" />
              </span>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Jogadores
              </p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {used} de {max}
              </p>
            </div>
          </div>

          <section className="card p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
                  Participantes
                </p>
                <h2 className="mt-1.5 text-xl font-semibold text-white">
                  Quem já está dentro
                </h2>
              </div>
              <Badge tone={isFull ? 'amber' : 'emerald'}>
                {used}/{max} jogadores
              </Badge>
            </div>

            <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/5">
              <div
                className={`h-full rounded-full transition-all ${
                  percent >= 100 ? 'bg-amber-400' : 'bg-emerald-400'
                }`}
                style={{ width: `${percent}%` }}
              />
            </div>

            {participants.length > 0 ? (
              <ul className="mt-5 divide-y divide-white/5">
                {participants.map((participant) => (
                  <li
                    key={participant.user_id}
                    className="flex items-center gap-3 py-3.5"
                  >
                    <UserAvatar name={participant.name} size="md" />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm font-semibold text-slate-100">
                          {participant.name}
                        </p>
                        {participant.user_id === match.organizer_id ? (
                          <Badge tone="violet" className="gap-1">
                            <Crown className="h-3 w-3" aria-hidden="true" />
                            Organizador
                          </Badge>
                        ) : null}
                        {user?.id === participant.user_id ? (
                          <Badge tone="emerald">Você</Badge>
                        ) : null}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {canManage || user?.id === participant.user_id
                          ? participant.email
                          : 'Jogador confirmado'}
                        {participant.joined_at
                          ? ` · desde ${formatDate(participant.joined_at)}`
                          : ''}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                icon={<Users className="h-6 w-6" aria-hidden="true" />}
                title="Nenhum participante ainda"
                description="Seja o primeiro a entrar nesta partida."
                className="mt-5 py-8"
              />
            )}
          </section>
        </div>

        <aside className="card h-fit min-w-0 p-5 sm:p-6 lg:sticky lg:top-24">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
            Sua vaga
          </p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-white">
            {price}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {isFull
              ? 'Sem vagas disponíveis'
              : `${max - used} ${
                  max - used === 1 ? 'vaga restante' : 'vagas restantes'
                }`}
          </p>

          <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
            <span>{used} confirmados</span>
            <span>{max} vagas</span>
          </div>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-white/5">
            <div
              className={`h-full rounded-full ${
                percent >= 100 ? 'bg-amber-400' : 'bg-emerald-400'
              }`}
              style={{ width: `${percent}%` }}
            />
          </div>

          <div className="mt-6 space-y-2.5">
            {!user ? (
              <>
                <Link
                  to="/login"
                  state={{ from: location.pathname }}
                  className={buttonClasses('primary', 'lg', 'w-full')}
                >
                  <UserPlus className="h-4 w-4" aria-hidden="true" />
                  Entrar para participar
                </Link>
                <p className="text-center text-xs leading-5 text-slate-500">
                  Entre na sua conta para reservar uma vaga nesta partida.
                </p>
              </>
            ) : isParticipant ? (
              <>
                <div className="rounded-xl border border-emerald-400/20 bg-emerald-500/10 px-3.5 py-3 text-sm text-emerald-200">
                  {isOrganizer
                    ? 'Você organiza esta partida e sua vaga está confirmada.'
                    : 'Sua vaga está confirmada. Bom jogo!'}
                </div>
                <Button
                  variant="outline"
                  fullWidth
                  loading={action === 'leave'}
                  disabled={Boolean(action) || isCancelled}
                  onClick={handleLeave}
                >
                  <UserMinus className="h-4 w-4" aria-hidden="true" />
                  Sair da partida
                </Button>
              </>
            ) : isCancelled ? (
              <Button variant="outline" fullWidth disabled>
                Partida cancelada
              </Button>
            ) : isFull ? (
              <Button variant="outline" fullWidth disabled>
                Partida lotada
              </Button>
            ) : (
              <Button
                fullWidth
                loading={action === 'join'}
                disabled={!canJoin || Boolean(action)}
                onClick={handleJoin}
              >
                <UserPlus className="h-4 w-4" aria-hidden="true" />
                Entrar na partida
              </Button>
            )}
          </div>

          {canManage ? (
            <div className="mt-6 border-t border-white/5 pt-4">
              <Button
                variant="danger"
                fullWidth
                disabled={Boolean(action) || isCancelled}
                onClick={() => setConfirmCancel(true)}
              >
                <XCircle className="h-4 w-4" aria-hidden="true" />
                Cancelar partida
              </Button>
              <p className="mt-2 text-center text-[11px] leading-5 text-slate-500">
                Ao cancelar, os jogadores não poderão mais entrar e o horário
                será liberado.
              </p>
            </div>
          ) : null}
        </aside>
      </div>

      <ConfirmDialog
        open={confirmCancel}
        onClose={() => setConfirmCancel(false)}
        onConfirm={handleCancel}
        title="Cancelar esta partida?"
        description={`A partida “${match.title}” será marcada como cancelada e o horário ${match.start_time}–${match.end_time} de ${formatDate(match.date)} será liberado na quadra.`}
        confirmLabel="Sim, cancelar"
        cancelLabel="Manter partida"
        loading={action === 'cancel'}
      />
    </div>
  );
}
