import type { Role, Weekday, Weekly } from '../types';

export const TOKEN_STORAGE_KEY = 'jogafacil_token';
export const USER_STORAGE_KEY = 'jogafacil_user';

export const UNAUTHORIZED_EVENT = 'jogafacil:unauthorized';

export const WEEKDAYS: Array<{ key: Weekday; label: string; short: string }> = [
  { key: 'mon', label: 'Segunda-feira', short: 'Seg' },
  { key: 'tue', label: 'Terça-feira', short: 'Ter' },
  { key: 'wed', label: 'Quarta-feira', short: 'Qua' },
  { key: 'thu', label: 'Quinta-feira', short: 'Qui' },
  { key: 'fri', label: 'Sexta-feira', short: 'Sex' },
  { key: 'sat', label: 'Sábado', short: 'Sáb' },
  { key: 'sun', label: 'Domingo', short: 'Dom' },
];

export const ROLE_LABELS: Record<Role, string> = {
  PLAYER: 'Jogador',
  ORGANIZER: 'Organizador',
  OWNER: 'Dono de estabelecimento',
  ADMIN: 'Administrador',
};

export const ROLE_OPTIONS: Role[] = ['PLAYER', 'ORGANIZER', 'OWNER', 'ADMIN'];

export const SPORT_SUGGESTIONS = [
  'Society',
  'Futebol',
  'Futsal',
  'Basquete',
  'Vôlei',
  'Beach Tennis',
  'Tênis',
  'Padel',
];

export const SLOT_DURATION_OPTIONS = [30, 45, 60, 90, 120];

export function createEmptyWeekly(): Weekly {
  return {
    mon: null,
    tue: null,
    wed: null,
    thu: null,
    fri: null,
    sat: null,
    sun: null,
  };
}
