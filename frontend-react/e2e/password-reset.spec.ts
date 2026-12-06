import { expect, test } from '@playwright/test';
import { uniqueSuffix } from './helpers';

test.describe('Recuperação de senha', () => {
  test.describe.configure({ mode: 'serial', timeout: 120_000 });

  test('solicita código e abre a tela de redefinição', async ({ page }) => {
    const email = `reset.${uniqueSuffix()}@example.com`;

    await page.goto('/login');
    await page
      .getByRole('link', { name: 'Esqueci minha senha' })
      .click();

    await expect(page).toHaveURL(/\/esqueci-senha$/);
    await page.locator('#forgot-email').fill(email);
    await page.getByRole('button', { name: 'Enviar código' }).click();

    await expect(page).toHaveURL(/\/redefinir-senha/);
    await expect(
      page.getByRole('heading', { name: 'Defina uma nova senha' }),
    ).toBeVisible();
    await expect(page.locator('#reset-code')).toBeVisible();
    await expect(page.locator('#reset-password')).toBeVisible();
  });
});
