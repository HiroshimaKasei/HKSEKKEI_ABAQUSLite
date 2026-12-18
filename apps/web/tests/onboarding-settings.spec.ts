import { expect, test } from '@playwright/test'

/**
 * First-run guide, Dashboard checklist and Settings. This spec deliberately
 * does not use the shared fixture, which marks the guide as already seen.
 */
test.beforeEach(async ({ context, request }) => {
  await context.addInitScript(() => {
    try {
      window.localStorage.setItem('abaqus-qol.language', 'en')
    } catch {
      // A blocked storage API leaves the Japanese default; assertions fail loudly.
    }
  })
  // Settings are shared by every spec using this test server; start from defaults.
  const view = await (await request.get('/api/settings')).json()
  await request.put('/api/settings', {
    data: {
      ...view.settings,
      solver: { launcher: '', cpus: 1 },
      defaults: { simulation: 'compression', mesh_size_2d: null, mesh_size_3d: null, axial_size_3d: null },
      updates: { check_on_launch: true },
      imports: { join_tolerance: 0.02 },
    },
  })
})

test('the welcome guide opens once, saves the chosen simulation type and can be reopened', async ({ page }) => {
  await page.goto('/#dashboard')
  const guide = page.getByRole('dialog', { name: 'Welcome guide' })
  await expect(guide).toBeVisible()
  await expect(guide.getByRole('heading', { name: 'Welcome to Abaqus-Lite' })).toBeVisible()
  await expect(guide.getByText('Step 1 of 4')).toBeVisible()

  await guide.getByTestId('onboarding-next').click()
  await expect(guide.getByRole('heading', { name: 'Check the Abaqus solver' })).toBeVisible()
  // The test server provides a launcher double through the environment.
  await expect(guide.getByTestId('solver-status')).toContainText('Abaqus is ready')

  await guide.getByTestId('onboarding-next').click()
  await guide.getByRole('radio', { name: /2D holding force/i }).check()
  await guide.getByTestId('onboarding-next').click()
  await expect(guide.getByRole('heading', { name: 'Files and your desktop' })).toBeVisible()
  await guide.getByTestId('onboarding-finish').click()
  await expect(guide).toBeHidden()

  // The choice became the default for new models.
  await expect(page.getByRole('combobox', { name: /simulation/i }).first()).toHaveValue('holding_force')

  // Seen once: a reload does not open it again, but the sidebar does.
  await page.reload()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.getByTestId('nav-guide').click()
  await expect(page.getByRole('dialog', { name: 'Welcome guide' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
})

test('the Getting started checklist follows the data and can be hidden', async ({ page }) => {
  await page.addInitScript(() => window.localStorage.setItem('abaqus-qol.onboarding', 'v1'))
  await page.goto('/#dashboard')
  const checklist = page.getByTestId('getting-started')
  await expect(checklist).toBeVisible()
  await expect(checklist.locator('[data-task="solver"]')).toHaveClass(/done/)
  await checklist.getByRole('button', { name: 'Hide Getting started' }).click()
  await expect(checklist).toBeHidden()
  await page.reload()
  await expect(page.getByTestId('getting-started')).toHaveCount(0)
})

test('Settings saves solver and new-model defaults that new models use', async ({ page, request }) => {
  await page.addInitScript(() => window.localStorage.setItem('abaqus-qol.onboarding', 'v1'))
  await page.goto('/#settings')
  const settings = page.getByTestId('settings-page')
  await expect(settings.getByRole('heading', { name: 'Settings', exact: true })).toBeVisible()
  await expect(settings.getByTestId('solver-status')).toContainText('Abaqus is ready')

  const cpus = settings.getByLabel('Default CPU count')
  await cpus.fill('64')
  await expect(settings.getByText('Enter a whole number from 1 to 32.')).toBeVisible()
  await expect(page.getByTestId('settings-save')).toBeDisabled()
  await cpus.fill('4')
  await settings.getByLabel('2D mesh size').fill('0.4')
  await settings.getByRole('radio', { name: /3D Welt/ }).check()
  // The drawing join limit is checked before it is saved.
  const join = settings.getByLabel('Join curve ends closer than')
  await expect(join).toHaveValue('0.02')
  await join.fill('0.5')
  await expect(settings.getByText('Enter a number from 0.000001 to 0.1 mm.')).toBeVisible()
  await expect(page.getByTestId('settings-save')).toBeDisabled()
  await join.fill('0.005')
  await page.getByTestId('settings-save').click()
  await expect(page.getByRole('alert').filter({ hasText: 'Settings saved.' })).toBeVisible()

  const saved = await (await request.get('/api/settings')).json()
  expect(saved.settings.solver.cpus).toBe(4)
  expect(saved.settings.defaults.mesh_size_2d).toBe(0.4)
  expect(saved.settings.defaults.simulation).toBe('welt_followability')
  expect(saved.settings.imports.join_tolerance).toBe(0.005)

  const model = await (await request.post('/api/projects', { data: { name: 'Defaults check' } })).json()
  expect(model.setup.mesh.size).toBe(0.4)

  // A launcher that does not exist is reported without being saved.
  await settings.getByLabel('Launcher path').fill('C:\\missing\\abq2024.bat')
  await settings.getByRole('button', { name: 'Check' }).click()
  await expect(settings.getByTestId('launcher-check')).toContainText('existing absolute file path')
})
