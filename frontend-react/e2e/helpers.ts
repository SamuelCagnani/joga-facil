import { expect } from '@playwright/test';
import type {
  APIRequestContext,
  APIResponse,
  Page,
} from '@playwright/test';
import type {
  AuthResponse,
  Availability,
  Court,
  Establishment,
  Match,
  MatchCreatePayload,
  RegisterRole,
  Role,
  User,
  Weekly,
} from '../src/types';

export interface Credentials {
  email: string;
  password: string;
}

export interface TestUser extends AuthResponse {
  email: string;
  password: string;
  name: string;
}

export const USERS = {
  player: {
    email: 'player@jogafacil.com',
    password: 'player1234',
  },
  owner: {
    email: 'owner@jogafacil.com',
    password: 'owner1234',
  },
  organizer: {
    email: 'organizer@jogafacil.com',
    password: 'organizer1234',
  },
  admin: {
    email: 'admin@jogafacil.com',
    password: 'admin1234',
  },
} satisfies Record<string, Credentials>;

export const TEST_DATES = [
  '2027-01-15',
  '2027-01-16',
  '2027-01-17',
  '2027-01-18',
  '2027-01-19',
  '2027-01-20',
  '2027-01-21',
];

export const PLAYER_DATES = [
  '2027-02-08',
  '2027-02-09',
  '2027-02-10',
  '2027-02-11',
  '2027-02-12',
  '2027-02-13',
  '2027-02-14',
];

export const OWNER_DATES = [
  '2027-03-08',
  '2027-03-09',
  '2027-03-10',
  '2027-03-11',
  '2027-03-12',
  '2027-03-13',
  '2027-03-14',
];

export const AUTH_DATES = [
  '2027-04-05',
  '2027-04-06',
  '2027-04-07',
  '2027-04-08',
  '2027-04-09',
  '2027-04-10',
  '2027-04-11',
];

export const WEEKDAY_ORDER = [
  'mon',
  'tue',
  'wed',
  'thu',
  'fri',
  'sat',
  'sun',
] as const;

export function uniqueSuffix() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function authHeaders(token: string) {
  return { Authorization: `Bearer ${token}` };
}

function raise(response: APIResponse, context: string) {
  return response.text().then((text) => {
    throw new Error(`${context}: HTTP ${response.status()} — ${text}`);
  });
}

async function expectJson<T>(
  responsePromise: Promise<APIResponse>,
  expectedStatus: number,
  context: string,
) {
  const response = await responsePromise;
  if (response.status() !== expectedStatus) {
    await raise(response, context);
  }
  return (await response.json()) as T;
}

export async function apiLogin(
  request: APIRequestContext,
  credentials: Credentials,
) {
  return expectJson<AuthResponse>(
    request.post('/api/auth/login', { data: credentials }),
    200,
    `login de ${credentials.email}`,
  );
}

export async function apiRegister(
  request: APIRequestContext,
  payload: {
    name: string;
    email: string;
    password: string;
    role: RegisterRole;
  },
) {
  return expectJson<AuthResponse>(
    request.post('/api/auth/register', { data: payload }),
    201,
    `cadastro de ${payload.email}`,
  );
}

export async function registerTestUser(
  request: APIRequestContext,
  role: RegisterRole,
  prefix: string,
): Promise<TestUser> {
  const suffix = uniqueSuffix();
  const email = `e2e.${prefix}.${suffix}@jogafacil.com`;
  const password = `Teste@${suffix}`;
  const name = `E2E ${prefix} ${suffix}`;

  const admin = await apiLogin(request, USERS.admin);
  const criado = await request.post('/api/users', {
    headers: authHeaders(admin.token),
    data: { name, email, password, role },
  });
  await expectApiStatus(
    criado,
    201,
    `criação do usuário de teste ${email}`,
  );

  const response = await apiLogin(request, { email, password });
  return { ...response, email, password, name };
}

export async function apiMe(request: APIRequestContext, token: string) {
  return expectJson<User>(
    request.get('/api/auth/me', { headers: authHeaders(token) }),
    200,
    'consulta do usuário autenticado',
  );
}

export async function getFirstCourt(request: APIRequestContext) {
  const courts = await expectJson<Court[]>(
    request.get('/api/courts'),
    200,
    'listagem de quadras',
  );
  expect(courts.length, 'O ambiente precisa ter ao menos uma quadra.').toBeGreaterThan(0);
  return courts[0];
}

export async function findFreeSlot(
  request: APIRequestContext,
  courtId: string,
  dates: string[],
) {
  for (const date of dates) {
    const availability = await expectJson<Availability>(
      request.get(`/api/courts/${courtId}/availability?date=${date}`),
      200,
      `disponibilidade de ${courtId} em ${date}`,
    );
    const slot = availability.slots.find((item) => item.available);
    if (slot) {
      return { date, start: slot.start, end: slot.end };
    }
  }
  throw new Error(
    `Nenhum slot livre em ${courtId} para as datas: ${dates.join(', ')}.`,
  );
}

export async function createMatchViaApi(
  request: APIRequestContext,
  token: string,
  payload: MatchCreatePayload,
) {
  return expectJson<Match>(
    request.post('/api/matches', {
      headers: {
        ...authHeaders(token),
        'Idempotency-Key': `e2e-${uniqueSuffix()}`,
      },
      data: payload,
    }),
    201,
    `criação da partida ${payload.title}`,
  );
}

export async function joinMatchViaApi(
  request: APIRequestContext,
  token: string,
  matchId: string,
) {
  return expectJson<Match>(
    request.post(`/api/matches/${matchId}/join`, {
      headers: authHeaders(token),
    }),
    200,
    `entrada na partida ${matchId}`,
  );
}

export async function safeCancelMatch(
  request: APIRequestContext,
  token: string,
  matchId: string,
) {
  try {
    await request.delete(`/api/matches/${matchId}`, {
      headers: authHeaders(token),
    });
  } catch {
    // Melhor esforço de limpeza.
  }
}

export async function createEstablishmentViaApi(
  request: APIRequestContext,
  token: string,
  payload: { name: string; address: string; description?: string },
) {
  return expectJson<Establishment>(
    request.post('/api/establishments', {
      headers: authHeaders(token),
      data: { description: '', ...payload },
    }),
    201,
    `criação do estabelecimento ${payload.name}`,
  );
}

export async function createCourtViaApi(
  request: APIRequestContext,
  token: string,
  payload: {
    establishment_id: string;
    name: string;
    sport: string;
    price_per_hour: number;
  },
) {
  return expectJson<Court>(
    request.post('/api/courts', {
      headers: authHeaders(token),
      data: payload,
    }),
    201,
    `criação da quadra ${payload.name}`,
  );
}

export async function expectApiStatus(
  response: APIResponse,
  expectedStatus: number,
  context: string,
) {
  if (response.status() !== expectedStatus) {
    await raise(response, context);
  }
  return response;
}

export async function cancelMatchViaApi(
  request: APIRequestContext,
  token: string,
  matchId: string,
) {
  return expectApiStatus(
    await request.delete(`/api/matches/${matchId}`, {
      headers: authHeaders(token),
    }),
    204,
    `cancelamento da partida ${matchId}`,
  );
}

export async function deleteCourtViaApi(
  request: APIRequestContext,
  token: string,
  courtId: string,
) {
  return request.delete(`/api/courts/${courtId}`, {
    headers: authHeaders(token),
  });
}

export async function deleteEstablishmentViaApi(
  request: APIRequestContext,
  token: string,
  establishmentId: string,
) {
  return request.delete(`/api/establishments/${establishmentId}`, {
    headers: authHeaders(token),
  });
}

export function openWeekly(): Weekly {
  const weekly = {} as Weekly;
  for (const day of ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const) {
    weekly[day] = { open: '08:00', close: '22:00', slot_minutes: 60 };
  }
  return weekly;
}

export async function findEstablishmentByName(
  request: APIRequestContext,
  token: string,
  name: string,
) {
  const items = await expectJson<Establishment[]>(
    request.get('/api/establishments/mine', {
      headers: authHeaders(token),
    }),
    200,
    'listagem dos estabelecimentos do dono',
  );
  return items.find((item) => item.name === name);
}

export async function findCourtByName(
  request: APIRequestContext,
  establishmentId: string,
  name: string,
) {
  const items = await expectJson<Court[]>(
    request.get(`/api/courts?establishment_id=${establishmentId}`),
    200,
    'listagem das quadras do estabelecimento',
  );
  return items.find((item) => item.name === name);
}

export function weekdayKey(date: string) {
  const keys = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'] as const;
  return keys[new Date(`${date}T12:00:00`).getDay()];
}

export function weekdayIndex(date: string) {
  return WEEKDAY_ORDER.indexOf(weekdayKey(date));
}

export async function login(page: Page, credentials: Credentials) {
  await page.goto('/login');
  await page.locator('#login-email').fill(credentials.email);
  await page.locator('#login-password').fill(credentials.password);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(
    page.getByRole('button', { name: 'Sair da conta' }),
  ).toBeVisible({ timeout: 30_000 });
}

export async function logout(page: Page) {
  await page.getByRole('button', { name: 'Sair da conta' }).click();
  await page.waitForURL(
    (url) => url.pathname === '/' || url.pathname === '/login',
    { timeout: 20_000 },
  );
  await expect(
    page.getByRole('link', { name: 'Entrar', exact: true }).first(),
  ).toBeVisible();
}

export async function openFirstCourt(page: Page) {
  await page.goto('/quadras');
  await expect(
    page.getByRole('heading', { name: /Encontre o espaço certo/i }),
  ).toBeVisible();

  const firstCourt = page.locator('a[href^="/quadras/court_"]').first();
  await expect(firstCourt).toBeVisible({ timeout: 30_000 });
  await firstCourt.click();
  await expect(page).toHaveURL(/\/quadras\/court_/);
  await expect(page.getByText(/Disponibilidade/i).first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText(/Grade semanal/i).first()).toBeVisible({
    timeout: 30_000,
  });
}

export async function openCourt(page: Page, courtId: string) {
  await page.goto(`/quadras/${courtId}`);
  await expect(page).toHaveURL(new RegExp(`/quadras/${courtId}$`));
  await expect(page.getByText(/Disponibilidade/i).first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText(/Grade semanal/i).first()).toBeVisible({
    timeout: 30_000,
  });
}

export async function selectDateWithFreeSlot(page: Page, dates: string[]) {
  const dateInput = page.locator('#availability-date');

  for (const date of dates) {
    const availabilityResponse = page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        response.url().includes(`/availability?date=${date}`),
      { timeout: 30_000 },
    );

    await dateInput.fill(date);
    const response = await availabilityResponse;
    expect(
      response.ok(),
      `A API de disponibilidade falhou para ${date} (HTTP ${response.status()}).`,
    ).toBeTruthy();

    const firstFreeSlot = page
      .getByRole('button', { name: /Criar partida em/i })
      .first();

    const hasFreeSlot = await firstFreeSlot
      .waitFor({ state: 'visible', timeout: 5_000 })
      .then(() => true)
      .catch(() => false);

    if (hasFreeSlot) {
      return date;
    }
  }

  throw new Error(
    `Nenhum slot livre encontrado nas datas testadas: ${dates.join(', ')}.`,
  );
}

export async function createMatchOnFirstFreeSlot(page: Page, date: string) {
  const createSlotButtons = page.getByRole('button', {
    name: /Criar partida em/i,
  });

  for (let attempt = 1; attempt <= 5; attempt += 1) {
    const firstFreeSlot = createSlotButtons.first();
    await expect(firstFreeSlot).toBeVisible({ timeout: 20_000 });

    const title = `E2E ${date} ${Date.now()}-${attempt}`;
    await firstFreeSlot.click();

    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog.locator('#create-match-max-players')).toHaveValue('10');
    await expect(dialog.locator('#create-match-price')).toHaveValue('0');
    await dialog.locator('#create-match-title').fill(title);
    await dialog
      .getByRole('button', { name: 'Criar partida', exact: true })
      .click();

    await page.waitForFunction(
      () => {
        if (location.pathname.startsWith('/partidas/match_')) {
          return true;
        }
        const text =
          document.querySelector('[role="dialog"]')?.textContent ?? '';
        return (
          text.includes('horário já foi ocupado') ||
          text.includes('fora da grade') ||
          text.includes('Não foi possível') ||
          text.includes('Não conseguimos')
        );
      },
      { timeout: 30_000 },
    );

    if (page.url().includes('/partidas/match_')) {
      return { title, url: page.url() };
    }

    const dialogText = await dialog.innerText();
    if (!dialogText.includes('horário já foi ocupado')) {
      throw new Error(`Falha ao criar a partida: ${dialogText}`);
    }

    await dialog
      .getByRole('button', { name: 'Cancelar', exact: true })
      .click();
    await expect(dialog).toBeHidden();
    await page.waitForTimeout(800);
  }

  throw new Error(
    'Não foi possível concluir a criação após 5 tentativas de slot livre.',
  );
}

export function matchIdFromUrl(url: string) {
  return new URL(url).pathname.split('/').filter(Boolean).pop() ?? '';
}

export async function localStorageToken(page: Page) {
  return page.evaluate(() => localStorage.getItem('jogafacil_token'));
}

export async function openProfile(page: Page) {
  await page.getByRole('link', { name: 'Meu perfil' }).click();
  await expect(page).toHaveURL(/\/perfil$/);
  await expect(
    page.getByRole('heading', { name: 'Meu perfil' }),
  ).toBeVisible();
}

export type { Role };
