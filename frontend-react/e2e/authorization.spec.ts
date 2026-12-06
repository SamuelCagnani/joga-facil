import { expect, test } from '@playwright/test';
import {
  AUTH_DATES,
  USERS,
  apiLogin,
  authHeaders,
  createEstablishmentViaApi,
  createMatchViaApi,
  expectApiStatus,
  findFreeSlot,
  getFirstCourt,
  registerTestUser,
  safeCancelMatch,
  uniqueSuffix,
} from './helpers';

test.describe('Autorização e rotas protegidas', () => {
  test.describe.configure({ mode: 'serial', timeout: 180_000 });

  test('anônimo em /painel é redirecionado para o login', async ({ page }) => {
    await page.goto('/painel');

    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole('heading', { name: 'Entre na sua conta' }),
    ).toBeVisible();
  });

  test('jogador não pode cancelar partida de outro usuário via API', async ({
    request,
  }) => {
    const organizer = await apiLogin(request, USERS.organizer);
    const player = await apiLogin(request, USERS.player);
    const court = await getFirstCourt(request);
    const slot = await findFreeSlot(request, court.id, AUTH_DATES);

    const match = await createMatchViaApi(request, organizer.token, {
      court_id: court.id,
      title: `E2E Autorização ${uniqueSuffix()}`,
      date: slot.date,
      start_time: slot.start,
      end_time: slot.end,
      max_players: 10,
      price_per_player: 0,
    });

    try {
      await expectApiStatus(
        await request.delete(`/api/matches/${match.id}`, {
          headers: authHeaders(player.token),
        }),
        403,
        'cancelamento de partida de outro usuário pelo jogador',
      );

      const detail = await request.get(`/api/matches/${match.id}`);
      await expectApiStatus(detail, 200, 'consulta da partida após o 403');
      const body = (await detail.json()) as {
        match: { status: string };
      };
      expect(body.match.status).toBe('OPEN');
    } finally {
      await safeCancelMatch(request, organizer.token, match.id);
    }
  });

  test('dono não pode editar estabelecimento de outro dono via API', async ({
    request,
  }) => {
    const ownerOne = await registerTestUser(request, 'OWNER', 'dono1');
    const ownerTwo = await registerTestUser(request, 'OWNER', 'dono2');
    const establishmentName = `E2E Estabelecimento ${uniqueSuffix()}`;

    const establishment = await createEstablishmentViaApi(
      request,
      ownerOne.token,
      {
        name: establishmentName,
        address: 'Rua da Autorização, 200 - São Paulo',
        description: 'Criado para validar a autorização entre donos.',
      },
    );

    try {
      await expectApiStatus(
        await request.patch(`/api/establishments/${establishment.id}`, {
          headers: authHeaders(ownerTwo.token),
          data: { name: `${establishmentName} Invadido` },
        }),
        403,
        'edição de estabelecimento de outro dono',
      );

      await expectApiStatus(
        await request.patch(`/api/establishments/${establishment.id}`, {
          headers: authHeaders(ownerOne.token),
          data: { name: `${establishmentName} Atualizado` },
        }),
        200,
        'edição do próprio estabelecimento pelo dono',
      );
    } finally {
      await request.delete(`/api/establishments/${establishment.id}`, {
        headers: authHeaders(ownerOne.token),
      });
    }
  });
});
