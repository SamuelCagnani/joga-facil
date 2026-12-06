import { expect, test } from '@playwright/test';
import {
  OWNER_DATES,
  USERS,
  apiLogin,
  cancelMatchViaApi,
  createMatchOnFirstFreeSlot,
  createMatchViaApi,
  deleteCourtViaApi,
  deleteEstablishmentViaApi,
  expectApiStatus,
  findCourtByName,
  findEstablishmentByName,
  findFreeSlot,
  login,
  matchIdFromUrl,
  openCourt,
  safeCancelMatch,
  selectDateWithFreeSlot,
  uniqueSuffix,
  weekdayIndex,
} from './helpers';

interface OwnerState {
  ownerToken?: string;
  establishmentId?: string;
  establishmentName: string;
  courtId?: string;
  courtName: string;
}

const state: OwnerState = {
  establishmentName: '',
  courtName: '',
};

test.describe('Dono — gestão completa', () => {
  test.describe.configure({ mode: 'serial', timeout: 180_000 });

  test.beforeAll(async ({ request }) => {
    state.ownerToken = (await apiLogin(request, USERS.owner)).token;
  });

  test.afterAll(async ({ request }) => {
    if (!state.ownerToken) {
      return;
    }
    if (state.establishmentId) {
      if (state.courtId) {
        await deleteCourtViaApi(
          request,
          state.ownerToken,
          state.courtId,
        ).catch(() => undefined);
      }
      await deleteEstablishmentViaApi(
        request,
        state.ownerToken,
        state.establishmentId,
      ).catch(() => undefined);
    }
  });

  test('cria estabelecimento e quadra pela UI e configura a grade semanal', async ({
    page,
    request,
  }) => {
    const suffix = uniqueSuffix();
    state.establishmentName = `E2E Arena ${suffix}`;
    state.courtName = `E2E Quadra ${suffix}`;

    await login(page, USERS.owner);
    await expect(
      page.getByRole('heading', { name: 'Painel do dono' }),
    ).toBeVisible();

    await page.getByRole('button', { name: 'Novo estabelecimento' }).click();
    const establishmentDialog = page.getByRole('dialog');
    await expect(
      establishmentDialog.getByRole('heading', {
        name: 'Novo estabelecimento',
      }),
    ).toBeVisible();
    await establishmentDialog
      .locator('#establishment-name')
      .fill(state.establishmentName);
    await establishmentDialog
      .locator('#establishment-address')
      .fill('Rua do Teste E2E, 100 - São Paulo');
    await establishmentDialog
      .locator('#establishment-description')
      .fill('Espaço criado pelo teste automatizado.');
    await establishmentDialog
      .getByRole('button', { name: 'Criar estabelecimento' })
      .click();

    await expect(page.getByText('Estabelecimento criado.')).toBeVisible();
    await expect(establishmentDialog).toBeHidden();
    await expect(
      page.getByRole('heading', { name: state.establishmentName }),
    ).toBeVisible();

    await page.getByRole('tab', { name: 'Quadras' }).click();
    await expect(
      page.getByRole('heading', { name: 'Suas quadras' }),
    ).toBeVisible();
    await page.getByRole('button', { name: 'Nova quadra' }).click();

    const courtDialog = page.getByRole('dialog');
    await expect(
      courtDialog.getByRole('heading', { name: 'Nova quadra' }),
    ).toBeVisible();
    await courtDialog
      .locator('#court-establishment')
      .selectOption({ label: state.establishmentName });
    await courtDialog.locator('#court-name').fill(state.courtName);
    await courtDialog.locator('#court-sport').fill('Society');
    await courtDialog.locator('#court-price').fill('150');
    await courtDialog.getByRole('button', { name: 'Criar quadra' }).click();

    await expect(page.getByText('Quadra criada.')).toBeVisible();
    await expect(courtDialog).toBeHidden();
    await expect(page.getByText(state.courtName).first()).toBeVisible();

    const establishment = await findEstablishmentByName(
      request,
      state.ownerToken!,
      state.establishmentName,
    );
    expect(
      establishment,
      'O estabelecimento criado pela UI deve existir na API.',
    ).toBeTruthy();
    state.establishmentId = establishment!.id;

    const court = await findCourtByName(
      request,
      state.establishmentId,
      state.courtName,
    );
    expect(court, 'A quadra criada pela UI deve existir na API.').toBeTruthy();
    state.courtId = court!.id;

    await page.getByRole('tab', { name: 'Grade semanal' }).click();
    await expect(
      page.getByRole('heading', { name: 'Horários de funcionamento' }),
    ).toBeVisible();

    const scheduleLoaded = page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        response.url().includes(`/courts/${state.courtId}/schedule`) &&
        response.status() === 200,
    );
    await page.locator('#schedule-court').selectOption(state.courtId!);
    await scheduleLoaded;

    const switches = page.getByRole('switch', { name: 'Aberto' });
    await expect(switches).toHaveCount(7);
    await expect(switches.first()).toHaveAttribute('aria-checked', 'false');

    for (let index = 0; index < 7; index += 1) {
      const daySwitch = switches.nth(index);
      if ((await daySwitch.getAttribute('aria-checked')) !== 'true') {
        await daySwitch.click();
      }
      await expect(daySwitch).toHaveAttribute('aria-checked', 'true');
    }

    const scheduleSaved = page.waitForResponse(
      (response) =>
        response.request().method() === 'PUT' &&
        response.url().includes(`/courts/${state.courtId}/schedule`),
    );
    await page.getByRole('button', { name: 'Salvar grade' }).click();
    await expectApiStatus(
      await scheduleSaved,
      200,
      'salvamento da grade semanal',
    );
    await expect(page.getByText('Grade semanal salva.')).toBeVisible();
  });

  test('abre a ocupação da quadra criada', async ({ page }) => {
    await login(page, USERS.owner);
    await page.goto('/painel?aba=occupancy');

    await expect(
      page.getByRole('heading', { name: 'Agenda do dia' }),
    ).toBeVisible();
    await page.locator('#occupancy-court').selectOption(state.courtId!);

    const date = OWNER_DATES[0];
    const availabilityLoaded = page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        response.url().includes(`/courts/${state.courtId}/availability`) &&
        response.url().includes(`date=${date}`) &&
        response.status() === 200,
    );
    await page.locator('#occupancy-date').fill(date);
    await availabilityLoaded;

    await expect(page.getByText(/Slots do dia/i)).toBeVisible();
    await expect(page.getByText(/08:00\s*–\s*09:00/).first()).toBeVisible();
    await expect(page.getByText(/Ocupação de/i).first()).toBeVisible();
  });

  test('dono cria partida na própria quadra e cancela pela UI', async ({
    page,
    request,
  }) => {
    await login(page, USERS.owner);
    await openCourt(page, state.courtId!);

    const date = await selectDateWithFreeSlot(page, OWNER_DATES);
    const { title, url } = await createMatchOnFirstFreeSlot(page, date);
    const matchId = matchIdFromUrl(url);

    try {
      await expect(page).toHaveURL(new RegExp(`/partidas/${matchId}$`));
      await expect(page.getByRole('heading', { level: 1 })).toContainText(
        title,
      );
      await expect(
        page.getByText(/Partida criada com sucesso/i),
      ).toBeVisible();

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
      await safeCancelMatch(request, state.ownerToken!, matchId);
    }
  });

  test('dono cancela partida criada por jogador na própria quadra', async ({
    page,
    request,
  }) => {
    const player = await apiLogin(request, USERS.player);
    const slot = await findFreeSlot(request, state.courtId!, OWNER_DATES);
    const title = `E2E Dono Cancela ${uniqueSuffix()}`;

    const match = await createMatchViaApi(request, player.token, {
      court_id: state.courtId!,
      title,
      date: slot.date,
      start_time: slot.start,
      end_time: slot.end,
      max_players: 10,
      price_per_player: 0,
    });

    try {
      await login(page, USERS.owner);
      await page.goto(`/partidas/${match.id}`);
      await expect(page.getByRole('heading', { level: 1 })).toContainText(
        title,
      );
      await expect(
        page.getByRole('button', { name: 'Cancelar partida' }),
      ).toBeVisible();

      await page.getByRole('button', { name: 'Cancelar partida' }).click();
      const dialog = page.getByRole('dialog');
      await expect(
        dialog.getByRole('heading', { name: 'Cancelar esta partida?' }),
      ).toBeVisible();
      await dialog.getByRole('button', { name: 'Sim, cancelar' }).click();

      await expect(
        page.getByText('Partida cancelada e horário liberado.'),
      ).toBeVisible();
    } finally {
      await safeCancelMatch(request, player.token, match.id);
    }
  });

  test('bloqueia grade e exclusão com reserva futura e libera após cancelar', async ({
    page,
    request,
  }) => {
    const player = await apiLogin(request, USERS.player);
    const slot = await findFreeSlot(request, state.courtId!, OWNER_DATES);
    const title = `E2E Reserva Bloqueio ${uniqueSuffix()}`;

    const match = await createMatchViaApi(request, player.token, {
      court_id: state.courtId!,
      title,
      date: slot.date,
      start_time: slot.start,
      end_time: slot.end,
      max_players: 10,
      price_per_player: 0,
    });

    try {
      await login(page, USERS.owner);

      await page.goto('/painel?aba=schedule');
      await expect(
        page.getByRole('heading', { name: 'Horários de funcionamento' }),
      ).toBeVisible();

      const scheduleLoaded = page.waitForResponse(
        (response) =>
          response.request().method() === 'GET' &&
          response.url().includes(`/courts/${state.courtId}/schedule`) &&
          response.status() === 200,
      );
      await page.locator('#schedule-court').selectOption(state.courtId!);
      await scheduleLoaded;
      await page.waitForTimeout(500);

      const daySwitch = page
        .getByRole('switch', { name: 'Aberto' })
        .nth(weekdayIndex(slot.date));
      await expect(daySwitch).toHaveAttribute('aria-checked', 'true');
      await daySwitch.click();
      await expect(daySwitch).toHaveAttribute('aria-checked', 'false');

      const scheduleSave = page.waitForResponse(
        (response) =>
          response.request().method() === 'PUT' &&
          response.url().includes(`/courts/${state.courtId}/schedule`),
      );
      await page.getByRole('button', { name: 'Salvar grade' }).click();
      await expectApiStatus(
        await scheduleSave,
        409,
        'bloqueio de alteração da grade com reserva futura',
      );
      await expect(
        page
          .getByText(/Existem reservas futuras em conflito com a nova grade/i)
          .first(),
      ).toBeVisible();

      await page.getByRole('tab', { name: 'Quadras' }).click();
      await expect(
        page.getByRole('heading', { name: 'Suas quadras' }),
      ).toBeVisible();

      const deleteButton = page.getByRole('button', {
        name: `Excluir ${state.courtName}`,
      });
      await expect(deleteButton).toBeVisible();
      await deleteButton.click();

      const courtDialog = page.getByRole('dialog');
      await expect(
        courtDialog.getByRole('heading', { name: 'Excluir quadra?' }),
      ).toBeVisible();

      const blockedDelete = page.waitForResponse(
        (response) =>
          response.request().method() === 'DELETE' &&
          response.url().includes(`/api/courts/${state.courtId}`),
      );
      await courtDialog
        .getByRole('button', { name: 'Excluir', exact: true })
        .click();
      await expectApiStatus(
        await blockedDelete,
        409,
        'exclusão de quadra com reserva futura',
      );
      await expect(
        page
          .getByText(/Existem reservas futuras para esta quadra/i)
          .first(),
      ).toBeVisible();

      await cancelMatchViaApi(request, player.token, match.id);

      const removedCourt = page.waitForResponse(
        (response) =>
          response.request().method() === 'DELETE' &&
          response.url().includes(`/api/courts/${state.courtId}`),
      );
      await courtDialog
        .getByRole('button', { name: 'Excluir', exact: true })
        .click();
      await expectApiStatus(
        await removedCourt,
        204,
        'exclusão da quadra após cancelar a reserva',
      );
      await expect(page.getByText('Quadra removida.')).toBeVisible();
      await expect(courtDialog).toBeHidden();
      state.courtId = undefined;

      await page.getByRole('tab', { name: 'Estabelecimentos' }).click();
      await expect(
        page.getByRole('heading', { name: state.establishmentName }),
      ).toBeVisible();

      await page
        .getByRole('button', {
          name: `Excluir ${state.establishmentName}`,
        })
        .click();
      const establishmentDialog = page.getByRole('dialog');
      await expect(
        establishmentDialog.getByRole('heading', {
          name: 'Excluir estabelecimento?',
        }),
      ).toBeVisible();

      const removedEstablishment = page.waitForResponse(
        (response) =>
          response.request().method() === 'DELETE' &&
          response
            .url()
            .includes(`/api/establishments/${state.establishmentId}`),
      );
      await establishmentDialog
        .getByRole('button', { name: 'Excluir', exact: true })
        .click();
      await expectApiStatus(
        await removedEstablishment,
        204,
        'exclusão do estabelecimento após remover a quadra',
      );
      await expect(
        page.getByText('Estabelecimento removido.'),
      ).toBeVisible();
      state.establishmentId = undefined;
    } finally {
      await safeCancelMatch(request, state.ownerToken!, match.id);
    }
  });
});
