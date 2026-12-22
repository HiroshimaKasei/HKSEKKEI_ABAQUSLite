import { expect, test } from './fixtures'

const version = (state: string, more: object = {}) => ({
  commit: 'abc1234', number: 52, date: '2026-12-16T14:47:33+09:00', title: 'A release', branch: 'main', repository: 'owner/app',
  update: { state, detail: '', checked: Date.now() / 1000, files: [], latest: null, jobs: [], ...more },
})

test('the dashboard names the real running version', async ({ page, request }) => {
  const git = (await (await request.get('/api/health')).json()).git
  await page.goto('/#dashboard')
  const line = page.getByTestId('version-line')
  await expect(line).toBeVisible()
  if (git) await expect(page.getByTestId('version-name')).toContainText(git)
})

test('the line says when to restart and why a PC could not update', async ({ page }) => {
  let answer = version('available', { latest: { commit: 'def5678', number: 53, date: '2026-12-17T09:00:00+09:00', title: 'Next' } })
  const signIn: boolean[] = []
  await page.route('**/api/version', (route) => route.fulfill({ json: answer }))
  await page.route('**/api/version/check', (route) => {
    signIn.push(route.request().postDataJSON().sign_in)
    return route.fulfill({ json: version('current') })
  })
  const line = page.getByTestId('version-line')
  await page.goto('/#dashboard')
  await expect(line).toContainText('Version 52 (abc1234)')
  await expect(line).toContainText('Close Abaqus-Lite and start it again to update.')
  await expect(line).toContainText('53 (def5678)')

  answer = version('sign_in', { detail: 'fatal: could not read Username' })
  await page.reload()
  await expect(line).toContainText('did not accept the sign-in')
  await page.getByRole('button', { name: 'Sign in to GitHub' }).click()
  await expect(line).toContainText('Up to date.')
  expect(signIn).toEqual([true])

  answer = version('local_changes', { files: ['services/store.py'] })
  await page.reload()
  await expect(line).toContainText('services/store.py')
  await page.getByRole('button', { name: 'Check for updates' }).click()
  await expect(line).toContainText('Up to date.')
  expect(signIn).toEqual([true, false])
})

test('the line names what holds a newer version back', async ({ page }) => {
  const latest = { commit: 'def5678', number: 53, date: '2026-12-17T09:00:00+09:00', title: 'Next' }
  let answer = version('busy', { latest, jobs: [{ name: 'Door closing', status: 'Waiting for license' }] })
  await page.route('**/api/version', (route) => route.fulfill({ json: answer }))
  const line = page.getByTestId('version-line')
  await page.goto('/#dashboard')
  await expect(line).toContainText('Unfinished: Door closing (Waiting for license).')
  await expect(line).toContainText('53 (def5678)')
  answer = version('in_use', { latest, files: ['README.md'] })
  await page.reload()
  await expect(line).toContainText('another program has these files open')
  await expect(line).toContainText('README.md')
  answer = version('install_failed', { latest, detail: 'error: unable to create file' })
  await page.reload()
  await line.getByText('Details', { exact: true }).click()
  await expect(line).toContainText('unable to create file')
})
