import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import type { RegisterRole } from '../types';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { getErrorMessage } from '../lib/api';
import { byteLength } from '../lib/format';
import { AuthShell } from '../components/AuthShell';
import { Button } from '../components/Button';
import { Field, Input, PasswordInput } from '../components/Field';
import { OAuthButtons } from '../components/OAuthButtons';
import { InlineError } from '../components/States';

interface FormErrors {
  name?: string;
  email?: string;
  password?: string;
  confirmPassword?: string;
}

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function RegisterPage({ role }: { role: RegisterRole }) {
  const { user, register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const isOwner = role === 'OWNER';

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return (
      <Navigate
        to={isOwner && user.role === 'OWNER' ? '/painel' : '/'}
        replace
      />
    );
  }

  const validate = () => {
    const nextErrors: FormErrors = {};

    if (name.trim().length < 2) {
      nextErrors.name = 'Informe seu nome completo.';
    }
    if (!email.trim()) {
      nextErrors.email = 'Informe seu e-mail.';
    } else if (!emailPattern.test(email.trim())) {
      nextErrors.email = 'Informe um e-mail válido.';
    }
    if (!password) {
      nextErrors.password = 'Crie uma senha.';
    } else if (password.length < 8) {
      nextErrors.password = 'A senha deve ter pelo menos 8 caracteres.';
    } else if (byteLength(password) > 72) {
      nextErrors.password = 'A senha deve ter no máximo 72 bytes.';
    }
    if (confirmPassword !== password) {
      nextErrors.confirmPassword = 'As senhas não coincidem.';
    }

    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    if (!validate()) {
      return;
    }

    setSubmitting(true);
    try {
      const result = await register({
        name: name.trim(),
        email: email.trim(),
        password,
        role,
      });

      if ('requires_verification' in result) {
        toast.success(
          'Conta criada. Confirme seu e-mail para ativar o acesso.',
        );
        navigate(
          `/verificar-email?email=${encodeURIComponent(result.email)}`,
          { replace: true },
        );
        return;
      }

      const firstName = result.name.split(' ')[0];
      toast.success(
        isOwner
          ? `Conta de dono criada. Bem-vindo, ${firstName}!`
          : `Conta criada. Bem-vindo ao JogaFácil, ${firstName}!`,
      );
      navigate(isOwner ? '/painel' : '/', { replace: true });
    } catch (error) {
      setServerError(getErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      eyebrow={isOwner ? 'Para donos de estabelecimento' : 'Comece a jogar'}
      title={isOwner ? 'Crie sua conta de dono' : 'Crie sua conta'}
      subtitle={
        isOwner
          ? 'Crie sua conta agora. No painel, você cadastra um ou mais estabelecimentos e quantas quadras precisar.'
          : 'Encontre quadras, reserve horários e entre em partidas abertas.'
      }
      variant={isOwner ? 'owner' : 'player'}
      footer={
        <div className="space-y-2">
          <p>
            Já tem uma conta?{' '}
            <Link
              to="/login"
              className="font-semibold text-emerald-400 transition hover:text-emerald-300"
            >
              Entrar
            </Link>
          </p>
          <p>
            {isOwner ? (
              <>
                Quer só jogar?{' '}
                <Link
                  to="/cadastro"
                  className="font-semibold text-emerald-400 transition hover:text-emerald-300"
                >
                  Criar conta de jogador
                </Link>
              </>
            ) : (
              <>
                É dono de estabelecimento?{' '}
                <Link
                  to="/cadastro-dono"
                  className="font-semibold text-emerald-400 transition hover:text-emerald-300"
                >
                  Crie sua conta de dono
                </Link>
              </>
            )}
          </p>
        </div>
      }
    >
      <OAuthButtons
        role={role}
        label={
          isOwner
            ? 'Criar conta de dono com Google'
            : 'Criar conta com Google'
        }
      />
      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        {serverError ? <InlineError message={serverError} /> : null}

        <Field label="Nome completo" htmlFor="register-name" error={errors.name} required>
          <Input
            id="register-name"
            autoComplete="name"
            placeholder="Seu nome"
            value={name}
            onChange={(event) => setName(event.target.value)}
            aria-invalid={Boolean(errors.name)}
          />
        </Field>

        <Field label="E-mail" htmlFor="register-email" error={errors.email} required>
          <Input
            id="register-email"
            type="email"
            autoComplete="email"
            placeholder="voce@exemplo.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            aria-invalid={Boolean(errors.email)}
          />
        </Field>

        <Field
          label="Senha"
          htmlFor="register-password"
          error={errors.password}
          hint="Mínimo de 8 caracteres."
          required
        >
          <PasswordInput
            id="register-password"
            autoComplete="new-password"
            placeholder="Crie uma senha"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={Boolean(errors.password)}
          />
        </Field>

        <Field
          label="Confirmar senha"
          htmlFor="register-confirm"
          error={errors.confirmPassword}
          required
        >
          <PasswordInput
            id="register-confirm"
            autoComplete="new-password"
            placeholder="Repita a senha"
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            aria-invalid={Boolean(errors.confirmPassword)}
          />
        </Field>

        {isOwner ? (
          <p className="rounded-xl border border-sky-400/15 bg-sky-500/5 px-3.5 py-3 text-xs leading-5 text-sky-200/80">
            Próximo passo: após criar a conta, cadastre no painel seus
            estabelecimentos, quadras e horários. Você pode ter vários
            estabelecimentos e quantas quadras precisar.
          </p>
        ) : null}

        <Button type="submit" fullWidth loading={submitting} size="lg">
          {submitting
            ? 'Criando conta...'
            : isOwner
              ? 'Criar conta de dono'
              : 'Criar minha conta'}
        </Button>
      </form>
    </AuthShell>
  );
}
