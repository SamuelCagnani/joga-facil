import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import {
  CalendarCheck,
  Goal,
  Search,
  ShieldCheck,
  TrendingUp,
  Users,
} from 'lucide-react';

type AuthVariant = 'player' | 'owner';

const playerHighlights = [
  {
    icon: Search,
    title: 'Encontre a quadra ideal',
    description: 'Filtre por esporte e veja horários livres por data.',
  },
  {
    icon: Users,
    title: 'Monte seu time',
    description: 'Entre em partidas abertas e acompanhe os participantes.',
  },
  {
    icon: CalendarCheck,
    title: 'Tudo organizado',
    description: 'Suas reservas e partidas em um só lugar.',
  },
];

const ownerHighlights = [
  {
    icon: TrendingUp,
    title: 'Sua quadra no mapa',
    description: 'Cadastre estabelecimentos e seja encontrado por jogadores.',
  },
  {
    icon: CalendarCheck,
    title: 'Grade semanal flexível',
    description: 'Defina horários, duração dos slots e dias fechados.',
  },
  {
    icon: ShieldCheck,
    title: 'Ocupação em tempo real',
    description: 'Acompanhe horários livres e reservados por data.',
  },
];

interface AuthShellProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
  variant?: AuthVariant;
}

export function AuthShell({
  eyebrow,
  title,
  subtitle,
  children,
  footer,
  variant = 'player',
}: AuthShellProps) {
  const highlights =
    variant === 'owner' ? ownerHighlights : playerHighlights;

  return (
    <div className="container-page py-10 sm:py-14 lg:py-20">
      <div className="mx-auto grid max-w-5xl overflow-hidden rounded-3xl border border-emerald-400/10 bg-night-900/60 shadow-2xl shadow-black/30 lg:grid-cols-[1.02fr_1fr]">
        <aside className="relative hidden overflow-hidden border-r border-emerald-400/10 bg-gradient-to-br from-emerald-500/15 via-night-900 to-night-950 p-10 lg:flex lg:flex-col">
          <div
            className="absolute -left-16 top-24 h-64 w-64 rounded-full bg-emerald-500/15 blur-3xl"
            aria-hidden="true"
          />
          <div
            className="absolute -bottom-20 right-0 h-72 w-72 rounded-full bg-teal-500/10 blur-3xl"
            aria-hidden="true"
          />
          <div className="bg-grid absolute inset-0 opacity-60" aria-hidden="true" />

          <Link
            to="/"
            className="relative flex w-fit items-center gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/50"
          >
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500 text-emerald-950 shadow-lg shadow-emerald-500/25">
              <Goal className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="text-xl font-bold tracking-tight text-white">
              Joga<span className="text-emerald-400">Fácil</span>
            </span>
          </Link>

          <div className="relative mt-16">
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
              {variant === 'owner' ? 'Para estabelecimentos' : 'A quadra está esperando'}
            </p>
            <h2 className="mt-3 text-balance text-3xl font-bold leading-tight tracking-tight text-white">
              {variant === 'owner'
                ? 'Sua agenda cheia começa com uma grade bem feita.'
                : 'Seu próximo jogo começa aqui.'}
            </h2>
            <p className="mt-4 text-sm leading-6 text-slate-400">
              {variant === 'owner'
                ? 'Centralize estabelecimentos, quadras e horários em um painel pensado para a rotina do seu espaço.'
                : 'Descubra quadras, reserve horários e encontre gente para jogar sem complicação.'}
            </p>
          </div>

          <ul className="relative mt-10 space-y-5">
            {highlights.map(({ icon: Icon, title: itemTitle, description }) => (
              <li key={itemTitle} className="flex gap-3.5">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <p className="text-sm font-semibold text-slate-100">
                    {itemTitle}
                  </p>
                  <p className="mt-0.5 text-xs leading-5 text-slate-500">
                    {description}
                  </p>
                </div>
              </li>
            ))}
          </ul>

          <p className="relative mt-auto pt-12 text-xs leading-5 text-slate-600">
            Plataforma de quadras e partidas. Simples para quem joga, completa
            para quem administra.
          </p>
        </aside>

        <section className="bg-night-900/80 p-6 sm:p-10">
          <div className="mx-auto max-w-sm">
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
              {eyebrow}
            </p>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
              {title}
            </h1>
            <p className="mt-2 text-sm leading-6 text-slate-400">{subtitle}</p>
            <div className="mt-7">{children}</div>
            {footer ? (
              <div className="mt-6 border-t border-white/5 pt-5 text-sm text-slate-400">
                {footer}
              </div>
            ) : null}
          </div>
        </section>
      </div>
    </div>
  );
}
