import type { APIRequestContext, Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { saveRevision } from './save'
import type { Job, Revision } from '../src/api'

const create = async (request: APIRequestContext, data: object) =>
  (await (await request.post('/api/projects', { data })).json()) as Revision
const current = async (request: APIRequestContext, project: string) =>
  (await (await request.get('/api/workspace/' + project)).json()) as Revision
const shape = ({ setup }: Revision) => ({ faces: setup.faces, edges: setup.edges, vertices: setup.vertices })

const components = (page: Page) =>
  page.getByRole('navigation', { name: 'Workflow' }).getByRole('button', { name: 'Components' }).click()

/** Add a guide through the coordinate fields. */
async function guide(page: Page, values: [number, number, number, number]) {
  for (const [label, value] of [['Cut start X', values[0]], ['Cut start Y', values[1]], ['Cut end X', values[2]], ['Cut end Y', values[3]]] as const) {
    const field = page.getByLabel(label)
    await field.fill(String(value))
    await field.press('Enter')
  }
  await page.getByRole('button', { name: 'Add guide from coordinates' }).click()
}

test('a partition can be undone and redone, step by step, also after a reload', async ({ page, request }) => {
  const model = await create(request, { name: 'Partition history', example: true })
  await page.goto('/#workspace/' + model.project)
  await components(page)
  await page.locator('.region-list button', { hasText: 'Mounting foot' }).first().click()
  const undo = page.getByTestId('history-undo'), redo = page.getByTestId('history-redo')
  await expect(undo).toBeDisabled()
  await expect(redo).toBeDisabled()

  // While drawing, undo and redo work on the guides.
  await page.getByRole('button', { name: /Precision entry/ }).click()
  const guides = page.getByTestId('cut-guides').locator('li')
  await guide(page, [0, 0.5, 0, 2.5])
  await expect(page.getByTestId('partition-plan')).toHaveAttribute('data-status', 'valid')
  await guide(page, [1, 0.5, 1, 2.5])
  await expect(guides).toHaveCount(2)
  await page.getByRole('button', { name: 'Remove guide 1' }).click()
  await expect(guides).toHaveCount(1)
  await expect(page.getByRole('button', { name: 'Undo last guide' })).toBeEnabled()
  await page.getByRole('button', { name: 'Undo last guide' }).click()
  await expect(guides).toHaveCount(2)
  await expect(guides.first()).toContainText('0.00, 0.50')
  await page.getByRole('button', { name: 'Undo last guide' }).click()
  await expect(guides).toHaveCount(1)
  await page.getByRole('button', { name: 'Redo guide' }).click()
  await expect(guides).toHaveCount(2)
  await page.getByRole('heading', { name: 'Partition this seal region' }).click()
  await page.keyboard.press('Control+z')
  await expect(guides).toHaveCount(1)
  await expect(page.getByTestId('partition-plan')).toHaveAttribute('data-status', 'valid')
  await page.getByRole('button', { name: 'Apply partition' }).click()

  // Applying rebuilds the page; the way back must survive it.
  await expect(undo).toBeEnabled()
  const split = await current(request, model.project)
  expect(split.setup.faces).toHaveLength(model.setup.faces.length + 1)
  await page.reload()
  await components(page)
  await expect(page.getByTestId('model-history').locator('li')).toHaveText([/Region partitioned · Mounting foot/, /Opened model/])
  await undo.click()
  await expect(redo).toBeEnabled()
  expect(shape(await current(request, model.project))).toEqual(shape(model))
  await page.keyboard.press('Control+y')
  await expect(redo).toBeDisabled()
  await expect.poll(async () => shape(await current(request, model.project))).toEqual(shape(split))

  // Deleted parts come back as well, and the list jumps over several steps.
  await page.getByRole('button', { name: 'Delete Closing panel from the model' }).click()
  await expect(page.getByTestId('model-history').locator('li').first()).toContainText('Part deleted · Closing panel')
  await page.getByTestId('model-history').getByRole('button', { name: /Opened model/ }).click()
  await expect(undo).toBeDisabled()
  await expect.poll(async () => shape(await current(request, model.project))).toEqual(shape(model))
  await expect(page.getByRole('button', { name: 'Delete Closing panel from the model' })).toBeVisible()

  // A new change replaces the undone ones; nothing is removed from the store.
  await page.getByRole('button', { name: 'Leave Closing panel out of the simulation' }).click()
  await expect(page.getByTestId('model-history').locator('li')).toHaveText([/Part disabled · Closing panel/, /Opened model/])
  await expect(redo).toBeDisabled()
  expect((await request.get('/api/revisions/' + split.id)).ok()).toBeTruthy()
})

test('a disabled part stays in the model but not in the simulation', async ({ page, request }) => {
  const model = await create(request, { name: 'Disable part', example: true, template: 'two-panel' })
  const body = model.setup.components.find((part) => part.role === 'vehicle_body')!
  const door = model.setup.components.find((part) => part.role === 'moving_panel')!
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.goto('/#workspace/' + model.project)
  const row = page.locator('.tree-row', { hasText: body.name })
  const button = page.getByRole('button', { name: `Leave ${body.name} out of the simulation` })
  // It follows the delete button and has its own colour.
  const remove = page.getByRole('button', { name: `Delete ${body.name} from the model` })
  expect(await remove.evaluate((node) => node.nextElementSibling?.className)).toBe('tree-disable')
  const colour = (node: Element) => getComputedStyle(node.querySelector('svg')!).color
  expect(await button.evaluate(colour)).not.toBe(await remove.evaluate(colour))

  await expect(button).toHaveAttribute('aria-pressed', 'false')
  await button.click()
  await expect(button).toHaveAttribute('aria-pressed', 'true')
  await expect(row).toContainText('Disabled')
  await saveRevision(page)
  const off = await current(request, model.project)
  expect(off.setup.components.find((part) => part.id === body.id)).toEqual({ ...body, disabled: true })
  expect(shape(off)).toEqual(shape(model))
  expect(off.setup.analysis.mode).toBe('door_only')
  expect(off.mesh_compat).not.toBe(model.mesh_compat)

  const workflow = page.getByRole('navigation', { name: 'Workflow' })
  await workflow.getByRole('button', { name: 'Mesh' }).click()
  await page.getByRole('button', { name: 'Generate mesh', exact: true }).click()
  await expect(page.getByTestId('mesh-status')).toContainText('Mesh ready', { timeout: 60000 })
  await expect(page.getByTestId('mesh-components')).not.toContainText(body.name)
  const jobs: Job[] = await (await request.get('/api/meshes?project=' + model.project)).json()
  const mesh = await (await request.get(`/api/jobs/${jobs[0].id}/artifacts/mesh.json`)).json()
  const meshed = new Set(mesh.elements.map((element: { component: string }) => element.component))
  expect(meshed.has(body.id)).toBe(false)
  expect(meshed.has(door.id)).toBe(true)

  // Enabling it again gives exactly the model from before.
  await button.click()
  await expect(button).toHaveAttribute('aria-pressed', 'false')
  await saveRevision(page)
  const back = await current(request, model.project)
  expect(back.setup).toEqual(model.setup)
  expect(back.mesh_compat).toBe(model.mesh_compat)
  expect(errors).toEqual([])
})

test('the last part in use cannot be disabled', async ({ page, request }) => {
  const model = await create(request, { name: 'Last part', example: true })
  await page.goto('/#workspace/' + model.project)
  const buttons = page.locator('.tree-disable')
  await expect(buttons).toHaveCount(model.setup.components.length)
  for (let i = 1; i < model.setup.components.length; i++) await buttons.nth(i).click()
  await expect(buttons.first()).toBeDisabled()
  await expect(page.locator('.tree-delete').first()).toBeDisabled()
  await saveRevision(page)
  expect((await current(request, model.project)).setup.components.map((part) => part.disabled)).toEqual([false, ...Array(model.setup.components.length - 1).fill(true)])
})
