import { expect, test } from '@playwright/test';

test.describe('OAuth Google', () => {
  test.describe.configure({ mode: 'serial', timeout: 120_000 });

  test('login exibe o botão e inicia o fluxo como PLAYER', async ({
    page,
  }) => {
    await page.goto('/login');

    const button = page.getByTestId('google-oauth-button');
    await expect(button).toBeVisible({ timeout: 30_000 });
    await expect(button).toHaveAttribute(
      'href',
      '/api/auth/google/start?role=PLAYER',
    );
    await expect(
      page.getByText('Entrar com Google', { exact: true }),
    ).toBeVisible();
  });

  test('cadastros exibem o botão com o papel correto', async ({ page }) => {
    await page.goto('/cadastro');
    const playerButton = page.getByTestId('google-oauth-button');
    await expect(playerButton).toBeVisible({ timeout: 30_000 });
    await expect(playerButton).toHaveAttribute(
      'href',
      '/api/auth/google/start?role=PLAYER',
    );
    await expect(
      page.getByText('Criar conta com Google', { exact: true }),
    ).toBeVisible();

    await page.goto('/cadastro-dono');
    const ownerButton = page.getByTestId('google-oauth-button');
    await expect(ownerButton).toBeVisible({ timeout: 30_000 });
    await expect(ownerButton).toHaveAttribute(
      'href',
      '/api/auth/google/start?role=OWNER',
    );
    await expect(
      page.getByText('Criar conta de dono com Google', { exact: true }),
    ).toBeVisible();
  });

  test('callback de erro mostra mensagem amigável', async ({ page }) => {
    await page.goto('/oauth/callback?error=email_exists');

    await expect(
      page.getByRole('heading', { name: 'Não foi possível entrar' }),
    ).toBeVisible();
    await expect(
      page.getByText(/Já existe uma conta com este e-mail usando senha/i),
    ).toBeVisible();
    await expect(
      page.getByRole('link', { name: 'Ir para o login' }),
    ).toBeVisible();
  });
});
