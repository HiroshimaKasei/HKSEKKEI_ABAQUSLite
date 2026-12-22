/**
 * Insertion force only: the setup without a withdrawal, and its result page.
 * The result is a manufactured fixture with its index changed in the browser
 * route; it is display evidence, not an Abaqus result.
 */
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import type { APIRequestContext, Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { pinTestFoam, registerTestMaterials } from './libraryFixture'
import { meshAndDeck } from './pipeline'
import { currentSetupId, saveRevision } from './save'
import type { Job, Revision } from '../src/api'

const root = resolve('../..')

test('set up the insertion alone, then switch the withdrawal on and off', async ({ page, request }) => {
  await registerTestMaterials(request)
  await page.goto('/')
  const type = page.getByTestId('simulation-type')
  await page.waitForLoadState('networkidle')
  await expect(async () => {
    await type.selectOption('insertion_force')
    await page.waitForTimeout(300)
    await expect(type).toHaveValue('insertion_force')
  }).toPass()
  await page.getByTestId('file-new').click()
  const tag = page.locator('.workspace .simulation-tag')
  await expect(tag).toContainText('2D insertion force')
  await expect(tag).toContainText('Insertion only')
  await page.locator('input[type=file]').setInputFiles({
    name: 'clip-channel-insertion.dxf',
    mimeType: 'application/dxf',
    buffer: readFileSync(resolve(root, 'examples/practice/clip-channel-insertion.dxf')),
  })
  await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2', { timeout: 60000 })
  let rev: Revision = await (await request.get('/api/revisions/' + (await currentSetupId(page)))).json()
  expect(rev.setup.analysis.mode).toBe('insertion_force')
  const face = rev.setup.faces.find((item) => !item.cavity)!
  for (const part of rev.setup.components) part.role = part.id === face.component ? 'seal' : 'moving_panel'
  face.material = await pinTestFoam(request, rev.setup)
  const y = new Map(rev.setup.vertices.map((vertex) => [vertex.id, vertex.xyz[1]]))
  const base = rev.setup.edges.find((edge) => edge.component === face.component && y.get(edge.start) === 0 && y.get(edge.end) === 0)!
  rev.setup.selections.find((item) => item.id === rev.setup.mounting.selection)!.entities = [base.id]
  rev.setup.motion.angle = -90
  rev.setup.mesh.size = 0.8
  const saved = await request.put('/api/projects/' + rev.project, { data: { base: rev.id, setup: rev.setup } })
  expect(saved.ok(), await saved.text()).toBeTruthy()
  rev = await saved.json()
  await page.goto('/#workspace/' + rev.id)

  // Walls are optional, so they stay folded; the held nodes are for the whole run.
  const workflow = page.getByRole('navigation', { name: 'Workflow' })
  await workflow.getByRole('button', { name: /^Components/ }).click()
  await expect(page.getByText('Fixed walls (optional): 0')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Draw two walls', exact: true })).toBeHidden()
  await workflow.getByRole('button', { name: /^Mounting/ }).click()
  await expect(page.getByRole('heading', { name: 'Seal nodes held during insertion' })).toBeVisible()

  await workflow.getByRole('button', { name: /^Motion/ }).click()
  const choice = page.getByTestId('insertion-steps')
  await expect(choice.locator('[data-withdrawal="false"]')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByLabel('Withdrawal stroke', { exact: false })).toHaveCount(0)
  const stroke = page.getByLabel('Insertion stroke', { exact: false })
  await stroke.fill('6')
  await stroke.press('Tab')
  await saveRevision(page)

  const built = await meshAndDeck(
    request,
    await (await request.get('/api/revisions/' + (await currentSetupId(page)))).json(),
  )
  const deck = await (await request.get('/api/jobs/' + built.deck.id + '/artifacts/analysis.inp')).text()
  expect(deck.match(/\*Step, name=\w+/g)).toEqual(['*Step, name=Insertion'])
  await page.reload()

  // The same model measures the holding force as well; its mesh stays valid.
  await workflow.getByRole('button', { name: /^Motion/ }).click()
  await choice.locator('[data-withdrawal="true"]').click()
  await expect(page.getByLabel('Withdrawal stroke', { exact: false })).toBeVisible()
  await expect(tag).toContainText('2D holding force')
  await saveRevision(page)
  await expect(page.locator('[data-stage="components"]')).not.toHaveAttribute('data-state', 'complete')
  await choice.locator('[data-withdrawal="false"]').click()
  await expect(tag).toContainText('2D insertion force')
  await saveRevision(page)
  const back: Revision = await (await request.get('/api/revisions/' + (await currentSetupId(page)))).json()
  expect(back.setup.analysis.mode).toBe('insertion_force')
  await expect(page.locator('[data-stage="components"]')).toHaveAttribute('data-state', 'complete')
  await expect(page.locator('[data-stage="mounting"]')).toHaveAttribute('data-state', 'complete')

  await page.locator('.lang-button').click()
  await expect(tag).toContainText('2D 挿入力')
  await expect(choice).toContainText('挿入 → 引抜き')
})

/** A manufactured result opened in the browser with its force samples replaced. */
async function openInsertion(page: Page, request: APIRequestContext, samples: number[][]) {
  const folder = mkdtempSync(join(tmpdir(), 'aqol-insertion-'))
  execFileSync(process.env.SEAL_TEST_PYTHON || join(root, '.venv', 'Scripts', 'python.exe'), [
    join(root, 'scripts', 'manufactured_result_fixtures.py'), '--folder', folder,
  ])
  const opened = await request.post('/api/files/result/open', { data: { path: join(folder, 'arrows.aqresult') } })
  expect(opened.ok(), await opened.text()).toBeTruthy()
  const job = (await opened.json()) as Job
  await page.route('**/results.json', async (route) => {
    const index = await (await route.fetch()).json()
    index.analysis_mode = 'insertion_force'
    index.steps = [{ ...index.steps?.[0], name: 'Insertion', id: 'insertion', role: 'door' }]
    const sample = index.history[index.history.length - 1]
    const end = index.frames[index.frames.length - 1].time
    index.history = samples.map(([displacement, force, sideways = 0]) => ({
      ...sample, step: 'Insertion', step_id: 'insertion', time: (end * displacement) / 6, displacement, force,
      u1: sideways, u2: -displacement,
    }))
    for (const frame of index.frames) Object.assign(frame, { step: 'Insertion', step_id: 'insertion' })
    await route.fulfill({ json: index })
  })
  await page.route('**/api/jobs/' + job.id, async (route) => {
    const run = await (await route.fetch()).json()
    await route.fulfill({ json: { ...run, simulation: 'insertion_force' } })
  })
  await page.goto('/#results/' + job.id)
}

test('an insertion result shows its peak, its type and the manual', async ({ page, request }) => {
  await openInsertion(page, request, [[0, 0], [2, 3.5], [4, 8.25], [6, 5]])
  await expect(page.getByTestId('insertion-peak')).toContainText('Peak insertion force: 8.25')
  await expect(page.getByTestId('insertion-peak')).toContainText('at 4 mm insertion')
  await expect(page.getByTestId('holding-peak')).toHaveCount(0)
  await expect(page.locator('.run-kind .simulation-tag')).toContainText('2D insertion force')
  await expect(page.locator('.plot .scatterlayer .trace').first().locator('.points path')).toHaveCount(4)
  await page.getByTestId('result-manual').click()
  await expect(page.getByTestId('manual-body')).toHaveAttribute('data-chapter', '14-insertion-force')
  await expect(page.getByTestId('manual').getByRole('heading', { name: '14.4 Read the results' })).toBeInViewport()
})

test('a sudden release keeps its peak in the text, the curve and the CSV', async ({ page, request }) => {
  // One sample per solver increment: 1001 points, the force lost after 2.136 mm.
  // The free panel then swings sideways, as in the licensed run; that is not stroke.
  const samples = Array.from({ length: 1001 }, (_, i) => [
    i * 0.006, i <= 250 ? 0 : i <= 356 ? (i - 250) * 0.5 + 0.00012 : 2.5, i === 357 ? 0.24267 : i === 359 ? -0.10497 : 0,
  ])
  await openInsertion(page, request, samples)
  await expect(page.getByTestId('insertion-peak')).toContainText('Peak insertion force: 53 N')
  await expect(page.getByTestId('insertion-peak')).toContainText('at 2.136 mm insertion')
  // A dense curve is a line without markers, and the frame cursor stays on it.
  const plot = page.locator('.plot').first()
  await expect(plot.locator('.scatterlayer .trace').first().locator('.js-line')).toHaveCount(1)
  await expect(plot.locator('.scatterlayer .trace').first().locator('.points path')).toHaveCount(0)
  for (const [mode, count] of [['uniform', 7], ['original', 1001]] as const) {
    await page.getByTestId('load-sampling').selectOption(mode)
    await page.getByTestId('stroke-interval').fill('1')
    const [file] = await Promise.all([page.waitForEvent('download'), page.getByTestId('export-curve').click()])
    const [stroke, force] = readFileSync((await file.path())!, 'utf8').trim().split('\r\n').map((row) => row.split(',').slice(1).map(Number))
    expect(stroke).toHaveLength(count)
    if (mode === 'uniform') expect(stroke).toEqual([0, 1, 2, 3, 4, 5, 6])
    else expect(Math.max(...force)).toBeCloseTo(53, 3)
  }
})
