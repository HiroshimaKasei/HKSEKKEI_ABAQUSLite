import { expect, test } from './fixtures'

test('an open model follows a change made by an assistant and keeps an unsaved edit', async ({ page, request }) => {
  const made = await (await request.post('/api/projects', { data: { name: 'Followed', example: true, template: 'two-panel' } })).json()
  await page.goto('/#workspace/' + made.project)
  await expect(page.getByTestId('vtk-viewport')).toBeVisible()
  const parts = page.locator('.tree-row', { hasText: 'Closing panel' })
  await expect(parts.first()).toBeVisible()

  // Moving a part changes the geometry, which a page could otherwise not merge.
  const moved = await request.post('/api/projects/' + made.project + '/components/move', {
    data: { base: made.id, components: ['panel'], translate: [0, 2] },
  })
  expect(moved.ok()).toBeTruthy()
  await expect(page.getByText('changed outside this page')).toBeVisible({ timeout: 10000 })

  // Deleting a part removes it from the open page as well.
  const now = await moved.json()
  const gone = await request.post('/api/projects/' + made.project + '/components/remove', {
    data: { base: now.id, components: ['panel'] },
  })
  expect(gone.ok()).toBeTruthy()
  await expect(parts).toHaveCount(0, { timeout: 10000 })

  // The page still saves its own edits on top of the new state.
  const before = (await gone.json()).id
  await page.getByRole('button', { name: /Mesh/ }).first().click()
  const size = page.getByLabel(/Global size/)
  await size.fill('0.8')
  await size.press('Enter')
  await expect.poll(async () => {
    const head = await (await request.get('/api/workspace/' + made.project)).json()
    return [head.id !== before, head.setup.mesh.size, head.setup.components.length]
  }, { timeout: 10000 }).toEqual([true, 0.8, 2])
})
