import { expect, test } from '@playwright/test';
import {
  PLAYER_DATES,
  USERS,
  apiLogin,
  createMatchOnFirstFreeSlot,
  createMatchViaApi,
  findFreeSlot,
  getFirstCourt,
  login,
  logout,
  localStorageToken,
  matchIdFromUrl,
  openFirstCourt,
  openProfile,
  registerTestUser,
  safeCancelMatch,
  selectDateWithFreeSlot,
  uniqueSuffix,
} from './helpers';

test.describe('Jogador — usabilidade completa', () => {
  test.describe.configure({ mode: 'serial', timeout: 180_000 });

  test('cria partida em slot livre, vê em Minhas partidas e cancela a própria partida', async ({
    page,
    request,
  }) => {
    await login(page, USERS.player);
    await openFirstCourt(page);

    const date = await selectDateWithFreeSlot(page, PLAYER_DATES);
    const { title, url } = await createMatchOnFirstFreeSlot(page, date);
    const matchId = matchIdFromUrl(url);
    const token = await localStorageToken(page);

    expect(token, 'Token do jogador deve existir após o login.').toBeTruthy();

    try {
      await expect(page).toHaveURL(new RegExp(`/partidas/${matchId}$`));
      await expect(page.getByRole('heading', { level: 1 })).toContainText(
        title,
      );
      await expect(
        page.getByText(/Partida criada com sucesso/i),
      ).toBeVisible();

      await page
        .getByRole('link', { name: 'Minhas partidas', exact: true })
        .first()
        .click();
      await expect(page).toHaveURL(/\/minhas-partidas$/);

      const card = page.locator(`a[href="/partidas/${matchId}"]`);
      await expect(card).toBeVisible();
      await expect(card).toContainText('Organizando');

      await card.click();
      await page.getByRole('button', { name: 'Cancelar partida' }).click();

      const dialog = page.getByRole('dialog');
      await expect(
        dialog.getByRole('heading', { name: 'Cancelar esta partida?' }),
      ).toBeVisible();
      await dialog.getByRole('button', { name: 'Sim, cancelar' }).click();

      await expect(
        page.getByText('Partida cancelada e horário liberado.'),
      ).toBeVisible();
      await expect(page).toHaveURL(/\/partidas$/);
    } finally {
      await safeCancelMatch(request, token!, matchId);
    }
  });

  test('entra e sai de partida de outro usuário e Minhas partidas reflete', async ({
    page,
    request,
  }) => {
    const organizer = await apiLogin(request, USERS.organizer);
    const court = await getFirstCourt(request);
    const slot = await findFreeSlot(request, court.id, PLAYER_DATES);
    const title = `E2E Entrada ${uniqueSuffix()}`;

    const match = await createMatchViaApi(request, organizer.token, {
      court_id: court.id,
      title,
      date: slot.date,
      start_time: slot.start,
      end_time: slot.end,
      max_players: 10,
      price_per_player: 0,
    });

    try {
      await login(page, USERS.player);
      await page.goto(`/partidas/${match.id}`);
      await expect(page.getByRole('heading', { level: 1 })).toContainText(
        title,
      );

      await page.getByRole('button', { name: 'Entrar na partida' }).click();
      await expect(
        page.getByText('Sua vaga foi confirmada. Bom jogo!'),
      ).toBeVisible();
      await expect(
        page.getByText('Sua vaga está confirmada. Bom jogo!'),
      ).toBeVisible();

      await page
        .getByRole('link', { name: 'Minhas partidas', exact: true })
        .first()
        .click();
      await expect(page).toHaveURL(/\/minhas-partidas$/);

      const card = page.locator(`a[href="/partidas/${match.id}"]`);
      await expect(card).toBeVisible();
      await expect(card).toContainText('Participando');

      await card.click();
      await page.getByRole('button', { name: 'Sair da partida' }).click();
      await expect(page.getByText('Você saiu da partida.')).toBeVisible();
      await expect(
        page.getByRole('button', { name: 'Entrar na partida' }),
      ).toBeVisible();

      await page
        .getByRole('link', { name: 'Minhas partidas', exact: true })
        .first()
        .click();
      await expect(page).toHaveURL(/\/minhas-partidas$/);
      await expect(page.locator(`a[href="/partidas/${match.id}"]`)).toHaveCount(
        0,
      );
    } finally {
      await safeCancelMatch(request, organizer.token, match.id);
    }
  });

  test('altera nome e senha no perfil, sai e entra com a senha nova', async ({
    page,
    request,
  }) => {
    const user = await registerTestUser(request, 'PLAYER', 'perfil');
    const newName = `${user.name} Atualizado`;
    const newPassword = `Nova@${uniqueSuffix()}`;

    await login(page, { email: user.email, password: user.password });
    await openProfile(page);

    const oldToken = await localStorageToken(page);
    expect(oldToken, 'Token deve existir antes da alteração.').toBeTruthy();

    await page.locator('#profile-name').fill(newName);
    await page.locator('#profile-password').fill(newPassword);
    await page.locator('#profile-confirm-password').fill(newPassword);
    await page.getByRole('button', { name: 'Salvar alterações' }).click();

    await expect(
      page.getByText('Perfil atualizado e nova senha ativada.'),
    ).toBeVisible();

    const newToken = await localStorageToken(page);
    expect(newToken, 'Um novo token deve ser emitido.').toBeTruthy();
    expect(newToken).not.toBe(oldToken);

    await logout(page);
    await login(page, { email: user.email, password: newPassword });

    await expect(page.locator('header').getByText(newName)).toBeVisible();

    await openProfile(page);
    await expect(page.locator('#profile-name')).toHaveValue(newName);
  });
});
