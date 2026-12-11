/**
 * Stress–strain comparison of library materials, the multi-W/S panel curve
 * without a summed option, and the on-graph readout of the current result
 * point. The panel case clones a manufactured index in the browser route: this
 * is frontend evidence, not solver evidence.
 */
import { execFileSync } from 'node:child_process'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from './fixtures'
import type { Job } from '../src/api'

const here = fileURLToPath(new URL('.', import.meta.url))
const root = resolve(here, '..', '..', '..')
const python = process.env.SEAL_TEST_PYTHON || join(root, '.venv', 'Scripts', 'python.exe')
let folder = ''

test.beforeAll(() => {
  folder = mkdtempSync(join(tmpdir(), 'aqol-readout-'))
  execFileSync(python, [join(root, 'scripts', 'manufactured_result_fixtures.py'), '--folder', folder])
})

async function openArrows(request: import('@playwright/test').APIRequestContext) {
  const response = await request.post('/api/files/result/open', {
    data: { path: join(folder, 'arrows.aqresult') },
  })
  expect(response.ok()).toBeTruthy()
  return (await response.json()) as Job
}

test('every material can be compared on one stress–strain chart with units', async ({ page, request }) => {
  const revision = await (
    await request.post('/api/projects', { data: { name: 'Compare seed', example: true } })
  ).json()
  await request.post('/api/materials/import', { data: { revision: revision.id } })
  await page.goto('/#materials')
  await page.getByRole('button', { name: 'New material' }).click()
  // A new card is the simple linear-elastic model, explained next to the picker.
  await expect(page.getByLabel('Material model')).toHaveValue('linear_elastic')
  await expect(page.getByTestId('model-hint')).toContainText("Young's modulus E (MPa)")
  await expect(page.getByLabel("Poisson's ratio ν (–)")).toBeVisible()

  const comparison = page.getByTestId('material-comparison')
  await comparison.getByTestId('compare-all').click()
  const chart = comparison.getByTestId('compare-stress')
  await expect(chart).toContainText('Cellular EPDM v1')
  await expect(chart).toContainText('New material v1 · computed')
  await expect(chart).toContainText('Nominal stress σ (MPa = N/mm²)')
  await expect(chart).toContainText('Nominal strain ε (–)')
  const table = comparison.getByTestId('compare-table')
  await expect(table.locator('thead')).toContainText('t/mm³')
  await expect(table.locator('thead')).toContainText('MPa⁻¹')
  // Other specs share the library, so match whole row names and take the first default card.
  const linear = table.getByRole('row', { name: /^New material v1 / }).first()
  await expect(linear).toContainText('Computed: σ = E·ε')
  await expect(linear).toContainText('0.49')
  await expect(table.getByRole('row', { name: /^Cellular EPDM v1 / }).first()).toContainText('Measured points')

  // Tension only: the computed line starts at zero strain.
  await comparison.getByText('Tension', { exact: true }).click()
  await expect(chart).toBeVisible()
  await comparison.getByRole('button', { name: 'Clear' }).click()
  await expect(comparison.getByTestId('compare-stress')).toHaveCount(0)
})

test('the result graph writes the current x and y on the figure', async ({ page, request }) => {
  const job = await openArrows(request)
  await page.goto('/#results/' + job.id)
  const plot = page.locator('.plot').first()
  await expect(plot.locator('.annotation-text').first()).toBeVisible()
  await expect(plot).toContainText('Displacement (mm)')
  await expect(plot).toContainText('Force (N)')
  await expect(plot).toContainText('0, 8')
})

test('multiple W/S results show one panel at a time and no summed curve', async ({ page, request }) => {
  const job = await openArrows(request)
  await page.route('**/results.json', async (route) => {
    const response = await route.fetch()
    const index = await response.json()
    index.steps[0].references = [
      { instance: 'PANEL-1', alias: 'W/S A', label: 999 },
      { instance: 'PANEL-2', alias: 'W/S B', label: 998 },
    ]
    const rows = (force: number) =>
      index.history.map((row: Record<string, unknown>, i: number) => ({ ...row, force: force + i }))
    index.panel_history = { 'PANEL-1': rows(3), 'PANEL-2': rows(5) }
    await route.fulfill({ response, json: index })
  })
  await page.goto('/#results/' + job.id)
  const select = page.getByTestId('panel-curve')
  await expect(select).toBeVisible()
  await expect(select.locator('option')).toHaveCount(2)
  await expect(select.locator('option', { hasText: 'Sum of participating panels' })).toHaveCount(0)
  await expect(page.getByTestId('selected-rp')).toContainText('PANEL-1')
  await expect(page.locator('.plot').first()).toContainText('0, 3')
  await select.selectOption('PANEL-2')
  await expect(page.getByTestId('selected-rp')).toContainText('PANEL-2')
  await expect(page.locator('.plot').first()).toContainText('0, 5')
})
