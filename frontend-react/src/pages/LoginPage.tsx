import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { getErrorMessage } from '../lib/api';
import { AuthShell } from '../components/AuthShell';
import { Button } from '../components/Button';
import { Field, Input, PasswordInput } from '../components/Field';
import { OAuthButtons } from '../components/OAuthButtons';
import { InlineError } from '../components/States';

interface FormErrors {
  email?: string;
  password?: string;
}

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function LoginPage() {
  const { user, login, notice, clearNotice } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const from = (location.state as { from?: string } | null)?.from;

  const homeForRole = (role: string) =>
    role === 'OWNER' ? '/painel' : role === 'ADMIN' ? '/admin' : '/';

  if (user) {
    return <Navigate to={from || homeForRole(user.role)} replace />;
  }

  const validate = () => {
    const nextErrors: FormErrors = {};
    if (!email.trim()) {
      nextErrors.email = 'Informe seu e-mail.';
    } else if (!emailPattern.test(email.trim())) {
      nextErrors.email = 'Informe um e-mail válido.';
    }
    if (!password) {
      nextErrors.password = 'Informe sua senha.';
    }
    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);
    clearNotice();

    if (!validate()) {
      return;
    }

    setSubmitting(true);
    try {
      const loggedUser = await login({
        email: email.trim(),
        password,
      });

      if ('requires_verification' in loggedUser) {
        toast.info('Confirme seu e-mail para entrar.');
        navigate(
          `/verificar-email?email=${encodeURIComponent(loggedUser.email)}`,
        );
        return;
      }

      const firstName = loggedUser.name.split(' ')[0];
      toast.success(`Bem-vindo de volta, ${firstName}!`);
      navigate(from || homeForRole(loggedUser.role), { replace: true });
    } catch (error) {
      setServerError(getErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      eyebrow="Bem-vindo de volta"
      title="Entre na sua conta"
      subtitle="Acompanhe suas partidas, horários e o painel do seu estabelecimento."
      footer={
        <div className="space-y-2">
          <p>
            Ainda não tem uma conta?{' '}
            <Link
              to="/cadastro"
              className="font-semibold text-emerald-400 transition hover:text-emerald-300"
            >
              Criar conta de jogador
            </Link>
          </p>
          <p>
            É dono de estabelecimento?{' '}
            <Link
              to="/cadastro-dono"
              className="font-semibold text-emerald-400 transition hover:text-emerald-300"
            >
              Crie sua conta de dono
            </Link>
          </p>
        </div>
      }
    >
      <OAuthButtons label="Entrar com Google" />
      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        {notice ? <InlineError message={notice} /> : null}
        {serverError ? <InlineError message={serverError} /> : null}

        <Field label="E-mail" htmlFor="login-email" error={errors.email} required>
          <Input
            id="login-email"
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
          htmlFor="login-password"
          error={errors.password}
          required
        >
          <PasswordInput
            id="login-password"
            autoComplete="current-password"
            placeholder="Sua senha"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={Boolean(errors.password)}
          />
        </Field>

        <div className="flex justify-end">
          <Link
            to="/esqueci-senha"
            className="text-xs font-semibold text-emerald-400 transition hover:text-emerald-300"
          >
            Esqueci minha senha
          </Link>
        </div>

        <Button type="submit" fullWidth loading={submitting} size="lg">
          {submitting ? 'Entrando...' : 'Entrar'}
        </Button>
      </form>
    </AuthShell>
  );
}
