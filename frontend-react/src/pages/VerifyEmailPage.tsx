import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { authApi } from '../lib/services';
import { getErrorMessage } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { AuthShell } from '../components/AuthShell';
import { Button } from '../components/Button';
import { Field, Input } from '../components/Field';
import { InlineError } from '../components/States';

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const email = params.get('email') ?? '';
  const { updateSession } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) {
      return;
    }
    const timer = window.setTimeout(
      () => setCooldown((atual) => atual - 1),
      1000,
    );
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  if (!email) {
    return (
      <AuthShell
        eyebrow="Confirmação de e-mail"
        title="E-mail não informado"
        subtitle="Volte ao login ou crie sua conta novamente para receber o código."
        footer={
          <p>
            <Link
              to="/login"
              className="font-semibold text-emerald-400 hover:text-emerald-300"
            >
              Ir para o login
            </Link>
          </p>
        }
      >
        <p className="text-sm leading-6 text-slate-400">
          O endereço de e-mail é necessário para confirmar a conta.
        </p>
      </AuthShell>
    );
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (code.trim().length !== 6) {
      setError('Informe o código de 6 dígitos enviado por e-mail.');
      return;
    }

    setSubmitting(true);
    try {
      const response = await authApi.verifyEmail({
        email,
        code: code.trim(),
      });
      const user = updateSession(response);
      toast.success('E-mail confirmado. Bem-vindo ao JogaFácil!');
      navigate(
        user.role === 'OWNER'
          ? '/painel'
          : user.role === 'ADMIN'
            ? '/admin'
            : '/',
        { replace: true },
      );
    } catch (falha) {
      setError(getErrorMessage(falha));
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    setError(null);
    setResending(true);
    try {
      await authApi.resendVerification(email);
      toast.info(
        'Se o e-mail estiver pendente, enviamos um novo código.',
      );
      setCooldown(60);
    } catch (falha) {
      setError(getErrorMessage(falha));
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthShell
      eyebrow="Confirmação de e-mail"
      title="Confirme seu e-mail"
      subtitle={`Enviamos um código de 6 dígitos para ${email}. Verifique também a caixa de spam.`}
      footer={
        <p>
          Já confirmou?{' '}
          <Link
            to="/login"
            className="font-semibold text-emerald-400 hover:text-emerald-300"
          >
            Entrar
          </Link>
        </p>
      }
    >
      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        {error ? <InlineError message={error} /> : null}

        <Field
          label="Código de confirmação"
          htmlFor="verify-code"
          hint="O código expira em 15 minutos."
          required
        >
          <Input
            id="verify-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            placeholder="000000"
            value={code}
            onChange={(event) =>
              setCode(event.target.value.replace(/\D/g, ''))
            }
            disabled={submitting}
          />
        </Field>

        <Button type="submit" fullWidth loading={submitting} size="lg">
          Confirmar e-mail
        </Button>

        <Button
          type="button"
          variant="outline"
          fullWidth
          loading={resending}
          disabled={submitting || resending || cooldown > 0}
          onClick={handleResend}
        >
          {cooldown > 0
            ? `Reenviar em ${cooldown}s`
            : 'Reenviar código'}
        </Button>
      </form>
    </AuthShell>
  );
}
