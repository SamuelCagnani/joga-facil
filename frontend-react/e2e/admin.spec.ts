import { expect, test } from '@playwright/test';
import {
  USERS,
  authHeaders,
  expectApiStatus,
  login,
  registerTestUser,
} from './helpers';

test.describe('Admin — papéis e invalidação de sessão', () => {
  test.describe.configure({ mode: 'serial', timeout: 180_000 });

  test('altera papel de usuário de teste, invalida o token antigo e bloqueia alterar o próprio papel', async ({
    page,
    request,
  }) => {
    const target = await registerTestUser(request, 'PLAYER', 'admin-alvo');

    await login(page, USERS.admin);
    await expect(page).toHaveURL(/\/admin/);
    await expect(
      page.getByRole('heading', { name: 'Usuários e papéis' }),
    ).toBeVisible();

    await page.locator('#admin-search').fill(target.email);

    const row = page.locator('table tbody tr').filter({
      hasText: target.email,
    });
    await expect(row).toBeVisible();

    await row
      .getByLabel(`Novo papel de ${target.name}`)
      .selectOption('ORGANIZER');

    const roleSaved = page.waitForResponse(
      (response) =>
        response.request().method() === 'PATCH' &&
        response.url().includes(`/users/${target.user.id}/role`),
    );
    await row.getByRole('button', { name: 'Salvar' }).click();
    await expectApiStatus(
      await roleSaved,
      200,
      'alteração de papel do usuário de teste',
    );

    await expect(
      page.getByText(
        new RegExp(`Papel de .* alterado para Organizador`),
      ),
    ).toBeVisible();

    const me = await request.get('/api/auth/me', {
      headers: authHeaders(target.token),
    });
    expect(
      me.status(),
      'O token emitido antes da troca de papel deve ser invalidado.',
    ).toBe(401);

    await page.locator('#admin-search').fill(USERS.admin.email);

    const selfRow = page.locator('table tbody tr').filter({
      hasText: USERS.admin.email,
    });
    await expect(selfRow).toBeVisible();
    await expect(selfRow.locator('select')).toBeDisabled();
    await expect(
      selfRow.getByText('Não é possível alterar o próprio papel.'),
    ).toBeVisible();
  });
});
