import { useState } from 'react';
import type { FormEvent } from 'react';
import {
  Building2,
  MapPin,
  Pencil,
  Plus,
  Trash2,
} from 'lucide-react';
import type { Establishment, EstablishmentPayload } from '../../types';
import { establishmentsApi } from '../../lib/services';
import { getErrorMessage } from '../../lib/api';
import { useToast } from '../../contexts/ToastContext';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { Field, Input, Textarea } from '../../components/Field';
import { ConfirmDialog, Modal } from '../../components/Modal';
import {
  EmptyState,
  InlineError,
} from '../../components/States';

interface EstablishmentsSectionProps {
  establishments: Establishment[];
  isAdmin: boolean;
  onChanged: () => Promise<void> | void;
}

interface EstablishmentFormProps {
  establishment: Establishment | null;
  onClose: () => void;
  onSaved: () => Promise<void> | void;
}

function EstablishmentForm({
  establishment,
  onClose,
  onSaved,
}: EstablishmentFormProps) {
  const toast = useToast();
  const editing = Boolean(establishment);

  const [name, setName] = useState(establishment?.name ?? '');
  const [address, setAddress] = useState(establishment?.address ?? '');
  const [description, setDescription] = useState(
    establishment?.description ?? '',
  );
  const [errors, setErrors] = useState<{
    name?: string;
    address?: string;
  }>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    const nextErrors: typeof errors = {};
    if (name.trim().length < 2) {
      nextErrors.name = 'Informe um nome com pelo menos 2 caracteres.';
    }
    if (address.trim().length < 5) {
      nextErrors.address = 'Informe o endereço do estabelecimento.';
    }
    setErrors(nextErrors);

    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    const payload: EstablishmentPayload = {
      name: name.trim(),
      address: address.trim(),
      description: description.trim(),
    };

    setSaving(true);
    try {
      if (establishment) {
        await establishmentsApi.update(establishment.id, payload);
        toast.success('Estabelecimento atualizado.');
      } else {
        await establishmentsApi.create(payload);
        toast.success('Estabelecimento criado.');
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
        label="Nome do estabelecimento"
        htmlFor="establishment-name"
        error={errors.name}
        required
      >
        <Input
          id="establishment-name"
          placeholder="Arena Central"
          value={name}
          onChange={(event) => setName(event.target.value)}
          aria-invalid={Boolean(errors.name)}
        />
      </Field>

      <Field
        label="Endereço"
        htmlFor="establishment-address"
        error={errors.address}
        required
      >
        <Input
          id="establishment-address"
          placeholder="Rua, número, bairro e cidade"
          value={address}
          onChange={(event) => setAddress(event.target.value)}
          aria-invalid={Boolean(errors.address)}
        />
      </Field>

      <Field
        label="Descrição"
        htmlFor="establishment-description"
        hint="Opcional. Conte um pouco sobre a estrutura e os diferenciais."
      >
        <Textarea
          id="establishment-description"
          placeholder="Quadras cobertas, vestiários, estacionamento..."
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
      </Field>

      <div className="flex flex-wrap justify-end gap-3 pt-2">
        <Button variant="ghost" onClick={onClose} disabled={saving}>
          Cancelar
        </Button>
        <Button type="submit" loading={saving}>
          {editing ? 'Salvar alterações' : 'Criar estabelecimento'}
        </Button>
      </div>
    </form>
  );
}

export function EstablishmentsSection({
  establishments,
  isAdmin,
  onChanged,
}: EstablishmentsSectionProps) {
  const toast = useToast();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Establishment | null>(null);
  const [deleting, setDeleting] = useState<Establishment | null>(null);
  const [removing, setRemoving] = useState(false);

  const openCreate = () => {
    setEditing(null);
    setFormOpen(true);
  };

  const openEdit = (establishment: Establishment) => {
    setEditing(establishment);
    setFormOpen(true);
  };

  const handleDelete = async () => {
    if (!deleting) {
      return;
    }

    setRemoving(true);
    try {
      await establishmentsApi.remove(deleting.id);
      toast.success('Estabelecimento removido.');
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
            Estabelecimentos
          </p>
          <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
            Seus espaços
          </h2>
          <p className="mt-1.5 text-sm text-slate-400">
            {isAdmin
              ? 'Como administrador, você pode gerenciar todos os estabelecimentos.'
              : 'Cadastre e mantenha atualizadas as informações dos seus espaços.'}
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" aria-hidden="true" />
          Novo estabelecimento
        </Button>
      </div>

      {establishments.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {establishments.map((establishment) => (
            <article
              key={establishment.id}
              className="card flex flex-col p-5"
            >
              <div className="flex items-start justify-between gap-3">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                  <Building2 className="h-5 w-5" aria-hidden="true" />
                </span>
                <Badge tone="emerald">
                  {establishment.courts_count ?? 0}{' '}
                  {(establishment.courts_count ?? 0) === 1
                    ? 'quadra'
                    : 'quadras'}
                </Badge>
              </div>

              <div className="mt-4 flex-1">
                <h3 className="text-lg font-semibold text-white">
                  {establishment.name}
                </h3>
                <p className="mt-1.5 flex items-start gap-1.5 text-sm leading-6 text-slate-400">
                  <MapPin
                    className="mt-1 h-3.5 w-3.5 shrink-0"
                    aria-hidden="true"
                  />
                  {establishment.address}
                </p>
                {establishment.description ? (
                  <p className="mt-3 line-clamp-3 text-sm leading-6 text-slate-500">
                    {establishment.description}
                  </p>
                ) : null}
                {isAdmin ? (
                  <p className="mt-3 text-[11px] text-slate-600">
                    Dono: {establishment.owner_id}
                  </p>
                ) : null}
              </div>

              <div className="mt-5 flex items-center justify-end gap-2 border-t border-white/5 pt-4">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => openEdit(establishment)}
                  aria-label={`Editar ${establishment.name}`}
                >
                  <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                  Editar
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => setDeleting(establishment)}
                  aria-label={`Excluir ${establishment.name}`}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Excluir
                </Button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={<Building2 className="h-6 w-6" aria-hidden="true" />}
          title="Nenhum estabelecimento cadastrado"
          description="Crie seu primeiro estabelecimento para começar. Você pode ter vários estabelecimentos e quantas quadras precisar."
          action={
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Criar estabelecimento
            </Button>
          }
        />
      )}

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? 'Editar estabelecimento' : 'Novo estabelecimento'}
        description={
          editing
            ? 'Atualize as informações exibidas para os jogadores.'
            : 'Cadastre o espaço que vai receber suas quadras e horários.'
        }
      >
        <EstablishmentForm
          key={editing?.id ?? 'new-establishment'}
          establishment={editing}
          onClose={() => setFormOpen(false)}
          onSaved={onChanged}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        title="Excluir estabelecimento?"
        description={
          deleting
            ? `O estabelecimento “${deleting.name}” será removido. A exclusão será bloqueada se houver reservas futuras nas quadras deste estabelecimento; cancele essas partidas antes de continuar.`
            : ''
        }
        confirmLabel="Excluir"
        loading={removing}
      />
    </section>
  );
}
