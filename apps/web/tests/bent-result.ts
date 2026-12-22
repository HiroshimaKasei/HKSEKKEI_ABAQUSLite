import type { APIRequestContext, Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { expect } from './fixtures'

const root = resolve('..', '..')

/** Opens a made-up Welt result bent to one side; no solver is involved. `ready` is the panel to wait for. */
export async function openBentResult(page: Page, request: APIRequestContext, side: string, ready = 'welt-bend') {
  const folder = mkdtempSync(join(tmpdir(), 'aqol-bend-'))
  execFileSync(process.env.SEAL_TEST_PYTHON || join(root, '.venv', 'Scripts', 'python.exe'), [
    join(root, 'scripts', 'manufactured_result_fixtures.py'), '--folder', folder, '--bend', side,
  ])
  const opened = await request.post('/api/files/result/open', { data: { path: join(folder, `bend-${side}.aqresult`) } })
  expect(opened.ok(), await opened.text()).toBeTruthy()
  await page.goto('/#results/' + (await opened.json()).id)
  await expect(page.getByTestId(ready)).toBeVisible()
}
