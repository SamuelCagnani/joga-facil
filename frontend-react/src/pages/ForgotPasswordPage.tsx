import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { authApi } from '../lib/services';
import { getErrorMessage } from '../lib/api';
import { useToast } from '../contexts/ToastContext';
import { AuthShell } from '../components/AuthShell';
import { Button } from '../components/Button';
import { Field, Input } from '../components/Field';
import { InlineError } from '../components/States';

export function ForgotPasswordPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const [email, setEmail] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (!email.trim()) {
      setError('Informe seu e-mail.');
      return;
    }

    setSubmitting(true);
    try {
      await authApi.forgotPassword({ email: email.trim() });
      toast.success(
        'Se o e-mail existir, enviamos um código de recuperação.',
      );
      navigate(
        `/redefinir-senha?email=${encodeURIComponent(email.trim())}`,
      );
    } catch (falha) {
      setError(getErrorMessage(falha));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      eyebrow="Recuperação de senha"
      title="Esqueceu sua senha?"
      subtitle="Informe seu e-mail. Se existir uma conta, enviaremos um código para redefinir a senha."
      footer={
        <p>
          Lembrou a senha?{' '}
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
          label="E-mail"
          htmlFor="forgot-email"
          hint="Enviaremos um código de 6 dígitos."
          required
        >
          <Input
            id="forgot-email"
            type="email"
            autoComplete="email"
            placeholder="voce@exemplo.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            disabled={submitting}
          />
        </Field>

        <Button type="submit" fullWidth loading={submitting} size="lg">
          Enviar código
        </Button>
      </form>
    </AuthShell>
  );
}
