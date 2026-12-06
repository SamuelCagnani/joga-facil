import { useEffect, useMemo, useState } from 'react';
import { RefreshCw, Search, ShieldCheck, UserCog, X } from 'lucide-react';
import type { Role, User } from '../types';
import { usersApi } from '../lib/services';
import { useApiQuery } from '../hooks/useApiQuery';
import { getErrorMessage } from '../lib/api';
import {
  ROLE_LABELS,
  ROLE_OPTIONS,
} from '../lib/constants';
import { formatDate } from '../lib/format';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { Button } from '../components/Button';
import { Badge, RoleBadge } from '../components/Badge';
import { Input, Select } from '../components/Field';
import { PageHeader } from '../components/PageHeader';
import { UserAvatar } from '../components/UserAvatar';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components/States';

export function AdminPage() {
  const { user: currentUser } = useAuth();
  const toast = useToast();
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState<Role | ''>('');
  const [drafts, setDrafts] = useState<Record<string, Role>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [verifyingId, setVerifyingId] = useState<string | null>(null);

  const { data, loading, error, refetch } = useApiQuery(
    () => usersApi.list(),
    [],
  );

  useEffect(() => {
    if (data) {
      setDrafts(
        Object.fromEntries(
          data.map((user) => [user.id, user.role]),
        ) as Record<string, Role>,
      );
    }
  }, [data]);

  const counts = useMemo(() => {
    const totals: Record<Role, number> = {
      PLAYER: 0,
      ORGANIZER: 0,
      OWNER: 0,
      ADMIN: 0,
    };
    (data ?? []).forEach((user) => {
      totals[user.role] = (totals[user.role] ?? 0) + 1;
    });
    return totals;
  }, [data]);

  const filteredUsers = useMemo(() => {
    const query = search.trim().toLocaleLowerCase('pt-BR');
    return (data ?? []).filter((user) => {
      if (roleFilter && user.role !== roleFilter) {
        return false;
      }
      if (!query) {
        return true;
      }
      return `${user.name} ${user.email} ${user.id}`
        .toLocaleLowerCase('pt-BR')
        .includes(query);
    });
  }, [data, roleFilter, search]);

  const handleSave = async (target: User) => {
    const role = drafts[target.id];
    if (!role || role === target.role) {
      return;
    }

    setSavingId(target.id);
    try {
      await usersApi.updateRole(target.id, role);
      toast.success(
        `Papel de ${target.name} alterado para ${ROLE_LABELS[role]}. O usuário precisará entrar novamente.`,
      );
      await refetch();
    } catch (saveError) {
      toast.error(getErrorMessage(saveError));
      setDrafts((previous) => ({
        ...previous,
        [target.id]: target.role,
      }));
    } finally {
      setSavingId(null);
    }
  };

  const handleVerify = async (target: User) => {
    setVerifyingId(target.id);
    try {
      await usersApi.verify(target.id);
      toast.success(`E-mail de ${target.name} verificado.`);
      await refetch();
    } catch (verifyError) {
      toast.error(getErrorMessage(verifyError));
    } finally {
      setVerifyingId(null);
    }
  };

  const clearFilters = () => {
    setSearch('');
    setRoleFilter('');
  };

  const hasFilters = Boolean(search.trim() || roleFilter);

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Administração"
        title="Usuários e papéis"
        description="Consulte os usuários da plataforma e ajuste as permissões de acesso de cada conta."
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={refetch}
              disabled={loading}
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Atualizar
            </Button>
            <span className="inline-flex items-center gap-2 rounded-xl border border-violet-400/15 bg-violet-500/5 px-4 py-2.5 text-sm text-violet-200">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              {data ? `${data.length} usuários` : 'Carregando...'}
            </span>
          </>
        }
      />

      <div className="mt-8 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {ROLE_OPTIONS.map((role) => (
          <div
            key={role}
            className="panel flex items-center justify-between gap-3 px-4 py-3.5"
          >
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                {ROLE_LABELS[role]}
              </p>
              <p className="mt-1 text-xl font-bold text-white">
                {counts[role]}
              </p>
            </div>
            <UserCog className="h-5 w-5 text-slate-600" aria-hidden="true" />
          </div>
        ))}
      </div>

      <div className="card mt-6 p-4 sm:p-5">
        <div className="grid gap-4 sm:grid-cols-[1.6fr_1fr_auto] sm:items-end">
          <div>
            <label htmlFor="admin-search" className="label-base">
              Buscar usuário
            </label>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500"
                aria-hidden="true"
              />
              <Input
                id="admin-search"
                placeholder="Nome, e-mail ou ID"
                className="pl-10"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </div>
          </div>

          <div>
            <label htmlFor="admin-role-filter" className="label-base">
              Filtrar por papel
            </label>
            <Select
              id="admin-role-filter"
              value={roleFilter}
              onChange={(event) =>
                setRoleFilter(event.target.value as Role | '')
              }
            >
              <option value="">Todos os papéis</option>
              {ROLE_OPTIONS.map((role) => (
                <option key={role} value={role}>
                  {ROLE_LABELS[role]}
                </option>
              ))}
            </Select>
          </div>

          <Button
            variant="outline"
            onClick={clearFilters}
            disabled={!hasFilters}
          >
            <X className="h-4 w-4" aria-hidden="true" />
            Limpar
          </Button>
        </div>
      </div>

      <div className="mt-6">
        {loading && !data ? (
          <div className="card p-6">
            <LoadingState label="Carregando usuários..." />
          </div>
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : filteredUsers.length > 0 ? (
          <>
            <div className="card hidden overflow-hidden lg:block">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-white/5 text-[11px] uppercase tracking-[0.12em] text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5 font-semibold">Usuário</th>
                    <th className="px-5 py-3.5 font-semibold">
                      Papel atual
                    </th>
                    <th className="px-5 py-3.5 font-semibold">Criado em</th>
                    <th className="px-5 py-3.5 font-semibold">Novo papel</th>
                    <th className="px-5 py-3.5 text-right font-semibold">
                      Ação
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {filteredUsers.map((user) => {
                    const draft = drafts[user.id] ?? user.role;
                    const isSelf = user.id === currentUser?.id;
                    const saving = savingId === user.id;
                    const changed = draft !== user.role;

                    return (
                      <tr
                        key={user.id}
                        className="transition hover:bg-white/[0.02]"
                      >
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-3">
                            <UserAvatar name={user.name} size="sm" />
                            <div className="min-w-0">
                              <p className="truncate font-semibold text-slate-100">
                                {user.name}
                                {isSelf ? (
                                  <span className="ml-2 text-[10px] font-semibold uppercase tracking-wide text-emerald-400">
                                    você
                                  </span>
                                ) : null}
                              </p>
                              <p className="truncate text-xs text-slate-500">
                                {user.email}
                              </p>
                              {user.email_verified === false ? (
                                <Badge tone="amber" className="mt-1">
                                  E-mail pendente
                                </Badge>
                              ) : null}
                            </div>
                          </div>
                        </td>
                        <td className="px-5 py-4">
                          <RoleBadge role={user.role} />
                        </td>
                        <td className="px-5 py-4 text-xs text-slate-500">
                          {formatDate(user.created_at)}
                        </td>
                        <td className="px-5 py-4">
                          <Select
                            value={draft}
                            disabled={saving || isSelf}
                            onChange={(event) =>
                              setDrafts((previous) => ({
                                ...previous,
                                [user.id]: event.target.value as Role,
                              }))
                            }
                            aria-label={`Novo papel de ${user.name}`}
                            className="min-w-[218px] py-2"
                          >
                            {ROLE_OPTIONS.map((role) => (
                              <option key={role} value={role}>
                                {ROLE_LABELS[role]}
                              </option>
                            ))}
                          </Select>
                          {isSelf ? (
                            <p className="mt-1 text-[10px] text-slate-600">
                              Não é possível alterar o próprio papel.
                            </p>
                          ) : null}
                        </td>
                        <td className="px-5 py-4">
                          <div className="flex justify-end gap-2">
                            {user.email_verified === false ? (
                              <Button
                                size="sm"
                                variant="secondary"
                                loading={verifyingId === user.id}
                                disabled={saving}
                                onClick={() => handleVerify(user)}
                              >
                                Verificar e-mail
                              </Button>
                            ) : null}
                            <Button
                              size="sm"
                              variant={changed ? 'primary' : 'outline'}
                              disabled={!changed || saving || isSelf}
                              loading={saving}
                              onClick={() => handleSave(user)}
                            >
                              Salvar
                            </Button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="grid grid-cols-1 gap-4 lg:hidden">
              {filteredUsers.map((user) => {
                const draft = drafts[user.id] ?? user.role;
                const isSelf = user.id === currentUser?.id;
                const saving = savingId === user.id;
                const changed = draft !== user.role;

                return (
                  <article key={user.id} className="card min-w-0 p-4">
                    <div className="flex items-start gap-3">
                      <UserAvatar name={user.name} size="md" />
                      <div className="min-w-0 flex-1">
                        <p className="break-words font-semibold text-slate-100">
                          {user.name}
                          {isSelf ? (
                            <span className="ml-2 text-[10px] font-semibold uppercase tracking-wide text-emerald-400">
                              você
                            </span>
                          ) : null}
                        </p>
                        <p className="truncate text-xs text-slate-500">
                          {user.email}
                        </p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          <RoleBadge role={user.role} />
                          {user.email_verified === false ? (
                            <Badge tone="amber">E-mail pendente</Badge>
                          ) : null}
                        </div>
                      </div>
                    </div>
                    <p className="mt-2 text-[11px] text-slate-600">
                      Criado em {formatDate(user.created_at)}
                    </p>
                    <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
                      <div className="min-w-0 flex-1">
                        <label
                          htmlFor={`role-${user.id}`}
                          className="label-base"
                        >
                          Novo papel
                        </label>
                        <Select
                          id={`role-${user.id}`}
                          value={draft}
                          disabled={saving || isSelf}
                          onChange={(event) =>
                            setDrafts((previous) => ({
                              ...previous,
                              [user.id]: event.target.value as Role,
                            }))
                          }
                        >
                          {ROLE_OPTIONS.map((role) => (
                            <option key={role} value={role}>
                              {ROLE_LABELS[role]}
                            </option>
                          ))}
                        </Select>
                      </div>
                      <div className="flex flex-col gap-2 sm:flex-row">
                        {user.email_verified === false ? (
                          <Button
                            size="md"
                            variant="secondary"
                            loading={verifyingId === user.id}
                            disabled={saving}
                            onClick={() => handleVerify(user)}
                            className="w-full sm:w-auto"
                          >
                            Verificar
                          </Button>
                        ) : null}
                        <Button
                          size="md"
                          variant={changed ? 'primary' : 'outline'}
                          disabled={!changed || saving || isSelf}
                          loading={saving}
                          onClick={() => handleSave(user)}
                          className="w-full sm:w-auto"
                        >
                          Salvar
                        </Button>
                      </div>
                    </div>
                    {isSelf ? (
                      <p className="mt-1.5 text-[10px] text-slate-600">
                        Não é possível alterar o próprio papel.
                      </p>
                    ) : null}
                  </article>
                );
              })}
            </div>
          </>
        ) : (
          <EmptyState
            icon={<Search className="h-6 w-6" aria-hidden="true" />}
            title="Nenhum usuário encontrado"
            description="Ajuste a busca ou remova o filtro de papel para ver mais contas."
            action={
              hasFilters ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={clearFilters}
                >
                  Limpar filtros
                </Button>
              ) : undefined
            }
          />
        )}
      </div>

      <div className="mt-6 rounded-2xl border border-white/5 bg-white/[0.02] p-5 text-xs leading-6 text-slate-500">
        <p className="font-semibold uppercase tracking-wide text-slate-400">
          Sobre os papéis
        </p>
        <p className="mt-1.5">
          Jogadores encontram quadras e entram em partidas. Organizadores podem
          criar partidas. Donos gerenciam estabelecimentos, quadras e horários.
          Administradores gerenciam usuários e permissões.
        </p>
        <p className="mt-1.5 text-amber-200/80">
          Ao alterar o papel de um usuário, o token atual dele é invalidado e
          será necessário entrar novamente.
        </p>
      </div>
    </div>
  );
}
