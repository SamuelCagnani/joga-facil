import type { MatchStatus, Role } from '../types';
import { ROLE_LABELS } from './constants';

const currencyFormatter = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
});

const dateFormatter = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: 'short',
});

const longDateFormatter = new Intl.DateTimeFormat('pt-BR', {
  weekday: 'long',
  day: '2-digit',
  month: 'long',
});

const weekdayFormatter = new Intl.DateTimeFormat('pt-BR', {
  weekday: 'long',
});

export function formatCurrency(value: number | null | undefined) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return currencyFormatter.format(value);
}

export function parseDateOnly(value: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  if (!match) {
    return null;
  }
  const date = new Date(
    Number(match[1]),
    Number(match[2]) - 1,
    Number(match[3]),
    12,
    0,
    0,
  );
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(value: string) {
  const date = parseDateOnly(value);
  return date ? dateFormatter.format(date) : value;
}

export function formatLongDate(value: string) {
  const date = parseDateOnly(value);
  return date ? longDateFormatter.format(date) : value;
}

export function formatWeekday(value: string) {
  const date = parseDateOnly(value);
  return date ? weekdayFormatter.format(date) : value;
}

export function formatDateTime(date: string, startTime: string) {
  return `${formatLongDate(date)} · ${startTime}`;
}

export function formatTimeRange(start: string, end: string) {
  return `${start} – ${end}`;
}

export function todayISO() {
  return toISODate(new Date());
}

export function addDaysISO(base: string, days: number) {
  const date = parseDateOnly(base) ?? new Date();
  date.setDate(date.getDate() + days);
  return toISODate(date);
}

export function upcomingDates(count: number, start = todayISO()) {
  return Array.from({ length: count }, (_, index) => addDaysISO(start, index));
}

function toISODate(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function dateChipLabel(value: string) {
  if (value === todayISO()) {
    return 'Hoje';
  }
  const date = parseDateOnly(value);
  if (!date) {
    return value;
  }
  return `${formatWeekday(value).slice(0, 3)} · ${date.getDate()}`;
}

export function sportLabel(value: string) {
  return value
    .trim()
    .split(/\s+/)
    .map((word) => {
      const lower = word.toLocaleLowerCase('pt-BR');
      return lower.charAt(0).toLocaleUpperCase('pt-BR') + lower.slice(1);
    })
    .join(' ');
}

export function roleLabel(role: Role) {
  return ROLE_LABELS[role];
}

export function matchStatusLabel(status: MatchStatus | undefined) {
  switch (status) {
    case 'FULL':
      return 'Lotada';
    case 'CANCELLED':
      return 'Cancelada';
    case 'OPEN':
    default:
      return 'Aberta';
  }
}

export function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) {
    return '?';
  }
  const first = parts[0].charAt(0);
  const last = parts.length > 1 ? parts[parts.length - 1].charAt(0) : '';
  return `${first}${last}`.toLocaleUpperCase('pt-BR');
}

export function byteLength(value: string) {
  return new TextEncoder().encode(value).length;
}

export function matchTimestamp(match: { date: string; start_time: string }) {
  const date = parseDateOnly(match.date);
  if (!date) {
    return 0;
  }
  const [hours, minutes] = match.start_time.split(':').map(Number);
  date.setHours(Number.isFinite(hours) ? hours : 0);
  date.setMinutes(Number.isFinite(minutes) ? minutes : 0);
  return date.getTime();
}

export function isUpcomingMatch(match: { date: string; start_time: string }) {
  return matchTimestamp(match) >= Date.now();
}
