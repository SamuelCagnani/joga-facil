import { createEmptyWeekly } from './constants';
import { ApiError, apiRequest } from './api';
import type {
  AuthResponse,
  Availability,
  Court,
  CourtPayload,
  Establishment,
  EstablishmentPayload,
  ForgotPasswordPayload,
  LoginPayload,
  LoginResponse,
  Match,
  MatchCreatePayload,
  MatchDetail,
  MatchFilters,
  OAuthConfig,
  ProfileUpdateResponse,
  RegisterPayload,
  RegisterResponse,
  RegisterRole,
  ResetPasswordPayload,
  Role,
  Schedule,
  UpdateProfilePayload,
  User,
  VerifyEmailPayload,
  Weekly,
} from '../types';

function encode(value: string) {
  return encodeURIComponent(value);
}

export const authApi = {
  login(payload: LoginPayload) {
    return apiRequest<LoginResponse>('/auth/login', {
      method: 'POST',
      body: payload,
      auth: false,
    });
  },
  register(payload: RegisterPayload) {
    return apiRequest<RegisterResponse>('/auth/register', {
      method: 'POST',
      body: payload,
      auth: false,
    });
  },
  verifyEmail(payload: VerifyEmailPayload) {
    return apiRequest<AuthResponse>('/auth/verify-email', {
      method: 'POST',
      body: payload,
      auth: false,
    });
  },
  resendVerification(email: string) {
    return apiRequest<{ message: string }>('/auth/resend-verification', {
      method: 'POST',
      body: { email },
      auth: false,
    });
  },
  forgotPassword(payload: ForgotPasswordPayload) {
    return apiRequest<{ message: string }>('/auth/forgot-password', {
      method: 'POST',
      body: payload,
      auth: false,
    });
  },
  resetPassword(payload: ResetPasswordPayload) {
    return apiRequest<AuthResponse>('/auth/reset-password', {
      method: 'POST',
      body: payload,
      auth: false,
    });
  },
  me() {
    return apiRequest<User>('/auth/me');
  },
  updateProfile(payload: UpdateProfilePayload) {
    return apiRequest<ProfileUpdateResponse>('/auth/me', {
      method: 'PATCH',
      body: payload,
    });
  },
  oauthConfig() {
    return apiRequest<OAuthConfig>('/auth/oauth/config', {
      auth: false,
    });
  },
  exchangeOAuth(code: string) {
    return apiRequest<AuthResponse>('/auth/oauth/exchange', {
      method: 'POST',
      body: { code },
      auth: false,
    });
  },
  googleStartUrl(role: RegisterRole) {
    return `/api/auth/google/start?role=${encode(role)}`;
  },
};

export const establishmentsApi = {
  list() {
    return apiRequest<Establishment[]>('/establishments');
  },
  listMine() {
    return apiRequest<Establishment[]>('/establishments/mine');
  },
  get(id: string) {
    return apiRequest<Establishment>(`/establishments/${encode(id)}`);
  },
  create(payload: EstablishmentPayload) {
    return apiRequest<Establishment>('/establishments', {
      method: 'POST',
      body: payload,
    });
  },
  update(id: string, payload: EstablishmentPayload) {
    return apiRequest<Establishment>(`/establishments/${encode(id)}`, {
      method: 'PATCH',
      body: payload,
    });
  },
  remove(id: string) {
    return apiRequest<void>(`/establishments/${encode(id)}`, {
      method: 'DELETE',
    });
  },
};

export const courtsApi = {
  list(filters: { establishment_id?: string; sport?: string } = {}) {
    const params = new URLSearchParams();
    if (filters.establishment_id) {
      params.set('establishment_id', filters.establishment_id);
    }
    if (filters.sport) {
      params.set('sport', filters.sport);
    }
    const query = params.toString();
    return apiRequest<Court[]>(`/courts${query ? `?${query}` : ''}`);
  },
  get(id: string) {
    return apiRequest<Court>(`/courts/${encode(id)}`);
  },
  create(payload: CourtPayload) {
    return apiRequest<Court>('/courts', {
      method: 'POST',
      body: payload,
    });
  },
  update(id: string, payload: Partial<CourtPayload>) {
    return apiRequest<Court>(`/courts/${encode(id)}`, {
      method: 'PATCH',
      body: payload,
    });
  },
  remove(id: string) {
    return apiRequest<void>(`/courts/${encode(id)}`, {
      method: 'DELETE',
    });
  },
  async getSchedule(id: string) {
    try {
      return await apiRequest<Schedule>(`/courts/${encode(id)}/schedule`);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        return { court_id: id, weekly: createEmptyWeekly() } satisfies Schedule;
      }
      throw error;
    }
  },
  saveSchedule(id: string, weekly: Weekly) {
    return apiRequest<Schedule>(`/courts/${encode(id)}/schedule`, {
      method: 'PUT',
      body: { weekly },
    });
  },
  async getAvailability(id: string, date: string) {
    try {
      return await apiRequest<Availability>(
        `/courts/${encode(id)}/availability?date=${encode(date)}`,
      );
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        return { court_id: id, date, slots: [] } satisfies Availability;
      }
      throw error;
    }
  },
};

export const matchesApi = {
  list(filters: MatchFilters = {}) {
    const params = new URLSearchParams();
    if (filters.date) {
      params.set('date', filters.date);
    }
    if (filters.court_id) {
      params.set('court_id', filters.court_id);
    }
    if (filters.open) {
      params.set('open', 'true');
    }
    const query = params.toString();
    return apiRequest<Match[]>(`/matches${query ? `?${query}` : ''}`);
  },
  create(payload: MatchCreatePayload) {
    const idempotencyKey =
      typeof crypto !== 'undefined' &&
      typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : String(Date.now());

    return apiRequest<Match>('/matches', {
      method: 'POST',
      headers: {
        'Idempotency-Key': idempotencyKey,
      },
      body: payload,
    });
  },
  mine() {
    return apiRequest<Match[]>('/matches/mine');
  },
  get(id: string) {
    return apiRequest<MatchDetail>(`/matches/${encode(id)}`);
  },
  join(id: string) {
    return apiRequest<unknown>(`/matches/${encode(id)}/join`, {
      method: 'POST',
    });
  },
  leave(id: string) {
    return apiRequest<void>(`/matches/${encode(id)}/participants/me`, {
      method: 'DELETE',
    });
  },
  cancel(id: string) {
    return apiRequest<void>(`/matches/${encode(id)}`, {
      method: 'DELETE',
    });
  },
};

export const usersApi = {
  list() {
    return apiRequest<User[]>('/users');
  },
  updateRole(id: string, role: Role) {
    return apiRequest<User>(`/users/${encode(id)}/role`, {
      method: 'PATCH',
      body: { role },
    });
  },
  verify(id: string) {
    return apiRequest<User>(`/users/${encode(id)}/verify`, {
      method: 'PATCH',
    });
  },
};
