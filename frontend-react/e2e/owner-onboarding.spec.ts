import { expect, test } from '@playwright/test';
import {
  USERS,
  apiLogin,
  authHeaders,
  deleteCourtViaApi,
  deleteEstablishmentViaApi,
  expectApiStatus,
  findCourtByName,
  findEstablishmentByName,
  localStorageToken,
  uniqueSuffix,
} from './helpers';

interface OnboardingState {
  token?: string;
  establishmentId?: string;
  courtOneId?: string;
  courtTwoId?: string;
}

const state: OnboardingState = {};

test.describe('Dono — onboarding completo', () => {
  test.describe.configure({ mode: 'serial', timeout: 240_000 });

  test.afterAll(async ({ request }) => {
    if (!state.token) {
      return;
    }

    if (state.courtOneId) {
      await deleteCourtViaApi(
        request,
        state.token,
        state.courtOneId,
      ).catch(() => undefined);
    }
    if (state.courtTwoId) {
      await deleteCourtViaApi(
        request,
        state.token,
        state.courtTwoId,
      ).catch(() => undefined);
    }
    if (state.establishmentId) {
      await deleteEstablishmentViaApi(
        request,
        state.token,
        state.establishmentId,
      ).catch(() => undefined);
    }
  });

  test('cria conta de dono, primeiro estabelecimento, duas quadras, grade e ocupação', async ({
    page,
    request,
  }) => {
    const suffix = uniqueSuffix();
    const ownerName = `Dono Onboarding ${suffix}`;
    const baseEmail =
      process.env.E2E_EMAIL?.trim() || 'samuelcagnani@gmail.com';
    const [emailLocal, emailDomain] = baseEmail.split('@');
    const email = `${emailLocal}+owner-${suffix}@${emailDomain}`;
    const password = 'senha1234';
    const establishmentName = `Onboarding Arena ${suffix}`;
    const courtOneName = `Onboarding Quadra 1 ${suffix}`;
    const courtTwoName = `Onboarding Quadra 2 ${suffix}`;
    const occupancyDate = '2027-06-01';

    await page.goto('/cadastro-dono');
    await expect(
      page.getByRole('heading', { name: 'Crie sua conta de dono' }),
    ).toBeVisible();
    await expect(page.getByText(/Próximo passo/i)).toBeVisible();
    await expect(
      page.getByText(/vários estabelecimentos e quantas quadras precisar/i),
    ).toBeVisible();

    await page.locator('#register-name').fill(ownerName);
    await page.locator('#register-email').fill(email);
    await page.locator('#register-password').fill(password);
    await page.locator('#register-confirm').fill(password);
    await page
      .getByRole('button', { name: 'Criar conta de dono' })
      .click();

    await expect(page).toHaveURL(/\/verificar-email/);
    await expect(
      page.getByRole('heading', { name: 'Confirme seu e-mail' }),
    ).toBeVisible();
    await expect(page.getByText(email)).toBeVisible();

    await page.goto('/login');
    await page.locator('#login-email').fill(email);
    await page.locator('#login-password').fill(password);
    await page
      .getByRole('button', { name: 'Entrar', exact: true })
      .click();
    await expect(page).toHaveURL(/\/verificar-email/);
    await expect(
      page.getByRole('heading', { name: 'Confirme seu e-mail' }),
    ).toBeVisible();

    const admin = await apiLogin(request, USERS.admin);
    const usuarios = await request.get('/api/users', {
      headers: authHeaders(admin.token),
    });
    await expectApiStatus(usuarios, 200, 'listagem de usuários (admin)');
    const lista = (await usuarios.json()) as Array<{
      id: string;
      email: string;
    }>;
    const pendente = lista.find((usuario) => usuario.email === email);
    expect(
      pendente,
      'A conta recém-criada deve aparecer para o admin.',
    ).toBeTruthy();

    const verificado = await request.patch(
      `/api/users/${pendente!.id}/verify`,
      { headers: authHeaders(admin.token) },
    );
    await expectApiStatus(
      verificado,
      200,
      'verificação manual de e-mail pelo admin',
    );

    await page.goto('/login');
    await page.locator('#login-email').fill(email);
    await page.locator('#login-password').fill(password);
    await page
      .getByRole('button', { name: 'Entrar', exact: true })
      .click();

    await expect(page).toHaveURL(/\/painel/);
    await expect(
      page.getByRole('heading', { name: 'Painel do dono' }),
    ).toBeVisible();
    await expect(
      page.getByText('Nenhum estabelecimento cadastrado'),
    ).toBeVisible();

    for (const tab of [
      'Estabelecimentos',
      'Quadras',
      'Grade semanal',
      'Ocupação',
    ]) {
      await expect(page.getByRole('tab', { name: tab })).toBeVisible();
    }

    const token = await localStorageToken(page);
    expect(token, 'A conta verificada deve ter um token salvo.').toBeTruthy();
    state.token = token!;

    await page
      .getByRole('button', { name: 'Criar estabelecimento' })
      .click();
    const establishmentDialog = page.getByRole('dialog');
    await expect(
      establishmentDialog.getByRole('heading', {
        name: 'Novo estabelecimento',
      }),
    ).toBeVisible();
    await establishmentDialog
      .locator('#establishment-name')
      .fill(establishmentName);
    await establishmentDialog
      .locator('#establishment-address')
      .fill('Rua do Onboarding, 100');
    await establishmentDialog
      .locator('#establishment-description')
      .fill('Criado pelo E2E de onboarding.');
    await establishmentDialog
      .getByRole('button', { name: 'Criar estabelecimento' })
      .click();

    await expect(page.getByText('Estabelecimento criado.')).toBeVisible();
    await expect(establishmentDialog).toBeHidden();
    await expect(
      page.getByRole('heading', { name: establishmentName }),
    ).toBeVisible();

    const establishment = await findEstablishmentByName(
      request,
      state.token,
      establishmentName,
    );
    expect(establishment, 'O estabelecimento deve existir na API.').toBeTruthy();
    state.establishmentId = establishment!.id;

    await page.getByRole('tab', { name: 'Quadras' }).click();
    await expect(
      page.getByRole('heading', { name: 'Suas quadras' }),
    ).toBeVisible();

    const createCourt = async (name: string, price: string) => {
      await page.getByRole('button', { name: 'Nova quadra' }).click();
      const courtDialog = page.getByRole('dialog');
      await expect(
        courtDialog.getByRole('heading', { name: 'Nova quadra' }),
      ).toBeVisible();
      await courtDialog
        .locator('#court-establishment')
        .selectOption({ label: establishmentName });
      await courtDialog.locator('#court-name').fill(name);
      await courtDialog.locator('#court-sport').fill('Society');
      await courtDialog.locator('#court-price').fill(price);
      await courtDialog
        .getByRole('button', { name: 'Criar quadra' })
        .click();

      await expect(page.getByText('Quadra criada.')).toBeVisible();
      await expect(courtDialog).toBeHidden();
      await expect(page.getByText(name).first()).toBeVisible();
    };

    await createCourt(courtOneName, '140');
    await createCourt(courtTwoName, '160');

    const courtOne = await findCourtByName(
      request,
      state.establishmentId,
      courtOneName,
    );
    const courtTwo = await findCourtByName(
      request,
      state.establishmentId,
      courtTwoName,
    );
    expect(courtOne, 'A primeira quadra deve existir na API.').toBeTruthy();
    expect(courtTwo, 'A segunda quadra deve existir na API.').toBeTruthy();
    state.courtOneId = courtOne!.id;
    state.courtTwoId = courtTwo!.id;

    await page.getByRole('tab', { name: 'Grade semanal' }).click();
    await expect(
      page.getByRole('heading', { name: 'Horários de funcionamento' }),
    ).toBeVisible();

    const scheduleLoaded = page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        response.url().includes(`/courts/${state.courtOneId}/schedule`) &&
        response.status() === 200,
    );
    await page.locator('#schedule-court').selectOption(state.courtOneId!);
    await scheduleLoaded;

    const switches = page.getByRole('switch', { name: 'Aberto' });
    await expect(switches).toHaveCount(7);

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
        response.url().includes(`/courts/${state.courtOneId}/schedule`),
    );
    await page.getByRole('button', { name: 'Salvar grade' }).click();
    await expectApiStatus(
      await scheduleSaved,
      200,
      'salvar a grade do onboarding',
    );
    await expect(page.getByText('Grade semanal salva.')).toBeVisible();

    await page.getByRole('tab', { name: 'Ocupação' }).click();
    await expect(
      page.getByRole('heading', { name: 'Agenda do dia' }),
    ).toBeVisible();
    await page.locator('#occupancy-court').selectOption(state.courtOneId!);

    const availabilityLoaded = page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        response.url().includes(`/courts/${state.courtOneId}/availability`) &&
        response.url().includes(`date=${occupancyDate}`) &&
        response.status() === 200,
    );
    await page.locator('#occupancy-date').fill(occupancyDate);
    await availabilityLoaded;

    await expect(page.getByText(/Slots do dia/i)).toBeVisible();
    await expect(page.getByText(/08:00\s*–\s*09:00/).first()).toBeVisible();
  });
});
