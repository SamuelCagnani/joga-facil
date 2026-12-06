import { expect, test } from '@playwright/test';
import {
  TEST_DATES,
  USERS,
  createMatchOnFirstFreeSlot,
  localStorageToken,
  login,
  matchIdFromUrl,
  openFirstCourt,
  safeCancelMatch,
  selectDateWithFreeSlot,
} from './helpers';

test.describe('Fluxos JogaFácil', () => {
  test.describe.configure({ mode: 'serial' });

  test('landing carrega e mostra JogaFácil', async ({ page }) => {
    await page.goto('/');

    await expect(page).toHaveTitle(/JogaFácil/i);
    await expect(page.getByText('JogaFácil').first()).toBeVisible();
    await expect(
      page.getByRole('heading', { name: /Encontre sua quadra/i }),
    ).toBeVisible();
  });

  test('login do jogador e navegação para quadras', async ({ page }) => {
    await login(page, USERS.player);

    await page
      .getByRole('link', { name: 'Quadras', exact: true })
      .first()
      .click();

    await expect(page).toHaveURL(/\/quadras$/);
    await expect(
      page.getByRole('heading', { name: /Encontre o espaço certo/i }),
    ).toBeVisible();
  });

  test('primeira quadra exibe grade e disponibilidade', async ({ page }) => {
    await login(page, USERS.player);
    await openFirstCourt(page);

    await expect(page.getByText(/horários livres/i).first()).toBeVisible({
      timeout: 30_000,
    });
    await expect(page.getByText(/Funcionamento/i).first()).toBeVisible();
    await expect(page.getByText('Segunda-feira').first()).toBeVisible();
  });

  test('jogador cria partida em slot livre', async ({ page, request }) => {
    await login(page, USERS.player);
    await openFirstCourt(page);

    const date = await selectDateWithFreeSlot(page, TEST_DATES);
    const { title, url } = await createMatchOnFirstFreeSlot(page, date);
    const matchId = matchIdFromUrl(url);
    const token = await localStorageToken(page);

    try {
      expect(url).toMatch(/\/partidas\/match_[0-9a-f]+/);
      await expect(page).toHaveURL(/\/partidas\/match_[0-9a-f]+/);
      await expect(page.getByRole('heading', { level: 1 })).toContainText(
        title,
      );
      await expect(
        page.getByText(/Partida criada com sucesso/i),
      ).toBeVisible();
    } finally {
      if (token && matchId) {
        await safeCancelMatch(request, token, matchId);
      }
    }
  });

  test('login do dono e abertura do painel', async ({ page }) => {
    await login(page, USERS.owner);

    await expect(page).toHaveURL(/\/painel/);
    await expect(
      page.getByRole('heading', { name: 'Painel do dono' }),
    ).toBeVisible();
    await expect(
      page.getByRole('heading', { name: 'Seus espaços' }),
    ).toBeVisible();
    await expect(
      page.getByRole('button', { name: 'Novo estabelecimento' }),
    ).toBeVisible();

    await page.getByRole('tab', { name: 'Quadras' }).click();
    await expect(
      page.getByRole('heading', { name: 'Suas quadras' }),
    ).toBeVisible();

    const hasCourtTable = await page
      .locator('table')
      .isVisible()
      .catch(() => false);
    const hasCourtEmptyState = await page
      .getByText(/Nenhuma quadra cadastrada/i)
      .isVisible()
      .catch(() => false);

    expect(hasCourtTable || hasCourtEmptyState).toBeTruthy();
  });
});
