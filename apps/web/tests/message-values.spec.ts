import { expect, test } from './fixtures'
import type { Revision } from '../src/api'

// Step tooltips translate the server's stage code. Codes whose message has a
// value (an open-profile count, a region count, a label) must be filled from
// the matching finding, never shown as a raw {placeholder}.
test('step tooltips show message values, never a raw {placeholder}', async ({ page, request }) => {
  const created: Revision = await (
    await request.post('/api/projects', { data: { name: 'Tooltip values', example: true } })
  ).json()
  const setup = structuredClone(created.setup)
  for (const face of setup.faces) if (!face.cavity) face.material = null
  const revision: Revision = await (
    await request.put('/api/projects/' + created.project, { data: { base: created.id, setup } })
  ).json()
  const readiness = await (await request.get('/api/revisions/' + revision.id + '/readiness')).json()
  expect(readiness.stage_states.materials.code).toBe('material.unassigned')
  const count = setup.faces.filter((face) => !face.cavity).length

  await page.goto('/#workspace/' + revision.id)
  const workflow = page.getByRole('navigation', { name: 'Workflow' })
  await expect(workflow.locator('[data-stage="materials"]')).toHaveAttribute(
    'title',
    new RegExp(count + ' regions have no material'),
  )
  for (const title of await workflow.locator('[data-stage]').evaluateAll((items) =>
    items.map((item) => item.getAttribute('title') ?? ''),
  ))
    expect(title).not.toMatch(/\{[a-z_]+\}/)
})

test('the step plan counts components without a role', async ({ page, request }) => {
  const created: Revision = await (
    await request.post('/api/projects', { data: { name: 'Plan count', example: true } })
  ).json()
  const setup = structuredClone(created.setup)
  for (const component of setup.components) component.role = 'unassigned'
  const revision: Revision = await (
    await request.put('/api/projects/' + created.project, { data: { base: created.id, setup } })
  ).json()
  await page.goto('/#workspace/' + revision.id)
  await page.getByRole('navigation', { name: 'Workflow' }).getByRole('button', { name: 'Motion' }).click()
  await expect(page.getByTestId('step-plan-components.unassigned')).toContainText(
    setup.components.length + ' components have no role',
  )
  await expect(page.locator('body')).not.toContainText(/\{[a-z_]+\}/)
})
