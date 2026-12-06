import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';

export interface Credentials {
  email: string;
  password: string;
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

export async function login(page: Page, credentials: Credentials) {
  await page.goto('/login');
  await page.locator('#login-email').fill(credentials.email);
  await page.locator('#login-password').fill(credentials.password);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(
    page.getByRole('button', { name: 'Sair da conta' }),
  ).toBeVisible({ timeout: 30_000 });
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
