import type { APIRequestContext } from '@playwright/test'
import { expect, test, type Page } from './fixtures'
import { meshAndFixture } from './pipeline'
import { saveRevision } from './save'
import type { Revision } from '../src/api'

const current = async (request: APIRequestContext, project: string) =>
  (await (await request.get('/api/workspace/' + project)).json()) as Revision

/** Two closed sections and two open panel lines: four detected parts. */
async function importParts(page: Page, request: APIRequestContext, simulation: string, sectionOnly = false) {
  const model: Revision = await (await request.post('/api/projects', { data: { name: simulation, simulation } })).json()
  const out: (number | string)[] = [0, 'SECTION', 2, 'HEADER', 9, '$INSUNITS', 70, 4, 0, 'ENDSEC', 0, 'SECTION', 2, 'ENTITIES']
  const line = (layer: string, a: number[], b: number[]) =>
    out.push(0, 'LINE', 8, layer, 10, a[0], 20, a[1], 11, b[0], 21, b[1])
  for (const x of sectionOnly ? [0] : [0, 10]) {
    const ring = [[x, 0], [x + 4, 0], [x + 4, 3], [x, 3]]
    ring.forEach((point, i) => line('SEAL', point, ring[(i + 1) % ring.length]))
  }
  if (!sectionOnly) for (const y of [5, -2]) line('PANEL', [-1, y], [15, y])
  out.push(0, 'ENDSEC', 0, 'EOF')
  await page.goto('/#workspace/' + model.project)
  await page.locator('input[type=file][accept=".dxf,.dwg"]').setInputFiles({
    name: 'parts.dxf', mimeType: 'application/dxf', buffer: Buffer.from(out.join('\n') + '\n'),
  })
  await expect(page.locator('.tree-row')).toHaveCount(sectionOnly ? 1 : 4, { timeout: 60000 })
  return model
}

test('the red button deletes a part at once, without a dialog, and the last part stays', async ({ page, request }) => {
  const model: Revision = await (await request.post('/api/projects', { data: { name: 'Delete part', example: true } })).json()
  // An existing mesh must become out of date, not break the page.
  await meshAndFixture(request, model)
  let dialogs = 0
  page.on('dialog', (dialog) => { dialogs += 1; void dialog.accept() })
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto('/#workspace/' + model.project)
  const rows = page.locator('.tree-row')
  const count = model.setup.components.length
  await expect(rows).toHaveCount(count)

  // It sits directly after the hide button and has its own colour.
  const hideButton = page.getByRole('button', { name: 'Toggle visibility Closing panel' })
  const remove = page.getByRole('button', { name: 'Delete Closing panel from the model' })
  expect(await hideButton.evaluate((node) => node.nextElementSibling?.className)).toBe('tree-delete')
  const colour = (node: Element) => getComputedStyle(node.querySelector('svg')!).color
  expect(await remove.evaluate(colour)).not.toBe(await hideButton.evaluate(colour))

  await remove.click()
  await expect(rows).toHaveCount(count - 1)
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(dialogs).toBe(0)
  const { setup } = await current(request, model.project)
  expect(setup.components.map((c) => c.id)).not.toContain('panel')
  expect(setup.edges.some((e) => e.component === 'panel')).toBe(false)
  await page.getByRole('navigation', { name: 'Workflow' }).getByRole('button', { name: 'Mesh' }).click()
  await expect(page.locator('.seal-vtk-host')).toBeVisible()
  expect(errors).toEqual([])

  await page.reload()
  await expect(rows).toHaveCount(count - 1)
  await expect(page.getByRole('button', { name: /^Delete .* from the model$/ })).toBeDisabled()
})

for (const simulation of ['compression', 'holding_force']) {
  test(`${simulation}: deleting parts in a row keeps names, hidden parts and later edits`, async ({ page, request }) => {
    const model = await importParts(page, request, simulation)
    const rows = page.locator('.tree-row')
    const rename = async (from: string, to: string) => {
      await page.getByRole('button', { name: 'Rename ' + from, exact: true }).click()
      await page.getByLabel('New display name for ' + from).fill(to)
      await page.keyboard.press('Enter')
    }
    await rename('Imported section', 'Kept seal')
    await saveRevision(page)
    await page.getByRole('button', { name: 'Toggle visibility Panel profile', exact: true }).click()
    await page.getByRole('button', { name: 'Delete Section 2 from the model' }).click()
    await expect(rows).toHaveCount(3)
    // Other hidden parts stay hidden, and a second delete starts from the new head.
    await expect(page.getByRole('button', { name: 'Toggle visibility Panel profile', exact: true })).toHaveAttribute('aria-pressed', 'true')
    await page.getByRole('button', { name: 'Delete Panel profile 2 from the model' }).click()
    await expect(rows).toHaveCount(2)
    await rename('Kept seal', 'Final seal')
    await saveRevision(page)
    const { setup } = await current(request, model.project)
    expect(setup.components.map((c) => [c.id, c.alias || c.name])).toEqual([['section', 'Final seal'], ['panel', 'Panel profile']])
  })
}

test('3D followability has no delete or disable button', async ({ page, request }) => {
  await importParts(page, request, 'welt_followability', true)
  await expect(page.getByRole('button', { name: /^Toggle visibility/ })).toHaveCount(1)
  await expect(page.locator('.tree-delete')).toHaveCount(0)
  await expect(page.locator('.tree-disable')).toHaveCount(0)
})
