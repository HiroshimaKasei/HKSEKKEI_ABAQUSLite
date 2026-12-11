import { expect, test } from './fixtures'

/**
 * The Workspace quick-action bar (Generate mesh → Prepare deck → Run Abaqus)
 * and the light/dark colour modes.
 */
async function example(request: import('@playwright/test').APIRequestContext, name: string) {
  const response = await request.post('/api/projects', { data: { name, example: true } })
  expect(response.ok()).toBeTruthy()
  return (await response.json()) as { id: string }
}

test('the quick-action bar generates the mesh from any stage and names the next step', async ({
  page,
  request,
}) => {
  const revision = await example(request, 'Quick mesh')
  await page.goto('/#workspace/' + revision.id)
  const bar = page.getByTestId('quick-actions')
  await expect(bar).toBeVisible()
  const mesh = bar.getByTestId('quick-mesh')
  const deck = bar.getByTestId('quick-deck')
  const run = bar.getByTestId('quick-run')
  await expect(mesh).toHaveAccessibleName('Quick action: Generate mesh')
  await expect(mesh).toHaveClass(/primary/)
  await expect(mesh).toHaveAttribute('aria-keyshortcuts', 'Alt+Shift+M')
  // Deck and run wait for the mesh and fixture: disabled, with the reason as tooltip.
  await expect(deck).toBeDisabled()
  await expect(deck).toHaveAttribute('title', /.+/)
  await expect(run).toBeDisabled()
  await expect(page.getByTestId('next-action')).toContainText('Generate a mesh')

  // The keyboard shortcut runs the same action without leaving Components.
  const stage = page.getByRole('navigation', { name: 'Workflow' }).getByRole('button', { name: 'Components' })
  await stage.click()
  await page.keyboard.press('Alt+Shift+M')
  await expect(bar.locator('li').first()).toHaveAttribute('data-state', 'done', { timeout: 60_000 })
  await expect(mesh).toHaveAccessibleName('Quick action: Mesh ready')
  await expect(stage).toHaveAttribute('aria-current', /.+/)
  await expect(page.getByTestId('next-action')).not.toContainText('Generate a mesh')
  // The Mesh pane shows the same, single generated mesh.
  await page.getByRole('navigation', { name: 'Workflow' }).getByRole('button', { name: 'Mesh' }).click()
  await expect(page.getByTestId('mesh-status')).toContainText('Mesh ready')
})

test('dark mode follows the sidebar toggle and Settings, and persists', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto('/#dashboard')
  const html = page.locator('html')
  await expect(html).toHaveAttribute('data-theme', 'light')
  const background = () => page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor)
  expect(await background()).toBe('rgb(244, 246, 248)')

  await page.getByTestId('theme-toggle').click()
  await expect(html).toHaveAttribute('data-theme', 'dark')
  expect(await background()).toBe('rgb(18, 25, 31)')
  await page.reload()
  await expect(html).toHaveAttribute('data-theme', 'dark')

  await page.getByTestId('nav-settings').click()
  const choices = page.getByTestId('theme-choices')
  await expect(choices.getByRole('radio', { name: 'Dark' })).toBeChecked()
  await choices.getByRole('radio', { name: 'Light' }).check({ force: true })
  await expect(html).toHaveAttribute('data-theme', 'light')

  // Match system follows the operating system preference.
  await choices.getByRole('radio', { name: 'Match system' }).check({ force: true })
  await page.emulateMedia({ colorScheme: 'dark' })
  await expect(html).toHaveAttribute('data-theme', 'dark')
  await page.emulateMedia({ colorScheme: 'light' })
  await expect(html).toHaveAttribute('data-theme', 'light')
})

test('the drawing field stays white in dark mode', async ({ page, request }) => {
  const revision = await example(request, 'Dark field')
  await page.addInitScript(() => window.localStorage.setItem('abaqus-qol.theme', 'dark'))
  await page.goto('/#workspace/' + revision.id)
  await expect(page.getByTestId('vtk-viewport')).toBeVisible()
  const colours = await page.evaluate(() => ({
    page: getComputedStyle(document.documentElement).backgroundColor,
    field: getComputedStyle(document.querySelector('.seal-vtk-host')!).backgroundColor,
  }))
  expect(colours.page).toBe('rgb(18, 25, 31)')
  expect(colours.field).toBe('rgb(255, 255, 255)')
})
