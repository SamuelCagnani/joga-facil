import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertTriangle, ArrowLeft, LogIn } from 'lucide-react';
import { authApi } from '../lib/services';
import { getErrorMessage } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { buttonClasses } from '../components/Button';
import { LoadingState } from '../components/States';

const MENSAGENS: Record<string, string> = {
  email_exists:
    'Já existe uma conta com este e-mail usando senha. Entre com sua senha para continuar.',
  role_mismatch:
    'Sua conta já existe com outro papel. Peça a um administrador para alterar seu papel.',
  invalid_state:
    'A sessão de login com Google expirou. Tente novamente.',
  google_error:
    'Não foi possível concluir o login com Google. Tente novamente.',
  email_not_verified:
    'O e-mail da conta Google não está verificado.',
  not_configured:
    'O login com Google não está configurado no momento.',
  access_denied: 'Login com Google cancelado.',
};

export function OAuthCallbackPage() {
  const [params] = useSearchParams();
  const { updateSession } = useAuth();
  const navigate = useNavigate();
  const [erro, setErro] = useState<string | null>(null);
  const executado = useRef(false);

  const code = params.get('code');
  const error = params.get('error');

  useEffect(() => {
    if (executado.current) {
      return;
    }
    executado.current = true;

    if (error) {
      setErro(
        MENSAGENS[error] ??
          'Não foi possível concluir o login com Google.',
      );
      return;
    }

    if (!code) {
      setErro('Código de login ausente. Tente novamente.');
      return;
    }

    authApi
      .exchangeOAuth(code)
      .then((response) => {
        const user = updateSession(response);
        navigate(
          user.role === 'OWNER'
            ? '/painel'
            : user.role === 'ADMIN'
              ? '/admin'
              : '/',
          { replace: true },
        );
      })
      .catch((falha) => {
        setErro(getErrorMessage(falha));
      });
  }, [code, error, navigate, updateSession]);

  return (
    <div className="container-page flex min-h-[70vh] items-center justify-center py-16">
      <div className="card w-full max-w-lg p-8 text-center">
        {erro ? (
          <>
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-rose-400/20 bg-rose-500/10 text-rose-300">
              <AlertTriangle className="h-7 w-7" aria-hidden="true" />
            </span>
            <h1 className="mt-5 text-2xl font-bold tracking-tight text-white">
              Não foi possível entrar
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-400">{erro}</p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Link
                to="/login"
                className={buttonClasses('primary', 'md')}
              >
                <LogIn className="h-4 w-4" aria-hidden="true" />
                Ir para o login
              </Link>
              <Link
                to="/"
                className={buttonClasses('outline', 'md')}
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Voltar ao início
              </Link>
            </div>
          </>
        ) : (
          <LoadingState label="Conectando sua conta Google..." />
        )}
      </div>
    </div>
  );
}
