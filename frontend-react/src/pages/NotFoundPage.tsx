import { Link } from 'react-router-dom';
import { Goal } from 'lucide-react';
import { buttonClasses } from '../components/Button';

export function NotFoundPage() {
  return (
    <div className="container-page flex min-h-[65vh] items-center justify-center py-16">
      <div className="text-center">
        <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-emerald-400/15 bg-emerald-500/10 text-emerald-300">
          <Goal className="h-8 w-8" aria-hidden="true" />
        </span>
        <p className="mt-6 text-6xl font-black tracking-tight text-emerald-400">
          404
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-white">
          Essa jogada não existe
        </h1>
        <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-400">
          A página que você procurou não foi encontrada. Talvez o link tenha
          mudado ou a partida já tenha acabado.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link to="/" className={buttonClasses('primary', 'md')}>
            Voltar ao início
          </Link>
          <Link to="/partidas" className={buttonClasses('outline', 'md')}>
            Ver partidas
          </Link>
        </div>
      </div>
    </div>
  );
}
