/**
 * Screens for the simulation manual (docs/manual). Opt-in only: set
 * SEAL_MANUAL=en or SEAL_MANUAL=ja and run this file alone. Every model uses
 * the fictional practice drawings in examples/practice and fictional sample
 * materials; results come from the isolated test launcher double, so result
 * screens show layout only, not engineering values.
 */
import { readFileSync, mkdirSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { resolve } from 'node:path'
import { test, expect } from './fixtures'
import type { APIRequestContext, Page } from '@playwright/test'
import { currentSetupId, saveRevision } from './save'
import { settleViewport } from './viewport-ready'
import { selectSavePath } from './submit'
import { openSetupTab } from './setup-panel'
import { openBentResult } from './bent-result'
import type { Job, LibrarySummary, Revision } from '../src/api'
import { en } from '../src/i18n/en'
import { ja, type TranslationKey } from '../src/i18n/ja'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'

const locale = process.env.SEAL_MANUAL as 'en' | 'ja' | undefined
const root = resolve('..', '..')
const out = resolve(root, 'docs', 'manual', 'images', locale || 'scratch')
const examples = resolve(root, 'examples', 'practice')
const T = (key: TranslationKey) => (locale === 'ja' ? ja : en)[key]

test.skip(!locale, 'set SEAL_MANUAL=en|ja to capture the manual screens')
test.describe.configure({ mode: 'serial' })
test.use({ viewport: { width: 1440, height: 900 } })
test.setTimeout(240000)

test.beforeEach(async ({ context }) => {
  await context.addInitScript((language) => {
    window.localStorage.setItem('abaqus-qol.language', language)
    window.localStorage.setItem('abaqus-qol.theme', 'light')
    window.localStorage.setItem('abaqus-qol.sidebar', 'expanded')
  }, locale || 'en')
})

async function shot(page: Page, name: string, clip?: { x: number; y: number; width: number; height: number }) {
  mkdirSync(out, { recursive: true })
  await page.waitForTimeout(500)
  await page.screenshot({ path: resolve(out, name + '.jpg'), type: 'jpeg', quality: 82, clip })
}

async function shotOf(page: Page, selector: string, name: string) {
  mkdirSync(out, { recursive: true })
  await page.waitForTimeout(400)
  await page.locator(selector).first().screenshot({ path: resolve(out, name + '.jpg'), type: 'jpeg', quality: 85 })
}

const SAMPLE = {
  'Sample dense EPDM': { model: 'linear_elastic', density: 1.15e-9, young: 6.2, poisson: 0.44, color: '#c64952' },
  'Sample sponge EPDM': {
    model: 'hyperfoam_test', density: 5.2e-10, color: '#567f96',
    test_data: [[0, 0, 0], [-0.04, -0.1, 0.01], [-0.09, -0.25, 0.02], [-0.2, -0.5, 0.03], [-0.55, -0.7, 0.035]],
  },
  'Sample solid rubber': { model: 'neo_hookean', density: 1.2e-9, c10: 0.6, d1: 0.05, color: '#6f9a5b' },
  'Sample steel insert': { model: 'linear_elastic', density: 7.85e-9, young: 206000, poisson: 0.3, color: '#8c96a0' },
}

async function sampleMaterials(request: APIRequestContext) {
  const library: LibrarySummary[] = await (await request.get('/api/materials')).json()
  for (const [name, card] of Object.entries(SAMPLE)) {
    if (library.some((entry) => entry.name === name && !entry.archived)) continue
    const response = await request.post('/api/materials', { data: { name, card } })
    if (!response.ok()) throw new Error(await response.text())
  }
}

async function newModel(page: Page, simulation: string) {
  await page.goto('/#dashboard')
  const select = page.getByTestId('simulation-type')
  // The Settings default can arrive after the first render; select once it has.
  await page.waitForLoadState('networkidle')
  await expect(async () => {
    await select.selectOption(simulation)
    await page.waitForTimeout(300)
    await expect(select).toHaveValue(simulation)
  }).toPass({ timeout: 15000 })
  await page.getByTestId('file-new').click()
  await expect(page.locator('.workspace')).toBeVisible()
}

async function importDrawing(page: Page, file: string) {
  await page.locator('input[type=file]').setInputFiles({
    name: file, mimeType: 'application/dxf', buffer: readFileSync(resolve(examples, file)),
  })
  await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2', { timeout: 60000 })
  await settleViewport(page)
}

async function revision(page: Page, request: APIRequestContext): Promise<Revision> {
  return (await request.get('/api/revisions/' + (await currentSetupId(page)))).json()
}

/** Apply a setup change through the API, then reopen the saved model. */
async function edit(page: Page, request: APIRequestContext, change: (rev: Revision) => void) {
  const rev = await revision(page, request)
  change(rev)
  const saved = await request.put('/api/projects/' + rev.project, { data: { base: rev.id, setup: rev.setup } })
  expect(saved.ok(), await saved.text()).toBeTruthy()
  const next: Revision = await saved.json()
  await page.goto('/#workspace/' + next.id)
  await expect(page.locator('.workspace')).toBeVisible()
  return next
}

async function stage(page: Page, id: string) {
  await page.locator(`[data-stage="${id}"]`).click()
  await settleViewport(page)
}

async function assign(page: Page, region: string, material: string) {
  await page.getByTestId('material-region-picker').selectOption(region)
  await page.getByTestId('material-library-picker').selectOption({ label: material })
  await saveRevision(page)
}

/** Sponge bulb on a dense base, for the practice drawings with the bulb section. */
async function sealMaterials(page: Page, request: APIRequestContext) {
  await stage(page, 'materials')
  const rev = await revision(page, request)
  const { ys } = geometry(rev.setup)
  const faces = rev.setup.faces.filter((face) => !face.cavity)
  const bulb = faces.reduce((a, b) => (Math.max(...ys(a)) > Math.max(...ys(b)) ? a : b))
  await assign(page, bulb.id, 'Sample sponge EPDM')
  await assign(page, faces.find((face) => face.id !== bulb.id)!.id, 'Sample dense EPDM')
}

async function waitJob(request: APIRequestContext, id: string) {
  await expect
    .poll(async () => ((await (await request.get('/api/jobs/' + id)).json()) as Job).status, { timeout: 120000 })
    .toBe('Completed')
}

test('getting started: welcome guide, dashboard, settings', async ({ page }) => {
  await page.addInitScript(() => window.localStorage.removeItem('abaqus-qol.onboarding'))
  await page.goto('/#dashboard')
  await expect(page.getByRole('dialog')).toBeVisible()
  await shot(page, 'g01-welcome-guide')
  await page.keyboard.press('Escape')
  await page.goto('/#dashboard')
  await shot(page, 'g02-dashboard')
  // The picture shows an ordinary installation, not the test launcher and folders of this PC.
  const launcher = 'C:\\SIMULIA\\Commands\\abq2026.bat'
  await page.route(/\/api\/(settings|capabilities)$/, async (route) => {
    const body = await (await route.fetch()).json()
    if ('abaqusPath' in body) Object.assign(body, { abaqusPath: launcher, abaqusSource: 'auto' })
    const text = JSON.stringify(body).replace(/"launcher_env(_value)?":"[^"]*"/g, '"launcher_env$1":""')
    await route.fulfill({ json: JSON.parse(text) })
  })
  await page.goto('/#settings')
  await page.reload()
  await expect(page.locator('.solver-status')).toContainText(launcher)
  await shot(page, 'g03-settings')
})

test('materials library and comparison', async ({ page, request }) => {
  await sampleMaterials(request)
  await page.goto('/#materials')
  await page.locator('.material-row', { hasText: 'Sample sponge EPDM' }).first().click()
  await shot(page, 'm01-material-library')
  await page.locator('.material-row', { hasText: 'Sample dense EPDM' }).first().click()
  await shotOf(page, '.library-editor', 'm02-linear-card')
  const comparison = page.getByTestId('material-comparison')
  await comparison.getByTestId('compare-all').click()
  await comparison.scrollIntoViewIfNeeded()
  await shotOf(page, '[data-testid="material-comparison"]', 'm03-comparison')
})


type Setup = Revision['setup']

function geometry(setup: Setup) {
  const vertices = new Map(setup.vertices.map((v) => [v.id, v.xyz]))
  const edges = new Map(setup.edges.map((e) => [e.id, e]))
  const ys = (face: Setup['faces'][number]) =>
    face.loops[0].map((id) => vertices.get(edges.get(id.replace(/^-/, ''))!.start)![1])
  return { vertices, edges, ys }
}

/** Seal role for components with filled regions, rigid role for open profiles. */
function roles(setup: Setup) {
  for (const component of setup.components) {
    const filled = setup.faces.some((face) => face.component === component.id)
    component.role = filled ? 'seal' : 'moving_panel'
  }
}

function project(page: Page) {
  return async (x: number, y: number) => {
    const host = page.locator('.seal-vtk-host')
    await expect(host).toHaveAttribute('data-projection', /origin/)
    return host.evaluate((element, xy) => {
      const rect = element.getBoundingClientRect()
      const { origin, ax, ay } = JSON.parse((element as HTMLElement).dataset.projection!)
      return { x: rect.left + origin[0] + ax[0] * xy[0] + ay[0] * xy[1], y: rect.top + origin[1] + ax[1] * xy[0] + ay[1] * xy[1] }
    }, [x, y])
  }
}

async function dragBox(page: Page, a: { x: number; y: number }, b: { x: number; y: number }) {
  await page.mouse.move(a.x, a.y)
  await page.mouse.down()
  await page.mouse.move(b.x, b.y, { steps: 8 })
  await page.mouse.up()
}

async function quickDone(page: Page, id: 'mesh' | 'deck') {
  await page.getByTestId('quick-' + id).click()
  await expect(page.locator(`[data-testid="quick-actions"] li:has([data-testid="quick-${id}"])`))
    .toHaveAttribute('data-state', 'done', { timeout: 150000 })
  await settleViewport(page)
}

async function fixNodes(page: Page, from: [number, number], to: [number, number]) {
  await stage(page, 'mounting')
  await page.getByLabel(T('mesh.fixedNodesCheck')).check()
  await page.locator('.seal-vtk-host').hover()
  await page.keyboard.press('f')
  await page.waitForTimeout(400)
  const at = project(page)
  await dragBox(page, await at(...from), await at(...to))
  await expect(page.getByTestId('fixture-status')).toHaveAttribute('data-saving', 'false', { timeout: 30000 })
  await saveRevision(page)
}

/** Prepare the deck, save the model to a scratch file and run the test launcher. */
async function run(page: Page, request: APIRequestContext, name: string, shots: Array<'prepare' | 'diagnostics'> = []) {
  await stage(page, 'results')
  await quickDone(page, 'deck')
  if (shots.includes('prepare')) await shot(page, name + '-prepare-and-run')
  const folder = mkdtempSync(resolve(tmpdir(), 'aqol-manual-'))
  await selectSavePath(page, resolve(folder, 'sample-' + name + '.aqmodel'))
  await page.getByTestId('quick-run').click()
  await expect(page).toHaveURL(/#diagnostics\//, { timeout: 60000 })
  const id = decodeURIComponent(page.url().split('#diagnostics/')[1])
  await expect
    .poll(async () => ((await (await request.get('/api/jobs/' + id)).json()) as Job).status, { timeout: 150000 })
    .toMatch(/Completed|Failed/)
  await page.reload()
  await page.waitForTimeout(1500)
  if (shots.includes('diagnostics')) await shot(page, name + '-diagnostics')
  return (await (await request.get('/api/jobs/' + id)).json()) as Job
}

async function openResult(page: Page, job: Job) {
  // The test launcher only manufactures compression results.
  if (job.status !== 'Completed') return false
  await page.goto('/#results/' + job.id)
  await expect(page.locator('.seal-vtk-host').first()).toBeVisible({ timeout: 60000 })
  await page.waitForTimeout(2000)
  // Show the final frame so the screen shows the deformed state.
  const slider = page.locator('input[type="range"]').first()
  if (await slider.count()) {
    const box = (await slider.boundingBox())!
    await page.mouse.click(box.x + box.width - 3, box.y + box.height / 2)
  }
  await page.waitForTimeout(2000)
  return true
}

test('2D compression walk-through', async ({ page, request }) => {
  await sampleMaterials(request)
  await newModel(page, 'compression')
  await shot(page, 'c01-new-model-import')
  await importDrawing(page, 'bulb-seal-door.dxf')
  await shot(page, 'c02-imported')
  await edit(page, request, (rev) => roles(rev.setup))
  await stage(page, 'components')
  await shot(page, 'c03-components-roles')
  await sealMaterials(page, request)
  await shot(page, 'c04-materials')
  await stage(page, 'mesh')
  await shot(page, 'c05-mesh-settings')
  await quickDone(page, 'mesh')
  await shot(page, 'c06-mesh-generated')
  await fixNodes(page, [-7.6, -0.4], [7.6, 0.4])
  await shot(page, 'c07-mounting')
  await stage(page, 'contact')
  await shot(page, 'c08-contact')
  await edit(page, request, (next) => { next.setup.motion.stroke = 5; next.setup.motion.angle = -90 })
  await stage(page, 'motion')
  await shot(page, 'c09-motion')
  const job = await run(page, request, 'c10', ['prepare', 'diagnostics'])
  await openResult(page, job)
  await shot(page, 'c11-results')
  // The response card scrolls on its own: capture all of it.
  const card = page.locator('aside.card').filter({ has: page.locator('.plot') }).first()
  await card.evaluate((element) => { element.style.maxHeight = 'none'; element.style.height = 'auto'; element.style.overflow = 'visible' })
  await card.screenshot({ path: resolve(out, 'c12-results-curve.jpg'), type: 'jpeg', quality: 85 })
})

test('2D holding force walk-through', async ({ page, request }) => {
  await sampleMaterials(request)
  await newModel(page, 'holding_force')
  await importDrawing(page, 'clip-channel-holding.dxf')
  await edit(page, request, (rev) => {
    roles(rev.setup)
    rev.setup.mesh.size = 0.3
  })
  await stage(page, 'materials')
  const rev = await revision(page, request)
  await assign(page, rev.setup.faces.find((face) => !face.cavity)!.id, 'Sample solid rubber')
  await page.reload()
  await stage(page, 'components')
  await page.getByRole('button', { name: T('holding.drawWalls'), exact: true }).click()
  const at = project(page)
  // As in the in-app example: two walls across the channel opening, one each
  // side of the flange path, holding the seal back during withdrawal.
  for (const [x, y] of [[-5, 10.3], [-0.9, 10.3], [0.9, 10.3], [5, 10.3]]) {
    const point = await at(x, y)
    await page.mouse.click(point.x, point.y)
  }
  await shot(page, 'h01-retaining-walls-preview')
  await page.getByRole('button', { name: T('holding.applyWalls') }).click()
  await expect(page.getByTestId('holding-wall-prompt')).toContainText(T('holding.wallsSaved').split('.')[0].split('。')[0], { timeout: 30000 })
  await shot(page, 'h02-retaining-walls-applied')
  await stage(page, 'mesh')
  await quickDone(page, 'mesh')
  await fixNodes(page, [-4.2, -0.3], [4.2, 0.3])
  await shot(page, 'h03-insertion-restraint')
  await edit(page, request, (next) => {
    next.setup.motion.angle = -90; next.setup.motion.stroke = 6
    next.setup.analysis.holding.withdrawal_stroke = 6
  })
  await stage(page, 'motion')
  await shot(page, 'h04-motion')
  await run(page, request, 'h05', ['diagnostics'])
})

test('2D insertion force walk-through', async ({ page, request }) => {
  await sampleMaterials(request)
  await newModel(page, 'insertion_force')
  await importDrawing(page, 'clip-channel-insertion.dxf')
  await edit(page, request, (rev) => {
    roles(rev.setup)
    // The sizes that chapter 14 gives for this drawing.
    const lips = ['Edge 4', 'Edge 5', 'Edge 6', 'Edge 10', 'Edge 11', 'Edge 12']
    const seal = rev.setup.faces.find((face) => !face.cavity)!.component
    rev.setup.mesh.size = 0.3
    for (const edge of rev.setup.edges) {
      if (edge.component !== seal) rev.setup.mesh.local[edge.id] = 0.05
      else if (lips.includes(edge.name)) rev.setup.mesh.local[edge.id] = 0.1
    }
    rev.setup.motion.angle = -90; rev.setup.motion.stroke = 6
  })
  await stage(page, 'components')
  await shot(page, 'i01-components')
  await stage(page, 'materials')
  const rev = await revision(page, request)
  await assign(page, rev.setup.faces.find((face) => !face.cavity)!.id, 'Sample solid rubber')
  await stage(page, 'mesh')
  await quickDone(page, 'mesh')
  await fixNodes(page, [-4.2, -0.3], [4.2, 0.3])
  await shot(page, 'i02-mounting')
  await stage(page, 'motion')
  await shot(page, 'i03-motion')
})

test('3D clip followability walk-through', async ({ page, request }) => {
  await sampleMaterials(request)
  await newModel(page, 'clip_followability')
  await importDrawing(page, 'bulb-seal-section.dxf')
  await edit(page, request, (rev) => roles(rev.setup))
  await sealMaterials(page, request)
  await stage(page, 'mesh')
  await openSetupTab(page, 'panel')
  await page.getByTestId('clip-panel-file').setInputFiles(resolve(examples, 'curved-panel-holes.step'))
  await expect(page.getByTestId('clip-hole-count')).toContainText('3', { timeout: 90000 })
  await settleViewport(page)
  await shot(page, 'k01-panel')
  await openSetupTab(page, 'seal')
  await shot(page, 'k02-seal')
  await openSetupTab(page, 'clips')
  const pitch = page.getByTestId('clip-list').getByRole('spinbutton', { name: T('clip.pitch') })
  await pitch.fill('50')
  await pitch.press('Tab')
  await page.getByTestId('clip-pitch').click()
  await expect(page.getByTestId('clip-row-clip3')).toBeVisible()
  await settleViewport(page)
  await expect(page.getByTestId('clip-nearest-all')).toBeEnabled()
  await expect(page.getByTestId('clip-nearest-clip3')).toBeEnabled({ timeout: 30000 })
  await page.getByTestId('clip-nearest-all').click()
  await expect(page.getByTestId('clip-hole-clip3')).toContainText('H')
  await saveRevision(page)
  await settleViewport(page)
  await shot(page, 'k03-clips')
  await openSetupTab(page, 'step')
  await shot(page, 'k04-step')
  await openSetupTab(page, 'mesh')
  await quickDone(page, 'mesh')
  await shot(page, 'k05-mesh')
})

for (const [simulation, prefix] of [['welt_followability', 'w'], ['otr_followability', 'o']] as const) {
  test(simulation + ' walk-through', async ({ page, request }) => {
    await sampleMaterials(request)
    await newModel(page, simulation)
    await importDrawing(page, 'bulb-seal-section.dxf')
    await shot(page, prefix + '01-imported')
    await edit(page, request, (rev) => { roles(rev.setup); rev.setup.mesh.size = 0.8 })
    await sealMaterials(page, request)
    await stage(page, 'mesh')
    await openSetupTab(page, 'path')
    await shot(page, prefix + '02-path-settings')
    if (prefix === 'w') {
      await page.locator('[data-direction="up"]').first().click()
      await expect(page.getByTestId('welt-plan-guide')).toHaveAttribute('data-direction', 'up')
      await shot(page, 'w04-bend-up')
      await page.locator('[data-direction="right"]').first().click()
      await openSetupTab(page, 'mesh')
      await shot(page, 'w05-mesh-settings')
    }
    if (prefix === 'o') {
      for (const [tab, name] of [['wall', 'o04-wall'], ['seat', 'o05-seat'], ['bond', 'o06-bond']]) {
        await openSetupTab(page, tab)
        await shot(page, name)
      }
      await openSetupTab(page, 'mesh')
    }
    await quickDone(page, 'mesh')
    await shot(page, prefix + '03-mesh-3d')
    if (prefix === 'w') {
      await openBentResult(page, request, 'up')
      await page.getByTestId('playback').locator('input[type=range]').focus()
      await page.keyboard.press('End')
      await expect(page.getByTestId('playback')).toContainText('3 / 3')
      await expect(page.getByTestId('vtk-viewport')).toHaveAttribute('data-mirrored', 'on')
      await shot(page, 'w06-result-mirrored')
    }
  })
}
