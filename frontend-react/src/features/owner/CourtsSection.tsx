import { useId, useState } from 'react';
import type { FormEvent } from 'react';
import { Goal, Pencil, Plus, Trash2 } from 'lucide-react';
import type { Court, Establishment } from '../../types';
import { courtsApi } from '../../lib/services';
import { getErrorMessage } from '../../lib/api';
import { formatCurrency, sportLabel } from '../../lib/format';
import { SPORT_SUGGESTIONS } from '../../lib/constants';
import { useToast } from '../../contexts/ToastContext';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { Field, Input, Select } from '../../components/Field';
import { ConfirmDialog, Modal } from '../../components/Modal';
import { EmptyState, InlineError } from '../../components/States';

interface CourtsSectionProps {
  courts: Court[];
  establishments: Establishment[];
  onChanged: () => Promise<void> | void;
}

interface CourtFormProps {
  court: Court | null;
  establishments: Establishment[];
  onClose: () => void;
  onSaved: () => Promise<void> | void;
}

function CourtForm({
  court,
  establishments,
  onClose,
  onSaved,
}: CourtFormProps) {
  const toast = useToast();
  const listId = useId();
  const editing = Boolean(court);

  const [establishmentId, setEstablishmentId] = useState(
    court?.establishment_id ?? establishments[0]?.id ?? '',
  );
  const [name, setName] = useState(court?.name ?? '');
  const [sport, setSport] = useState(court?.sport ?? 'Society');
  const [price, setPrice] = useState(
    court ? String(court.price_per_hour) : '100',
  );
  const [errors, setErrors] = useState<{
    establishmentId?: string;
    name?: string;
    sport?: string;
    price?: string;
  }>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    const parsedPrice = Number(price);
    const nextErrors: typeof errors = {};

    if (!establishmentId) {
      nextErrors.establishmentId = 'Selecione um estabelecimento.';
    }
    if (name.trim().length < 2) {
      nextErrors.name = 'Informe o nome da quadra.';
    }
    if (!sport.trim()) {
      nextErrors.sport = 'Informe o esporte principal da quadra.';
    }
    if (!price.trim() || !Number.isFinite(parsedPrice) || parsedPrice < 0) {
      nextErrors.price = 'Informe um valor por hora válido.';
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    setSaving(true);
    try {
      if (court) {
        await courtsApi.update(court.id, {
          name: name.trim(),
          sport: sport.trim(),
          price_per_hour: parsedPrice,
        });
        toast.success('Quadra atualizada.');
      } else {
        await courtsApi.create({
          establishment_id: establishmentId,
          name: name.trim(),
          sport: sport.trim(),
          price_per_hour: parsedPrice,
        });
        toast.success('Quadra criada.');
      }
      await onSaved();
      onClose();
    } catch (error) {
      setServerError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-4" onSubmit={handleSubmit} noValidate>
      {serverError ? <InlineError message={serverError} /> : null}

      <Field
        label="Estabelecimento"
        htmlFor="court-establishment"
        error={errors.establishmentId}
        hint={
          editing
            ? 'O estabelecimento não pode ser alterado depois da criação.'
            : undefined
        }
        required
      >
        <Select
          id="court-establishment"
          value={establishmentId}
          disabled={editing || saving}
          onChange={(event) => setEstablishmentId(event.target.value)}
          aria-invalid={Boolean(errors.establishmentId)}
        >
          <option value="">Selecione</option>
          {establishments.map((establishment) => (
            <option key={establishment.id} value={establishment.id}>
              {establishment.name}
            </option>
          ))}
        </Select>
      </Field>

      <Field
        label="Nome da quadra"
        htmlFor="court-name"
        error={errors.name}
        required
      >
        <Input
          id="court-name"
          placeholder="Quadra Society 1"
          value={name}
          onChange={(event) => setName(event.target.value)}
          aria-invalid={Boolean(errors.name)}
        />
      </Field>

      <Field
        label="Esporte"
        htmlFor="court-sport"
        error={errors.sport}
        hint="Você pode digitar um esporte ou escolher uma sugestão."
        required
      >
        <Input
          id="court-sport"
          list={listId}
          placeholder="Society"
          value={sport}
          onChange={(event) => setSport(event.target.value)}
          aria-invalid={Boolean(errors.sport)}
        />
        <datalist id={listId}>
          {SPORT_SUGGESTIONS.map((suggestion) => (
            <option key={suggestion} value={suggestion} />
          ))}
        </datalist>
      </Field>

      <Field
        label="Preço por hora (R$)"
        htmlFor="court-price"
        error={errors.price}
        required
      >
        <Input
          id="court-price"
          type="number"
          min="0"
          step="0.01"
          inputMode="decimal"
          placeholder="100,00"
          value={price}
          onChange={(event) => setPrice(event.target.value)}
          aria-invalid={Boolean(errors.price)}
        />
      </Field>

      <div className="flex flex-wrap justify-end gap-3 pt-2">
        <Button variant="ghost" onClick={onClose} disabled={saving}>
          Cancelar
        </Button>
        <Button type="submit" loading={saving}>
          {editing ? 'Salvar alterações' : 'Criar quadra'}
        </Button>
      </div>
    </form>
  );
}

export function CourtsSection({
  courts,
  establishments,
  onChanged,
}: CourtsSectionProps) {
  const toast = useToast();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Court | null>(null);
  const [deleting, setDeleting] = useState<Court | null>(null);
  const [removing, setRemoving] = useState(false);

  const openCreate = () => {
    setEditing(null);
    setFormOpen(true);
  };

  const openEdit = (court: Court) => {
    setEditing(court);
    setFormOpen(true);
  };

  const handleDelete = async () => {
    if (!deleting) {
      return;
    }

    setRemoving(true);
    try {
      await courtsApi.remove(deleting.id);
      toast.success('Quadra removida.');
      setDeleting(null);
      await onChanged();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setRemoving(false);
    }
  };

  return (
    <section>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-400">
            Quadras
          </p>
          <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
            Suas quadras
          </h2>
          <p className="mt-1.5 text-sm text-slate-400">
            Cadastre quadras vinculadas aos seus estabelecimentos.
          </p>
        </div>
        <Button
          onClick={openCreate}
          disabled={establishments.length === 0}
          title={
            establishments.length === 0
              ? 'Crie um estabelecimento antes de cadastrar uma quadra'
              : undefined
          }
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Nova quadra
        </Button>
      </div>

      {establishments.length === 0 ? (
        <EmptyState
          icon={<Goal className="h-6 w-6" aria-hidden="true" />}
          title="Crie um estabelecimento primeiro"
          description="Toda quadra precisa estar vinculada a um estabelecimento. Cadastre um espaço na aba Estabelecimentos."
        />
      ) : courts.length === 0 ? (
        <EmptyState
          icon={<Goal className="h-6 w-6" aria-hidden="true" />}
          title="Nenhuma quadra cadastrada"
          description="Adicione a primeira quadra para começar a montar a grade de horários."
          action={
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Criar quadra
            </Button>
          }
        />
      ) : (
        <>
          <div className="card hidden overflow-hidden md:block">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-white/5 text-[11px] uppercase tracking-[0.12em] text-slate-500">
                <tr>
                  <th className="px-5 py-3.5 font-semibold">Quadra</th>
                  <th className="px-5 py-3.5 font-semibold">Estabelecimento</th>
                  <th className="px-5 py-3.5 font-semibold">Esporte</th>
                  <th className="px-5 py-3.5 text-right font-semibold">
                    Preço/hora
                  </th>
                  <th className="px-5 py-3.5 text-right font-semibold">
                    Ações
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {courts.map((court) => (
                  <tr
                    key={court.id}
                    className="transition hover:bg-white/[0.02]"
                  >
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                          <Goal className="h-4 w-4" aria-hidden="true" />
                        </span>
                        <span className="font-semibold text-slate-100">
                          {court.name}
                        </span>
                      </div>
                    </td>
                    <td className="px-5 py-4 text-slate-400">
                      {court.establishment_name}
                    </td>
                    <td className="px-5 py-4">
                      <Badge tone="emerald">{sportLabel(court.sport)}</Badge>
                    </td>
                    <td className="px-5 py-4 text-right font-semibold text-emerald-300">
                      {formatCurrency(court.price_per_hour)}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex justify-end gap-2">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => openEdit(court)}
                          aria-label={`Editar ${court.name}`}
                        >
                          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => setDeleting(court)}
                          aria-label={`Excluir ${court.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-4 md:hidden">
            {courts.map((court) => (
              <article key={court.id} className="card p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-emerald-400/80">
                      {court.establishment_name}
                    </p>
                    <h3 className="mt-1 text-base font-semibold text-white">
                      {court.name}
                    </h3>
                  </div>
                  <Badge tone="emerald">{sportLabel(court.sport)}</Badge>
                </div>
                <div className="mt-3 flex items-center justify-between gap-3">
                  <span className="text-sm font-semibold text-emerald-300">
                    {formatCurrency(court.price_per_hour)}
                    <span className="ml-1 text-xs font-normal text-slate-500">
                      /hora
                    </span>
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => openEdit(court)}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                      Editar
                    </Button>
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => setDeleting(court)}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Excluir
                    </Button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </>
      )}

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? 'Editar quadra' : 'Nova quadra'}
        description={
          editing
            ? 'Atualize os dados da quadra exibidos para os jogadores.'
            : 'Vincule a quadra a um estabelecimento e informe o esporte principal.'
        }
      >
        <CourtForm
          key={editing?.id ?? 'new-court'}
          court={editing}
          establishments={establishments}
          onClose={() => setFormOpen(false)}
          onSaved={onChanged}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        title="Excluir quadra?"
        description={
          deleting
            ? `A quadra “${deleting.name}” será removida. A exclusão será bloqueada se houver reservas futuras; cancele essas partidas antes de continuar.`
            : ''
        }
        confirmLabel="Excluir"
        loading={removing}
      />
    </section>
  );
}
