import { useState } from 'react';
import type { FormEvent } from 'react';
import { KeyRound, ShieldCheck, UserRound } from 'lucide-react';
import type { UpdateProfilePayload } from '../types';
import { authApi } from '../lib/services';
import { getErrorMessage } from '../lib/api';
import { byteLength } from '../lib/format';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { RoleBadge } from '../components/Badge';
import { Button } from '../components/Button';
import { Field, Input, PasswordInput } from '../components/Field';
import { PageHeader } from '../components/PageHeader';
import { InlineError } from '../components/States';
import { UserAvatar } from '../components/UserAvatar';

interface FormErrors {
  name?: string;
  password?: string;
  confirmPassword?: string;
}

export function ProfilePage() {
  const { user, updateSession } = useAuth();
  const toast = useToast();

  const [name, setName] = useState(user?.name ?? '');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  if (!user) {
    return null;
  }

  const passwordChanged = password.length > 0 || confirmPassword.length > 0;
  const dirty = name.trim() !== user.name || passwordChanged;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    const nextErrors: FormErrors = {};
    const trimmedName = name.trim();

    if (trimmedName.length < 2) {
      nextErrors.name = 'Informe um nome com pelo menos 2 caracteres.';
    }

    if (passwordChanged) {
      if (!password) {
        nextErrors.password = 'Informe a nova senha.';
      } else if (password.length < 8) {
        nextErrors.password = 'A nova senha deve ter pelo menos 8 caracteres.';
      } else if (byteLength(password) > 72) {
        nextErrors.password = 'A nova senha deve ter no máximo 72 bytes.';
      }
      if (confirmPassword !== password) {
        nextErrors.confirmPassword = 'As senhas não coincidem.';
      }
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    if (!dirty) {
      toast.info('Nenhuma alteração para salvar.');
      return;
    }

    const payload: UpdateProfilePayload = {};
    if (trimmedName !== user.name) {
      payload.name = trimmedName;
    }
    if (password) {
      payload.password = password;
    }

    if (Object.keys(payload).length === 0) {
      toast.info('Nenhuma alteração para salvar.');
      return;
    }

    setSaving(true);
    try {
      const response = await authApi.updateProfile(payload);
      updateSession(response);
      setName(response.user.name);
      setPassword('');
      setConfirmPassword('');
      setErrors({});
      toast.success(
        payload.password
          ? 'Perfil atualizado e nova senha ativada.'
          : 'Perfil atualizado.',
      );
    } catch (updateError) {
      setServerError(getErrorMessage(updateError));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Conta"
        title="Meu perfil"
        description="Atualize seu nome e, se quiser, defina uma nova senha de acesso."
      />

      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <section className="card min-w-0 p-5 sm:p-6">
          <form className="space-y-5" onSubmit={handleSubmit} noValidate>
            {serverError ? <InlineError message={serverError} /> : null}

            <Field
              label="Nome completo"
              htmlFor="profile-name"
              error={errors.name}
              hint="Este nome aparece para organizadores e participantes das partidas."
              required
            >
              <Input
                id="profile-name"
                autoComplete="name"
                placeholder="Seu nome"
                value={name}
                disabled={saving}
                onChange={(event) => setName(event.target.value)}
                aria-invalid={Boolean(errors.name)}
              />
            </Field>

            <div className="border-t border-white/5 pt-5">
              <div className="flex items-start gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                  <KeyRound className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-sm font-semibold text-white">
                    Alterar senha
                  </h2>
                  <p className="mt-0.5 text-xs leading-5 text-slate-500">
                    Deixe os campos em branco para manter a senha atual. Ao
                    alterar, um novo token de acesso será emitido.
                  </p>
                </div>
              </div>

              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <Field
                  label="Nova senha"
                  htmlFor="profile-password"
                  error={errors.password}
                  hint="Mínimo de 8 caracteres."
                >
                  <PasswordInput
                    id="profile-password"
                    autoComplete="new-password"
                    placeholder="Nova senha"
                    value={password}
                    disabled={saving}
                    onChange={(event) => setPassword(event.target.value)}
                    aria-invalid={Boolean(errors.password)}
                  />
                </Field>

                <Field
                  label="Confirmar nova senha"
                  htmlFor="profile-confirm-password"
                  error={errors.confirmPassword}
                >
                  <PasswordInput
                    id="profile-confirm-password"
                    autoComplete="new-password"
                    placeholder="Repita a nova senha"
                    value={confirmPassword}
                    disabled={saving}
                    onChange={(event) =>
                      setConfirmPassword(event.target.value)
                    }
                    aria-invalid={Boolean(errors.confirmPassword)}
                  />
                </Field>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 border-t border-white/5 pt-5">
              <p className="max-w-sm text-xs leading-5 text-slate-500">
                Alterações no perfil são aplicadas imediatamente à sua sessão.
              </p>
              <Button
                type="submit"
                loading={saving}
                disabled={!dirty}
              >
                Salvar alterações
              </Button>
            </div>
          </form>
        </section>

        <aside className="card h-fit min-w-0 p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <UserAvatar name={user.name} size="lg" />
            <div className="min-w-0">
              <p className="truncate text-lg font-semibold text-white">
                {user.name}
              </p>
              <p className="truncate text-xs text-slate-500">{user.email}</p>
            </div>
          </div>

          <div className="mt-4">
            <RoleBadge role={user.role} />
          </div>

          <ul className="mt-6 space-y-3 border-t border-white/5 pt-4 text-xs leading-5 text-slate-500">
            <li className="flex items-start gap-2">
              <UserRound
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400"
                aria-hidden="true"
              />
              O nome atualizado aparece nas partidas e reservas.
            </li>
            <li className="flex items-start gap-2">
              <ShieldCheck
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400"
                aria-hidden="true"
              />
              A troca de senha invalida o token anterior e usa o novo token
              retornado pela API.
            </li>
          </ul>
        </aside>
      </div>
    </div>
  );
}
