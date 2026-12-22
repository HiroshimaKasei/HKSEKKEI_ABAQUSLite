import type { Page } from '@playwright/test'
import type { Revision } from '../src/api'
import { openBentResult } from './bent-result'
import { expect, test } from './fixtures'
import { registerTestMaterials } from './libraryFixture'
import { meshAndDeck } from './pipeline'
import { settleViewport } from './viewport-ready'

/** Drawn pixels of the layer over the parts. */
const drawn = (page: Page) =>
  page.locator('.seal-vtk-overlay').evaluate((element) => {
    const canvas = element as HTMLCanvasElement
    const data = canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height).data
    let count = 0
    for (let i = 3; i < data.length; i += 4) if (data[i]) count++
    return count
  })

const host = (page: Page) => page.locator('.seal-vtk-host')
const toggle = (page: Page) => page.getByTestId('annotations-toggle')

async function sectionFile(page: Page) {
  const pairs: (string | number)[] = [0, 'SECTION', 2, 'HEADER', 9, '$INSUNITS', 70, 4, 0, 'ENDSEC', 0, 'SECTION', 2, 'ENTITIES']
  const ring = [[-3, 0], [3, 0], [3, 2], [-3, 2]]
  for (const [index, [x, y]] of ring.entries()) {
    const [ex, ey] = ring[(index + 1) % ring.length]
    pairs.push(0, 'LINE', 8, 'SEAL', 10, x, 20, y, 11, ex, 21, ey)
  }
  pairs.push(0, 'ENDSEC', 0, 'EOF')
  await page.locator('input[type=file][accept=".dxf,.dwg"]').setInputFiles({
    name: 'section.dxf', mimeType: 'application/dxf', buffer: Buffer.from(pairs.join('\n') + '\n'),
  })
  await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2', { timeout: 60000 })
}

for (const simulation of ['welt_followability', 'otr_followability']) {
  test('the setup of ' + simulation + ' shows its lines, angle and labels until they are hidden', async ({ page, request }) => {
    const model: Revision = await (
      await request.post('/api/projects', { data: { name: 'Clean picture', simulation } })
    ).json()
    await page.goto('/#workspace/' + model.id)
    await sectionFile(page)
    await page.locator('[data-stage="mesh"]').click()
    const view = page.getByTestId('vtk-viewport')
    await expect(view).toHaveAttribute('data-dimension', '3D')
    await settleViewport(page)
    // Shown until someone hides them.
    await expect(toggle(page)).toHaveAttribute('aria-pressed', 'true')
    await expect(host(page)).toHaveAttribute('data-guides', '1')
    if (simulation === 'welt_followability') await expect(host(page)).toHaveAttribute('data-angle-mark', 'θ 50°')
    await expect(page.locator('.seal-vtk-orientation')).toBeVisible()
    expect(await drawn(page)).toBeGreaterThan(0)
    const camera = await host(page).getAttribute('data-camera')
    const actors = await host(page).getAttribute('data-actors')

    await toggle(page).click()
    await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false')
    await expect(host(page)).toHaveAttribute('data-guides', '0')
    await expect(host(page)).toHaveAttribute('data-angle-mark', '')
    await expect(page.locator('.seal-vtk-orientation')).toHaveCount(0)
    // The mesh step has selected an edge. Its outline stays until Escape, right after the click too.
    await page.mouse.move(2, 2)
    expect(await drawn(page)).toBeGreaterThan(0)
    await page.keyboard.press('Escape')
    await expect.poll(() => drawn(page)).toBe(0)
    // The caption of the hidden line is gone and the picture kept its size.
    await expect(page.locator('.legend').getByText('Target base path')).toBeHidden()
    await expect(page.locator('.canvas-hint')).not.toHaveText('Target base path')
    // Neither the parts nor the view changed, and nothing was saved.
    expect(await host(page).getAttribute('data-camera')).toBe(camera)
    expect(await host(page).getAttribute('data-actors')).toBe(actors)
    await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2')

    // The choice is remembered on this PC, for every picture.
    await page.reload()
    await page.locator('[data-stage="mesh"]').click()
    await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false')
    await expect(host(page)).toHaveAttribute('data-guides', '0')
    await toggle(page).click()
    await expect(host(page)).toHaveAttribute('data-guides', '1')
    await expect(page.locator('.seal-vtk-orientation')).toBeVisible()
    await expect.poll(() => drawn(page)).toBeGreaterThan(0)
  })
}

test('a finished bend can be shown without its lines, angle and labels and can still be probed', async ({ page, request }) => {
  await openBentResult(page, request, 'up')
  await expect(host(page)).toHaveAttribute('data-viewport-ready', 'true')
  const view = page.getByTestId('vtk-viewport')
  await expect(host(page)).toHaveAttribute('data-angle-mark', 'θ 60°')
  await expect(host(page)).toHaveAttribute('data-guides', '1')
  // The colours are final once the frame and the range of the whole run have arrived.
  await expect(host(page)).toHaveAttribute('data-field-sample', /value/)
  await page.waitForLoadState('networkidle')
  const colours = await host(page).getAttribute('data-field-sample')
  await toggle(page).click()
  await expect(host(page)).toHaveAttribute('data-angle-mark', '')
  await expect(host(page)).toHaveAttribute('data-guides', '0')
  await expect(page.locator('.seal-vtk-orientation')).toHaveCount(0)
  await page.mouse.move(2, 2)
  await expect.poll(() => drawn(page)).toBe(0)
  // The whole unit, its colours and the legend stay.
  await expect(view).toHaveAttribute('data-mirrored', 'on')
  await expect(page.getByTestId('legend-limits')).toBeVisible()
  expect(await host(page).getAttribute('data-field-sample')).toBe(colours)

  // A probe keeps its outline and its value; only the text at the pointer is gone.
  const position = await host(page).evaluate((element) => {
    const { origin, az } = JSON.parse(element.dataset.projection!)
    return { x: origin[0] - 60 * az[0], y: origin[1] - 60 * az[1] }
  })
  await host(page).hover({ position })
  await expect.poll(() => drawn(page)).toBeGreaterThan(0)
  await expect(page.locator('.seal-vtk-tip')).toHaveCount(0)
  await host(page).click({ position })
  await expect(page.getByText(/WS-1 · node \d+ · \|U\|/)).toBeVisible()
  await page.mouse.move(2, 2)
  await expect.poll(() => drawn(page)).toBeGreaterThan(0)
  await toggle(page).click()
  await host(page).hover({ position })
  await expect(page.locator('.seal-vtk-tip')).toContainText('WS-1 · node')
})

test('the choice made in another window counts, and a PC without 3D graphics keeps its message', async ({ page, request, context }) => {
  await openBentResult(page, request, 'right')
  const result = new URL(page.url()).hash
  await page.goto('/#dashboard')
  await expect(host(page)).toHaveCount(0)
  // The first window shows no picture while the second one hides the labels.
  const other = await context.newPage()
  await other.goto('/' + result)
  await toggle(other).click()
  await expect(host(other)).toHaveAttribute('data-guides', '0')
  await page.evaluate((hash) => { location.hash = hash }, result)
  await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false')
  await expect(host(page)).toHaveAttribute('data-guides', '0')

  await other.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      return kind.startsWith('webgl') ? null : (original as (...args: unknown[]) => unknown).call(this, kind, ...rest)
    } as typeof original
  })
  await other.reload()
  await expect(other.getByTestId('welt-bend')).toBeVisible()
  await toggle(other).click()
  await expect(toggle(other)).toHaveAttribute('aria-pressed', 'true')
  await expect(other.getByText('Unable to', { exact: false }).first()).toBeVisible()
  await expect(other.getByTestId('welt-bend')).toBeVisible()
})

test('the switch has a Japanese name', async ({ page, request }) => {
  await page.addInitScript(() => localStorage.setItem('abaqus-qol.language', 'ja'))
  await openBentResult(page, request, 'right')
  await expect(toggle(page)).toHaveText('注記')
  await expect(toggle(page)).toHaveAttribute('title', '線・角度・注記を隠す')
  await toggle(page).click()
  await expect(toggle(page)).toHaveAttribute('title', '線・角度・注記を表示')
})

test('motion arrows are hidden, while a cut and the fixed nodes stay visible for their tool', async ({ page, request }) => {
  await registerTestMaterials(request)
  const revision: Revision = await (
    await request.post('/api/projects', { data: { name: 'Clean section', example: true, template: 'two-panel' } })
  ).json()
  await meshAndDeck(request, revision)
  await page.goto('/#workspace/' + revision.id)
  await page.locator('[data-stage="motion"]').click()
  await expect(host(page)).toHaveAttribute('data-diagnostic-vectors', /from/)
  await toggle(page).click()
  await expect(host(page)).toHaveAttribute('data-diagnostic-vectors', '')
  // The outline of the selected part stays until it is deselected.
  await page.mouse.move(2, 2)
  expect(await drawn(page)).toBeGreaterThan(0)
  await host(page).press('Escape')
  await expect.poll(() => drawn(page)).toBe(0)

  // Fixed nodes return while they are selected.
  await page.locator('[data-stage="mounting"]').click()
  const boxes = page.getByLabel('Fixed-node box mode')
  await expect(boxes).toBeChecked()
  await expect(page.getByTestId('fixture-count')).not.toHaveText('0')
  await host(page).press('Escape')
  await page.mouse.move(2, 2)
  await expect.poll(() => drawn(page)).toBeGreaterThan(0)
  await boxes.uncheck()
  await page.mouse.move(2, 2)
  await expect.poll(() => drawn(page)).toBe(0)

  // A cut line is drawn as before.
  await page.locator('[data-stage="components"]').click()
  await page.locator('.region-list button').first().click()
  await page.getByRole('button', { name: 'Partition region' }).click()
  await expect(page.getByTestId('cut-status')).toHaveAttribute('data-phase', 'start')
  const box = (await host(page).boundingBox())!
  await page.mouse.move(2, 2)
  const region = await drawn(page)
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
  await expect(page.getByTestId('cut-status')).toHaveAttribute('data-phase', 'end')
  await page.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 2 + 30, { steps: 3 })
  await expect.poll(() => drawn(page)).toBeGreaterThan(region + 200)
  await expect(toggle(page)).toHaveAttribute('aria-pressed', 'false')
})
