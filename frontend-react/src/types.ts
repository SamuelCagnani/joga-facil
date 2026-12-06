export type Role = 'PLAYER' | 'ORGANIZER' | 'OWNER' | 'ADMIN';

export type RegisterRole = 'PLAYER' | 'OWNER';

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
  email_verified?: boolean;
  created_at: string;
}

export interface AuthResponse {
  token: string;
  token_type?: string;
  user: User;
}

export interface VerificationPending {
  requires_verification: true;
  email: string;
  user?: User;
}

export type LoginResponse = AuthResponse | VerificationPending;
export type RegisterResponse = AuthResponse | VerificationPending;

export interface VerifyEmailPayload {
  email: string;
  code: string;
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface ResetPasswordPayload {
  email: string;
  code: string;
  password: string;
}

export interface OAuthConfig {
  google: boolean;
}

export interface OAuthExchangePayload {
  code: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
  role: RegisterRole;
}

export interface Establishment {
  id: string;
  owner_id: string;
  name: string;
  address: string;
  description?: string | null;
  courts_count?: number;
  created_at: string;
}

export interface EstablishmentPayload {
  name: string;
  address: string;
  description?: string;
}

export interface Court {
  id: string;
  establishment_id: string;
  establishment_name: string;
  owner_id?: string;
  name: string;
  address: string;
  sport: string;
  price_per_hour: number;
  created_at: string;
}

export interface CourtPayload {
  establishment_id: string;
  name: string;
  sport: string;
  price_per_hour: number;
}

export type Weekday = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun';

export interface WeeklyDay {
  open: string;
  close: string;
  slot_minutes: number;
}

export type Weekly = Record<Weekday, WeeklyDay | null>;

export interface Schedule {
  court_id: string;
  weekly: Weekly;
}

export interface AvailabilitySlot {
  start: string;
  end: string;
  available: boolean;
  match_id?: string | null;
}

export interface Availability {
  court_id: string;
  date: string;
  slots: AvailabilitySlot[];
}

export type MatchStatus = 'OPEN' | 'FULL' | 'CANCELLED';

export interface Match {
  id: string;
  court_id: string;
  court_name: string;
  court_owner_id?: string | null;
  establishment_name: string;
  title: string;
  date: string;
  start_time: string;
  end_time: string;
  max_players: number;
  price_per_player: number;
  participants_count: number;
  status: MatchStatus;
  organizer_id: string;
  organizer_name: string;
  created_at: string;
}

export interface MatchCreatePayload {
  court_id: string;
  title: string;
  date: string;
  start_time: string;
  end_time: string;
  max_players: number;
  price_per_player: number;
}

export interface UpdateProfilePayload {
  name?: string;
  password?: string;
}

export interface ProfileUpdateResponse {
  token: string;
  token_type?: string;
  user: User;
}

export interface Participant {
  user_id: string;
  name: string;
  email: string;
  joined_at: string;
}

export interface MatchDetail {
  match: Match;
  participants: Participant[];
}

export interface MatchFilters {
  date?: string;
  court_id?: string;
  open?: boolean;
}
