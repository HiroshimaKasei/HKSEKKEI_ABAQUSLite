import { expect, test } from './fixtures'
import { openSetupTab } from './setup-panel'
import type { Revision } from '../src/api'

test('the manual opens beside the setup, at the step being worked on', async ({ page, request }) => {
  const revision: Revision = await (
    await request.post('/api/projects', { data: { name: 'Manual', example: true } })
  ).json()
  await page.setViewportSize({ width: 1424, height: 860 })
  await page.goto('/#workspace/' + revision.id)
  await page.locator('[data-stage="mesh"]').click()
  await page.getByTestId('step-manual').click()
  const manual = page.getByTestId('manual')
  const body = page.getByTestId('manual-body')
  await expect(body).toHaveAttribute('data-chapter', '03-compression')
  await expect(manual.getByRole('heading', { name: 'Step 4: Generate the mesh (Mesh)' })).toBeInViewport()

  // The setup panel stays free, so the reader can follow the steps.
  const panel = (await page.locator('.workgrid > .right').boundingBox())!
  const drawer = (await manual.boundingBox())!
  expect(drawer.x).toBeGreaterThanOrEqual(panel.x + panel.width - 1)
  await page.locator('[data-stage="contact"]').click()
  await page.getByTestId('step-manual').click()
  await expect(manual.getByRole('heading', { name: 'Step 6: Set friction (Contact)' })).toBeInViewport()
  const friction = page.getByLabel('Door panel ↔ seal coefficient')
  await friction.fill('0.4')
  await friction.press('Tab')
  await expect(friction).toHaveValue('0.4')

  // Pictures load and enlarge; a language change keeps the chapter.
  const picture = body.locator('.manual-image').first()
  await picture.scrollIntoViewIfNeeded()
  await expect.poll(() => picture.locator('img').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(600)
  await picture.click()
  await expect(page.locator('.manual-large img')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.locator('.manual-large')).toHaveCount(0)
  await expect(manual).toBeVisible()
  await page.locator('.lang-button').click()
  await expect(body).toContainText('ドア閉じ荷重')
  await expect(body).toHaveAttribute('data-chapter', '03-compression')
  await page.getByTestId('manual-chapter').selectOption('14-insertion-force')
  await expect(body.getByRole('heading', { level: 1 })).toContainText('2D 挿入力')
  await page.getByTestId('manual-close').click()
  await expect(manual).toHaveCount(0)
})

test('each simulation opens its own chapter and tab', async ({ page, request }) => {
  const made: Revision = await (
    await request.post('/api/projects', { data: { name: 'Manual clip', simulation: 'clip_followability' } })
  ).json()
  await page.goto('/#workspace/' + made.id)
  await page.locator('[data-stage="mesh"]').click()
  await openSetupTab(page, 'step')
  await page.getByTestId('step-manual').click()
  await expect(page.getByTestId('manual-body')).toHaveAttribute('data-chapter', '11-clip-followability')
  await expect(page.getByTestId('manual').getByRole('heading', { name: /^Step 4d/ })).toBeInViewport()
  // The full page shows the same text, so the panel gives way to it.
  await page.getByTestId('nav-manual').click()
  await expect(page.getByTestId('manual-page')).toBeVisible()
  await expect(page.getByTestId('manual')).toHaveCount(0)
})

test('the whole manual is a page of its own', async ({ page, request }) => {
  await page.goto('/')
  await page.getByTestId('nav-manual').click()
  const body = page.getByTestId('manual-body')
  await expect(page.getByTestId('manual-page')).toBeVisible()
  await expect(body.getByRole('heading', { level: 1 })).toContainText('2D compression')
  for (const [name, chapter] of [
    ['2D insertion force', '14-insertion-force'], ['2D holding force', '04-holding-force'],
    ['3D Welt', '05-welt-followability'], ['3D OTR', '06-otr-followability'], ['3D clip', '11-clip-followability'],
  ]) {
    await page.locator('.manual-chapters').getByRole('link', { name }).click()
    await expect(body).toHaveAttribute('data-chapter', chapter)
    await expect(body.locator('table').first()).toBeVisible()
    // Every mark of the source is rendered, never shown as text.
    expect(await body.innerText()).not.toMatch(/\*\*|\]\(|<a id|^#+ /m)
  }
  await page.goto('/#manual/04-holding-force/read')
  await expect(body.getByRole('heading', { name: '4.4 Read the results' })).toBeInViewport()
  await expect(body.locator('input[type=checkbox]').first()).toBeAttached()
  await body.getByRole('button', { name: '14. 2D insertion force' }).first().click()
  await expect(body).toHaveAttribute('data-chapter', '14-insertion-force')
  await expect(page).toHaveURL(/#manual\/14-insertion-force$/)

  const link = body.getByRole('link', { name: 'clip-channel-insertion.dxf' }).first()
  const file = await request.get((await link.getAttribute('href'))!)
  expect(file.ok()).toBeTruthy()
  expect(await file.text()).toContain('LWPOLYLINE')
})
