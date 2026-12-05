import { useId, useState } from 'react';
import type { FormEvent } from 'react';
import { CalendarDays, Clock3, Goal, MapPin } from 'lucide-react';
import type {
  AvailabilitySlot,
  Court,
  Match,
} from '../../types';
import { matchesApi } from '../../lib/services';
import { ApiError, getErrorMessage } from '../../lib/api';
import { formatLongDate } from '../../lib/format';
import { Button } from '../../components/Button';
import { Field, Input } from '../../components/Field';
import { Modal } from '../../components/Modal';
import { InlineError } from '../../components/States';

interface CreateMatchModalProps {
  court: Court;
  date: string;
  slot: AvailabilitySlot;
  onClose: () => void;
  onCreated: (match: Match) => void;
  onSlotConflict: () => void;
}

interface FormErrors {
  title?: string;
  maxPlayers?: string;
  price?: string;
}

export function CreateMatchModal({
  court,
  date,
  slot,
  onClose,
  onCreated,
  onSlotConflict,
}: CreateMatchModalProps) {
  const formId = useId();
  const [title, setTitle] = useState('Pelada');
  const [maxPlayers, setMaxPlayers] = useState('10');
  const [price, setPrice] = useState('0');
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleClose = () => {
    if (!submitting) {
      onClose();
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    const trimmedTitle = title.trim();
    const players = Number(maxPlayers);
    const priceValue = Number(price);
    const nextErrors: FormErrors = {};

    if (trimmedTitle.length < 2) {
      nextErrors.title = 'Informe um título com pelo menos 2 caracteres.';
    }
    if (!Number.isInteger(players) || players < 2) {
      nextErrors.maxPlayers = 'Informe no mínimo 2 jogadores.';
    }
    if (price.trim() === '' || !Number.isFinite(priceValue) || priceValue < 0) {
      nextErrors.price = 'Informe um valor válido a partir de 0.';
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    setSubmitting(true);
    try {
      const match = await matchesApi.create({
        court_id: court.id,
        title: trimmedTitle,
        date,
        start_time: slot.start,
        end_time: slot.end,
        max_players: players,
        price_per_player: priceValue,
      });
      onCreated(match);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setServerError(
          'Este horário já foi ocupado por outra partida. Atualize a disponibilidade e escolha outro horário.',
        );
        onSlotConflict();
      } else if (error instanceof ApiError && error.status === 400) {
        setServerError(
          'Não foi possível criar a partida: o horário está fora da grade de funcionamento da quadra.',
        );
      } else {
        setServerError(getErrorMessage(error));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open
      onClose={handleClose}
      title="Criar partida"
      description="Reserve este horário e abra a partida para novos jogadores."
      footer={
        <>
          <Button
            variant="ghost"
            onClick={handleClose}
            disabled={submitting}
          >
            Cancelar
          </Button>
          <Button
            type="submit"
            form={formId}
            loading={submitting}
          >
            Criar partida
          </Button>
        </>
      }
    >
      <form
        id={formId}
        className="space-y-4"
        onSubmit={handleSubmit}
        noValidate
      >
        <div className="rounded-2xl border border-emerald-400/15 bg-emerald-500/5 p-4">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-emerald-400/20 bg-emerald-500/10 text-emerald-300">
              <Goal className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-emerald-400/80">
                {court.establishment_name}
              </p>
              <p className="mt-0.5 font-semibold text-white">{court.name}</p>
              <p className="mt-1 flex items-start gap-1.5 text-xs leading-5 text-slate-500">
                <MapPin
                  className="mt-0.5 h-3 w-3 shrink-0"
                  aria-hidden="true"
                />
                {court.address}
              </p>
            </div>
          </div>

          <dl className="mt-4 grid gap-3 border-t border-white/5 pt-3 sm:grid-cols-2">
            <div>
              <dt className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                <CalendarDays className="h-3 w-3" aria-hidden="true" />
                Data
              </dt>
              <dd className="mt-1 text-sm font-medium text-slate-200">
                {formatLongDate(date)}
              </dd>
            </div>
            <div>
              <dt className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                <Clock3 className="h-3 w-3" aria-hidden="true" />
                Horário
              </dt>
              <dd className="mt-1 text-sm font-medium text-slate-200">
                {slot.start} – {slot.end}
              </dd>
            </div>
          </dl>
        </div>

        {serverError ? <InlineError message={serverError} /> : null}

        <Field
          label="Título da partida"
          htmlFor="create-match-title"
          error={errors.title}
          required
        >
          <Input
            id="create-match-title"
            placeholder="Pelada de quinta"
            value={title}
            disabled={submitting}
            onChange={(event) => setTitle(event.target.value)}
            aria-invalid={Boolean(errors.title)}
          />
        </Field>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Máximo de jogadores"
            htmlFor="create-match-max-players"
            error={errors.maxPlayers}
            hint="Mínimo de 2 jogadores."
            required
          >
            <Input
              id="create-match-max-players"
              type="number"
              min="2"
              step="1"
              inputMode="numeric"
              value={maxPlayers}
              disabled={submitting}
              onChange={(event) => setMaxPlayers(event.target.value)}
              aria-invalid={Boolean(errors.maxPlayers)}
            />
          </Field>

          <Field
            label="Preço por jogador (R$)"
            htmlFor="create-match-price"
            error={errors.price}
            hint="Use 0 para uma partida gratuita."
            required
          >
            <Input
              id="create-match-price"
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={price}
              disabled={submitting}
              onChange={(event) => setPrice(event.target.value)}
              aria-invalid={Boolean(errors.price)}
            />
          </Field>
        </div>

        <p className="text-xs leading-5 text-slate-500">
          Ao criar a partida, você será o organizador e sua vaga já ficará
          confirmada.
        </p>
      </form>
    </Modal>
  );
}
