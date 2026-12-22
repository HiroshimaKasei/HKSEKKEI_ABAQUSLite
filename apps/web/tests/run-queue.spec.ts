import { expect, test } from './fixtures'
import { randomUUID } from 'node:crypto'
import { mkdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { Job, Revision } from '../src/api'
import { meshAndDeck } from './pipeline'
import { prepareRunSave } from './submit'

/** Start one simulation, then set up and start the next one without waiting for it. */
test('the next simulation is set up and started while the first one runs', async ({ page, request }) => {
  const create = async (name: string): Promise<Revision> =>
    (await request.post('/api/projects', { data: { name, example: true } })).json()
  const folder = join(tmpdir(), 'aqol-run-queue-' + randomUUID())
  mkdirSync(folder, { recursive: true })
  const first = await create('Queue first')
  const { deck } = await meshAndDeck(request, first)
  const saved = await (
    await request.post('/api/files/model/save', {
      data: { revision: first.id, path: join(folder, 'first.aqmodel') },
    })
  ).json()
  const submit = async (name: string): Promise<Job> => {
    const response = await request.post('/api/runs', {
      data: {
        revision: first.id, deck: deck.id, token: randomUUID(), name, mode: 'ABAQUS', cpus: 1,
        model_path: saved.path, model_sha: saved.sha256,
      },
    })
    expect(response.ok()).toBeTruthy()
    return response.json()
  }
  const running = await submit('Queue run 1')
  // Long enough in line for everything below, whatever the speed of the test PC.
  for (let n = 2; n <= 6; n += 1) await submit('Queue run ' + n)

  // The next model goes from mesh to deck while these runs are still in line.
  const next = await create('Queue next')
  await meshAndDeck(request, next)
  const line = await (await request.get('/api/runs/page?page_size=1')).json()
  expect(line.in_line).toBeGreaterThan(1)

  await page.setViewportSize({ width: 1424, height: 860 })
  await page.goto('/#workspace/' + next.project)
  await page.locator('.steps button', { hasText: 'Results' }).click()
  await expect(page.getByTestId('submit-reason')).toContainText('Runs before this one')
  await prepareRunSave(page)
  await page.getByTestId('submit').click()
  await expect(page).toHaveURL(/#diagnostics\//, { timeout: 60000 })

  // The run page says how many come first and leads to the next setup.
  await expect(page.getByTestId('run-ahead')).toContainText('Runs before this one')
  const box = (await page.getByTestId('run-next').boundingBox())!
  expect(box.y + box.height).toBeLessThan(860)
  await page.getByTestId('run-next').getByRole('button', { name: 'Choose another model' }).click()
  await expect(page).toHaveURL(/#dashboard/)
  await expect(page.locator('.run-card tbody tr').first()).toContainText('Waiting, runs before it')
  await page.goBack()
  await page.getByTestId('run-next').getByRole('button', { name: 'Change this model' }).click()
  await expect(page).toHaveURL(new RegExp('#workspace/' + next.project))
  await expect(page.locator('.steps')).toBeVisible()

  // The bar shows this run until the model is changed; then it leads to the next run.
  await expect(page.getByTestId('quick-run')).toContainText('View running analysis')
  const setup = structuredClone(next.setup)
  setup.motion.stroke = (setup.motion.stroke ?? 0) + 1
  const changed = await request.put('/api/projects/' + next.project, { data: { base: next.id, setup } })
  expect(changed.ok()).toBeTruthy()
  await expect(page.getByTestId('quick-run')).not.toContainText('View running analysis', { timeout: 20000 })
  await expect(page.getByTestId('quick-deck')).toBeEnabled({ timeout: 20000 })

  // A finished run no longer offers it.
  await expect
    .poll(async () => ((await (await request.get('/api/jobs/' + running.id)).json()) as Job).status, { timeout: 90000 })
    .toBe('Completed')
  await page.goto('/#diagnostics/' + running.id)
  await expect(page.getByTestId('run-progress')).toBeVisible()
  await expect(page.getByTestId('run-next')).toHaveCount(0)
})
