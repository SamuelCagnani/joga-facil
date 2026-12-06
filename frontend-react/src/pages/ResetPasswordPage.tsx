import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { authApi } from '../lib/services';
import { getErrorMessage } from '../lib/api';
import { byteLength } from '../lib/format';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { AuthShell } from '../components/AuthShell';
import { Button } from '../components/Button';
import { Field, Input, PasswordInput } from '../components/Field';
import { InlineError } from '../components/States';

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const email = params.get('email') ?? '';
  const { updateSession } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!email) {
    return (
      <AuthShell
        eyebrow="Redefinição de senha"
        title="E-mail não informado"
        subtitle="Solicite um novo código de recuperação."
        footer={
          <p>
            <Link
              to="/esqueci-senha"
              className="font-semibold text-emerald-400 hover:text-emerald-300"
            >
              Recuperar senha
            </Link>
          </p>
        }
      >
        <p className="text-sm leading-6 text-slate-400">
          O endereço de e-mail é necessário para validar o código.
        </p>
      </AuthShell>
    );
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (code.trim().length !== 6) {
      setError('Informe o código de 6 dígitos.');
      return;
    }
    if (password.length < 8) {
      setError('A nova senha deve ter pelo menos 8 caracteres.');
      return;
    }
    if (byteLength(password) > 72) {
      setError('A nova senha deve ter no máximo 72 bytes.');
      return;
    }
    if (password !== confirmPassword) {
      setError('As senhas não coincidem.');
      return;
    }

    setSubmitting(true);
    try {
      const response = await authApi.resetPassword({
        email,
        code: code.trim(),
        password,
      });
      const user = updateSession(response);
      toast.success('Senha redefinida. Você já está autenticado.');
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

  return (
    <AuthShell
      eyebrow="Redefinição de senha"
      title="Defina uma nova senha"
      subtitle={`Informe o código enviado para ${email} e escolha a nova senha.`}
      footer={
        <p>
          <Link
            to="/esqueci-senha"
            className="font-semibold text-emerald-400 hover:text-emerald-300"
          >
            Reenviar código
          </Link>
          {' · '}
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
          label="Código de recuperação"
          htmlFor="reset-code"
          hint="O código expira em 15 minutos."
          required
        >
          <Input
            id="reset-code"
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

        <Field
          label="Nova senha"
          htmlFor="reset-password"
          hint="Mínimo de 8 caracteres."
          required
        >
          <PasswordInput
            id="reset-password"
            autoComplete="new-password"
            placeholder="Nova senha"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            disabled={submitting}
          />
        </Field>

        <Field
          label="Confirmar nova senha"
          htmlFor="reset-confirm-password"
          required
        >
          <PasswordInput
            id="reset-confirm-password"
            autoComplete="new-password"
            placeholder="Repita a nova senha"
            value={confirmPassword}
            onChange={(event) =>
              setConfirmPassword(event.target.value)
            }
            disabled={submitting}
          />
        </Field>

        <Button type="submit" fullWidth loading={submitting} size="lg">
          Redefinir senha
        </Button>
      </form>
    </AuthShell>
  );
}
