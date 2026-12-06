import { useEffect, useState } from 'react';
import {
  Link,
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from 'react-router-dom';
import {
  CalendarDays,
  Goal,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  ShieldCheck,
  UserCog,
  X,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { cn } from '../lib/cn';
import { roleLabel } from '../lib/format';
import { buttonClasses } from './Button';
import { UserAvatar } from './UserAvatar';

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
  icon?: typeof CalendarDays;
}

function navLinkClass(isActive: boolean) {
  return cn(
    'rounded-lg px-3 py-2 text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50',
    isActive
      ? 'bg-emerald-500/10 text-emerald-300'
      : 'text-slate-300 hover:bg-white/5 hover:text-white',
  );
}

export function Layout() {
  const { user, logout } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname, location.search]);

  const links: NavItem[] = [
    { to: '/', label: 'Início', end: true },
    { to: '/quadras', label: 'Quadras' },
    { to: '/partidas', label: 'Partidas' },
  ];

  if (user) {
    links.push({ to: '/minhas-partidas', label: 'Minhas partidas' });
  }
  if (user && (user.role === 'OWNER' || user.role === 'ADMIN')) {
    links.push({
      to: '/painel',
      label: 'Painel',
      icon: LayoutDashboard,
    });
  }
  if (user?.role === 'ADMIN') {
    links.push({ to: '/admin', label: 'Admin', icon: ShieldCheck });
  }

  const handleLogout = () => {
    logout();
    setMobileOpen(false);
    toast.info('Você saiu da sua conta.');
    navigate('/');
  };

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#conteudo"
        className="sr-only fixed left-4 top-4 z-[100] rounded-lg bg-emerald-400 px-4 py-2 text-sm font-semibold text-emerald-950 focus:not-sr-only"
      >
        Pular para o conteúdo
      </a>

      <header className="sticky top-0 z-50 border-b border-white/5 bg-night-950/80 backdrop-blur-xl">
        <div className="container-page">
          <div className="flex h-16 items-center justify-between gap-4">
            <Link
              to="/"
              className="flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500 text-emerald-950 shadow-lg shadow-emerald-500/20">
                <Goal className="h-5 w-5" aria-hidden="true" />
              </span>
              <span className="text-lg font-bold tracking-tight text-white">
                Joga<span className="text-emerald-400">Fácil</span>
              </span>
            </Link>

            <nav
              className="hidden items-center gap-1 md:flex"
              aria-label="Navegação principal"
            >
              {links.map((link) => (
                <NavLink
                  key={link.to}
                  to={link.to}
                  end={link.end}
                  className={({ isActive }) => navLinkClass(isActive)}
                >
                  {link.label}
                </NavLink>
              ))}
            </nav>

            <div className="hidden items-center gap-3 md:flex">
              {user ? (
                <>
                  <Link
                    to="/minhas-partidas"
                    className="flex items-center gap-2.5 rounded-xl border border-transparent px-2 py-1.5 transition hover:border-white/10 hover:bg-white/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50"
                  >
                    <UserAvatar name={user.name} size="sm" />
                    <span className="max-w-[9rem]">
                      <span className="block truncate text-sm font-semibold text-slate-100">
                        {user.name}
                      </span>
                      <span className="block truncate text-[10px] font-medium uppercase tracking-wide text-slate-500">
                        {user.role === 'OWNER' ? 'Dono' : roleLabel(user.role)}
                      </span>
                    </span>
                  </Link>
                  <Link
                    to="/perfil"
                    className="rounded-lg p-2 text-slate-400 transition hover:bg-white/5 hover:text-emerald-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50"
                    aria-label="Meu perfil"
                    title="Meu perfil"
                  >
                    <UserCog className="h-4 w-4" aria-hidden="true" />
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-lg p-2 text-slate-400 transition hover:bg-rose-500/10 hover:text-rose-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400/50"
                    aria-label="Sair da conta"
                    title="Sair da conta"
                  >
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                  </button>
                </>
              ) : (
                <>
                  <Link
                    to="/login"
                    className={buttonClasses('ghost', 'sm')}
                  >
                    Entrar
                  </Link>
                  <Link
                    to="/cadastro"
                    className={buttonClasses('primary', 'sm')}
                  >
                    Criar conta
                  </Link>
                </>
              )}
            </div>

            <button
              type="button"
              onClick={() => setMobileOpen((open) => !open)}
              className="rounded-lg p-2 text-slate-300 transition hover:bg-white/5 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50 md:hidden"
              aria-expanded={mobileOpen}
              aria-controls="menu-mobile"
              aria-label={mobileOpen ? 'Fechar menu' : 'Abrir menu'}
            >
              {mobileOpen ? (
                <X className="h-5 w-5" aria-hidden="true" />
              ) : (
                <Menu className="h-5 w-5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {mobileOpen ? (
          <div
            id="menu-mobile"
            className="border-t border-white/5 bg-night-950/95 md:hidden"
          >
            <div className="container-page space-y-4 py-4">
              <nav className="grid gap-1" aria-label="Navegação móvel">
                {links.map((link) => (
                  <NavLink
                    key={link.to}
                    to={link.to}
                    end={link.end}
                    className={({ isActive }) =>
                      cn(navLinkClass(isActive), 'flex items-center gap-2 px-3.5')
                    }
                  >
                    {link.to === '/quadras' ? (
                      <MapPin className="h-4 w-4" aria-hidden="true" />
                    ) : link.to === '/partidas' ? (
                      <CalendarDays className="h-4 w-4" aria-hidden="true" />
                    ) : link.icon ? (
                      <link.icon className="h-4 w-4" aria-hidden="true" />
                    ) : null}
                    {link.label}
                  </NavLink>
                ))}
              </nav>

              <div className="border-t border-white/5 pt-4">
                {user ? (
                  <div className="space-y-3">
                    <div className="flex items-center gap-3">
                      <UserAvatar name={user.name} size="md" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-white">
                          {user.name}
                        </p>
                        <p className="truncate text-xs text-slate-500">
                          {user.email}
                        </p>
                      </div>
                    </div>
                    <Link
                      to="/perfil"
                      className={buttonClasses('outline', 'sm', 'w-full')}
                    >
                      <UserCog className="h-4 w-4" aria-hidden="true" />
                      Meu perfil
                    </Link>
                    <button
                      type="button"
                      onClick={handleLogout}
                      className={buttonClasses('danger', 'sm', 'w-full')}
                    >
                      <LogOut className="h-4 w-4" aria-hidden="true" />
                      Sair da conta
                    </button>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-3">
                    <Link
                      to="/login"
                      className={buttonClasses('outline', 'md')}
                    >
                      Entrar
                    </Link>
                    <Link
                      to="/cadastro"
                      className={buttonClasses('primary', 'md')}
                    >
                      Criar conta
                    </Link>
                  </div>
                )}
              </div>
            </div>
          </div>
        ) : null}
      </header>

      <main id="conteudo" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-white/5 bg-night-950/60">
        <div className="container-page py-10">
          <div className="grid gap-8 md:grid-cols-[1.4fr_1fr_1fr]">
            <div>
              <Link
                to="/"
                className="flex w-fit items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500 text-emerald-950">
                  <Goal className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="font-bold text-white">
                  Joga<span className="text-emerald-400">Fácil</span>
                </span>
              </Link>
              <p className="mt-3 max-w-sm text-sm leading-6 text-slate-500">
                Quadras, horários e partidas em uma plataforma feita para quem
                joga e para quem administra.
              </p>
            </div>

            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
                Jogar
              </h2>
              <ul className="mt-3 space-y-2 text-sm text-slate-500">
                <li>
                  <Link className="transition hover:text-emerald-300" to="/quadras">
                    Buscar quadras
                  </Link>
                </li>
                <li>
                  <Link className="transition hover:text-emerald-300" to="/partidas">
                    Partidas abertas
                  </Link>
                </li>
                <li>
                  <Link
                    className="transition hover:text-emerald-300"
                    to="/minhas-partidas"
                  >
                    Minhas partidas
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
                Para estabelecimentos
              </h2>
              <ul className="mt-3 space-y-2 text-sm text-slate-500">
                <li>
                  <Link
                    className="transition hover:text-emerald-300"
                    to="/cadastro-dono"
                  >
                    Cadastrar meu espaço
                  </Link>
                </li>
                <li>
                  <Link className="transition hover:text-emerald-300" to="/painel">
                    Painel do dono
                  </Link>
                </li>
                <li>
                  <Link className="transition hover:text-emerald-300" to="/login">
                    Acessar minha conta
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-8 flex flex-col gap-2 border-t border-white/5 pt-6 text-xs text-slate-600 sm:flex-row sm:items-center sm:justify-between">
            <p>© {new Date().getFullYear()} JogaFácil. Todos os direitos reservados.</p>
            <p>Feito para conectar quadras, times e horários.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
