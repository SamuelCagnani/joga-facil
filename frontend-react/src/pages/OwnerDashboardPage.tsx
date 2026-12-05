import { useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  BarChart3,
  Building2,
  CalendarClock,
  Goal,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import type { Court, Establishment } from '../types';
import {
  courtsApi,
  establishmentsApi,
} from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { useAuth } from '../contexts/AuthContext';
import { Button, buttonClasses } from '../components/Button';
import { PageHeader } from '../components/PageHeader';
import {
  ErrorState,
  LoadingState,
} from '../components/States';
import { EstablishmentsSection } from '../features/owner/EstablishmentsSection';
import { CourtsSection } from '../features/owner/CourtsSection';
import { ScheduleSection } from '../features/owner/ScheduleSection';
import { OccupancySection } from '../features/owner/OccupancySection';

type TabKey = 'establishments' | 'courts' | 'schedule' | 'occupancy';

const tabs: Array<{
  key: TabKey;
  label: string;
  icon: typeof Building2;
}> = [
  { key: 'establishments', label: 'Estabelecimentos', icon: Building2 },
  { key: 'courts', label: 'Quadras', icon: Goal },
  { key: 'schedule', label: 'Grade semanal', icon: CalendarClock },
  { key: 'occupancy', label: 'Ocupação', icon: BarChart3 },
];

interface DashboardData {
  establishments: Establishment[];
  courts: Court[];
}

export function OwnerDashboardPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const tabParam = searchParams.get('aba');
  const activeTab: TabKey = tabs.some((tab) => tab.key === tabParam)
    ? (tabParam as TabKey)
    : 'establishments';

  const setActiveTab = (key: TabKey) => {
    const params = new URLSearchParams(searchParams);
    params.set('aba', key);
    setSearchParams(params, { replace: true });
  };

  const { data, loading, error, refetch } = useApiQuery<DashboardData>(
    async () => {
      if (!user) {
        return { establishments: [], courts: [] };
      }

      const establishments =
        user.role === 'ADMIN'
          ? await establishmentsApi.list()
          : await establishmentsApi.listMine();
      const allCourts = await courtsApi.list();
      const establishmentIds = new Set(
        establishments.map((establishment) => establishment.id),
      );
      const courts =
        user.role === 'ADMIN'
          ? allCourts
          : allCourts.filter((court) =>
              establishmentIds.has(court.establishment_id),
            );

      return { establishments, courts };
    },
    [user?.id, user?.role],
    { enabled: Boolean(user) },
  );

  const sportsCount = useMemo(() => {
    const sports = new Set(
      (data?.courts ?? []).map((court) => court.sport).filter(Boolean),
    );
    return sports.size;
  }, [data]);

  if (!user) {
    return null;
  }

  const isAdmin = user.role === 'ADMIN';

  if (loading && !data) {
    return (
      <div className="container-page py-20">
        <LoadingState label="Carregando seu painel..." />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="container-page py-12">
        <ErrorState error={error} onRetry={refetch} />
      </div>
    );
  }

  const establishments = data?.establishments ?? [];
  const courts = data?.courts ?? [];

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Gestão"
        title={isAdmin ? 'Painel administrativo' : 'Painel do dono'}
        description={
          isAdmin
            ? 'Gerencie estabelecimentos, quadras, grades e ocupação de toda a plataforma.'
            : 'Centralize seus estabelecimentos, quadras, horários e acompanhe a ocupação.'
        }
        actions={
          <>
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
            {isAdmin ? (
              <Link
                to="/admin"
                className={buttonClasses('secondary', 'sm')}
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Gerenciar usuários
              </Link>
            ) : null}
          </>
        }
      />

      <div className="mt-7 grid gap-3 sm:grid-cols-3">
        <div className="panel flex items-center justify-between gap-4 px-5 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Estabelecimentos
            </p>
            <p className="mt-1 text-2xl font-bold text-white">
              {establishments.length}
            </p>
          </div>
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-sky-400/15 bg-sky-500/10 text-sky-300">
            <Building2 className="h-5 w-5" aria-hidden="true" />
          </span>
        </div>

        <div className="panel flex items-center justify-between gap-4 px-5 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Quadras
            </p>
            <p className="mt-1 text-2xl font-bold text-white">
              {courts.length}
            </p>
          </div>
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
            <Goal className="h-5 w-5" aria-hidden="true" />
          </span>
        </div>

        <div className="panel flex items-center justify-between gap-4 px-5 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Esportes
            </p>
            <p className="mt-1 text-2xl font-bold text-white">{sportsCount}</p>
          </div>
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-amber-400/15 bg-amber-500/10 text-amber-300">
            <BarChart3 className="h-5 w-5" aria-hidden="true" />
          </span>
        </div>
      </div>

      <div
        className="mt-8 flex flex-wrap gap-2"
        role="tablist"
        aria-label="Seções do painel"
      >
        {tabs.map(({ key, label, icon: Icon }) => {
          const active = activeTab === key;
          return (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={active}
              aria-controls="owner-tab-panel"
              onClick={() => setActiveTab(key)}
              className={`inline-flex shrink-0 items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50 ${
                active
                  ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200'
                  : 'border-white/10 bg-white/[0.02] text-slate-400 hover:border-emerald-400/20 hover:text-slate-200'
              }`}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              {label}
            </button>
          );
        })}
      </div>

      {error ? (
        <div className="mt-4">
          <ErrorState
            error={error}
            onRetry={refetch}
            className="px-4 py-6"
          />
        </div>
      ) : null}

      <div
        id="owner-tab-panel"
        role="tabpanel"
        className="mt-7 animate-fade-up"
      >
        {activeTab === 'establishments' ? (
          <EstablishmentsSection
            establishments={establishments}
            isAdmin={isAdmin}
            onChanged={refetch}
          />
        ) : activeTab === 'courts' ? (
          <CourtsSection
            courts={courts}
            establishments={establishments}
            onChanged={refetch}
          />
        ) : activeTab === 'schedule' ? (
          <ScheduleSection courts={courts} />
        ) : (
          <OccupancySection courts={courts} />
        )}
      </div>
    </div>
  );
}
