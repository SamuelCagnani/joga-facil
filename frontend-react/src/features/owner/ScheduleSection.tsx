import { useEffect, useState } from 'react';
import { CalendarClock, RefreshCw, Save } from 'lucide-react';
import type { Court, Weekday, Weekly, WeeklyDay } from '../../types';
import { courtsApi } from '../../lib/services';
import { useApiQuery } from '../../hooks/useApiQuery';
import { ApiError, getErrorMessage } from '../../lib/api';
import {
  WEEKDAYS,
  SLOT_DURATION_OPTIONS,
  createEmptyWeekly,
} from '../../lib/constants';
import { useToast } from '../../contexts/ToastContext';
import { Button } from '../../components/Button';
import { Input, Select, Switch } from '../../components/Field';
import { EmptyState, ErrorState, InlineError, Skeleton } from '../../components/States';

function normalizeWeekly(weekly?: Weekly | null): Weekly {
  const normalized = createEmptyWeekly();
  if (!weekly) {
    return normalized;
  }

  WEEKDAYS.forEach(({ key }) => {
    const config = weekly[key];
    if (config) {
      normalized[key] = {
        open: config.open,
        close: config.close,
        slot_minutes: Number(config.slot_minutes) || 60,
      };
    }
  });

  return normalized;
}

function validateWeekly(weekly: Weekly): string | null {
  for (const day of WEEKDAYS) {
    const config = weekly[day.key];
    if (!config) {
      continue;
    }
    if (!config.open || !config.close) {
      return `${day.label}: informe abertura e fechamento.`;
    }
    if (config.open >= config.close) {
      return `${day.label}: o fechamento deve ser depois da abertura.`;
    }
    const slot = Number(config.slot_minutes);
    if (!Number.isFinite(slot) || slot < 15 || slot > 240) {
      return `${day.label}: escolha uma duração de slot entre 15 e 240 minutos.`;
    }
  }
  return null;
}

export function ScheduleSection({ courts }: { courts: Court[] }) {
  const toast = useToast();
  const [courtId, setCourtId] = useState(courts[0]?.id ?? '');
  const [weekly, setWeekly] = useState<Weekly>(createEmptyWeekly());
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!courtId && courts[0]) {
      setCourtId(courts[0].id);
    } else if (courtId && !courts.some((court) => court.id === courtId)) {
      setCourtId(courts[0]?.id ?? '');
    }
  }, [courts, courtId]);

  const { data, loading, error, refetch } = useApiQuery(
    () => courtsApi.getSchedule(courtId),
    [courtId],
    { enabled: Boolean(courtId) },
  );

  useEffect(() => {
    setWeekly(createEmptyWeekly());
    setFormError(null);
  }, [courtId]);

  useEffect(() => {
    if (data) {
      setWeekly(normalizeWeekly(data.weekly));
    }
  }, [data]);

  const selectedCourt = courts.find((court) => court.id === courtId);

  const updateDay = (key: Weekday, patch: Partial<WeeklyDay>) => {
    setWeekly((previous) => {
      const current = previous[key];
      if (!current) {
        return previous;
      }
      return {
        ...previous,
        [key]: { ...current, ...patch },
      };
    });
  };

  const toggleOpen = (key: Weekday, open: boolean) => {
    setWeekly((previous) => ({
      ...previous,
      [key]: open
        ? { open: '08:00', close: '22:00', slot_minutes: 60 }
        : null,
    }));
  };

  const handleReset = () => {
    setWeekly(normalizeWeekly(data?.weekly));
    setFormError(null);
  };

  const handleSave = async () => {
    if (!courtId) {
      return;
    }

    const validationError = validateWeekly(weekly);
    if (validationError) {
      setFormError(validationError);
      return;
    }

    setFormError(null);
    setSaving(true);
    try {
      await courtsApi.saveSchedule(courtId, weekly);
      toast.success('Grade semanal salva.');
      await refetch();
    } catch (saveError) {
      const message = getErrorMessage(saveError);
      setFormError(message);
      if (saveError instanceof ApiError && saveError.status === 409) {
        toast.error(message);
      }
    } finally {
      setSaving(false);
    }
  };

  if (courts.length === 0) {
    return (
      <EmptyState
        icon={<CalendarClock className="h-6 w-6" aria-hidden="true" />}
        title="Cadastre uma quadra primeiro"
        description="A grade semanal é definida por quadra. Crie uma quadra na aba Quadras para configurar os horários."
      />
    );
  }

  return (
    <section>
      <div className="mb-5">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
          Grade semanal
        </p>
        <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
          Horários de funcionamento
        </h2>
        <p className="mt-1.5 text-sm text-slate-400">
          Escolha os dias abertos, o intervalo de funcionamento e a duração de
          cada slot. A disponibilidade pública é calculada a partir desta
          grade.
        </p>
      </div>

      <div className="card mb-6 p-4 sm:p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="w-full sm:max-w-md">
            <label htmlFor="schedule-court" className="label-base">
              Quadra
            </label>
            <Select
              id="schedule-court"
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
          <Button
            variant="outline"
            size="sm"
            onClick={refetch}
            disabled={loading || saving}
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Recarregar
          </Button>
        </div>
      </div>

      {error ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : loading && !data ? (
        <div className="card space-y-3 p-5">
          {Array.from({ length: 7 }, (_, index) => (
            <Skeleton key={index} className="h-14" />
          ))}
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="border-b border-white/5 px-4 py-4 sm:px-5">
            <p className="text-sm font-semibold text-white">
              {selectedCourt?.name ?? 'Quadra'}
            </p>
            <p className="mt-0.5 text-xs text-slate-500">
              Todos os horários usam o fuso local do estabelecimento.
            </p>
          </div>

          <div className="divide-y divide-white/5">
            {WEEKDAYS.map((day) => {
              const config = weekly[day.key];
              return (
                <div
                  key={day.key}
                  data-testid={`schedule-day-${day.key}`}
                  className="grid gap-4 px-4 py-4 sm:px-5 lg:grid-cols-[minmax(0,1.2fr)_170px_140px_140px_150px] lg:items-center"
                >
                  <div className="flex items-center justify-between gap-4 lg:block">
                    <div>
                      <p className="text-sm font-semibold text-slate-100">
                        {day.label}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {config
                          ? `Aberto · ${config.slot_minutes} min por slot`
                          : 'Fechado neste dia'}
                      </p>
                    </div>
                    <div className="lg:mt-2">
                      <Switch
                        checked={Boolean(config)}
                        onChange={(open) => toggleOpen(day.key, open)}
                        label="Aberto"
                        disabled={saving}
                      />
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor={`schedule-${day.key}-open`}
                      className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-slate-500"
                    >
                      Abertura
                    </label>
                    <Input
                      id={`schedule-${day.key}-open`}
                      type="time"
                      value={config?.open ?? ''}
                      disabled={!config || saving}
                      onChange={(event) =>
                        updateDay(day.key, { open: event.target.value })
                      }
                    />
                  </div>

                  <div>
                    <label
                      htmlFor={`schedule-${day.key}-close`}
                      className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-slate-500"
                    >
                      Fechamento
                    </label>
                    <Input
                      id={`schedule-${day.key}-close`}
                      type="time"
                      value={config?.close ?? ''}
                      disabled={!config || saving}
                      onChange={(event) =>
                        updateDay(day.key, { close: event.target.value })
                      }
                    />
                  </div>

                  <div>
                    <label
                      htmlFor={`schedule-${day.key}-slot`}
                      className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-slate-500"
                    >
                      Duração do slot
                    </label>
                    <Select
                      id={`schedule-${day.key}-slot`}
                      value={config?.slot_minutes ?? 60}
                      disabled={!config || saving}
                      onChange={(event) =>
                        updateDay(day.key, {
                          slot_minutes: Number(event.target.value),
                        })
                      }
                    >
                      {SLOT_DURATION_OPTIONS.map((minutes) => (
                        <option key={minutes} value={minutes}>
                          {minutes} min
                        </option>
                      ))}
                    </Select>
                  </div>

                  <div className="hidden text-right text-xs text-slate-500 lg:block">
                    {config
                      ? `${config.open} – ${config.close}`
                      : 'Sem grade'}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="space-y-4 border-t border-white/5 px-4 py-4 sm:px-5">
            {formError ? <InlineError message={formError} /> : null}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="max-w-xl text-xs leading-5 text-slate-500">
                A alteração será bloqueada se remover horários com reservas
                futuras. Cancele as partidas afetadas antes de salvar a nova
                grade.
              </p>
              <div className="flex gap-3">
                <Button
                  variant="outline"
                  onClick={handleReset}
                  disabled={saving || loading}
                >
                  Desfazer alterações
                </Button>
                <Button onClick={handleSave} loading={saving}>
                  <Save className="h-4 w-4" aria-hidden="true" />
                  Salvar grade
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
