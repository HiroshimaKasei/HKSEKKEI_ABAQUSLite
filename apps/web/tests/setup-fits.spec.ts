import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { settleViewport } from './viewport-ready'
import type { Revision } from '../src/api'

/**
 * Setting up a simulation needs no scrolling: at the size the desktop window
 * opens with, every control of every step lies inside the setup panel.
 */
const DRAWINGS: Record<string, string> = {
  compression: 'bulb-seal-door.dxf',
  insertion_force: 'clip-channel-insertion.dxf',
  holding_force: 'clip-channel-holding.dxf',
  welt_followability: 'bulb-seal-section.dxf',
  otr_followability: 'bulb-seal-section.dxf',
  clip_followability: 'bulb-seal-section.dxf',
}

/** Controls of the setup panel below its lower edge, before any scrolling. */
function below(page: Page) {
  return page.evaluate(() => {
    const panel = document.querySelector<HTMLElement>('.workgrid > .right')!
    panel.scrollTop = 0
    const edge = panel.getBoundingClientRect().bottom
    return [...panel.querySelectorAll<HTMLElement>('button, input, select, summary, textarea')]
      .filter((control) => control.offsetParent && !control.closest('.clip-rows') && control.getBoundingClientRect().bottom > edge + 1)
      .map((control) => control.tagName.toLowerCase() + ': ' + (control.closest('label') ?? control).textContent!.trim().slice(0, 40))
  })
}

for (const [simulation, file] of Object.entries(DRAWINGS)) {
  test('every step of ' + simulation + ' fits the setup panel', async ({ page, request }) => {
    test.setTimeout(150000)
    const made: Revision = await (
      await request.post('/api/projects', { data: { name: 'Fits ' + simulation, simulation } })
    ).json()
    await page.setViewportSize({ width: 1424, height: 860 })
    await page.goto('/#workspace/' + made.id)
    await page.locator('input[type=file][accept=".dxf,.dwg"]').setInputFiles({
      name: file,
      mimeType: 'application/dxf',
      buffer: readFileSync(resolve('../../examples/practice', file)),
    })
    await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2', { timeout: 60000 })
    const id = await page.locator('.workspace').getAttribute('data-setup-id')
    const rev: Revision = await (await request.get('/api/revisions/' + id)).json()
    for (const part of rev.setup.components)
      part.role = rev.setup.faces.some((face) => face.component === part.id) ? 'seal' : 'moving_panel'
    const saved = await request.put('/api/projects/' + rev.project, { data: { base: rev.id, setup: rev.setup } })
    expect(saved.ok(), await saved.text()).toBeTruthy()
    const next: Revision = await saved.json()
    await page.goto('/#workspace/' + next.id)
    await expect(page.locator('.workspace')).toHaveAttribute('data-setup-id', next.id)
    await settleViewport(page)

    for (const language of ['en', 'ja']) {
      if ((await page.locator('html').getAttribute('lang')) !== language) await page.locator('.lang-button').click()
      await expect(page.locator('html')).toHaveAttribute('lang', language)
      const steps = await page.locator('[data-stage]').evaluateAll((all) => all.map((e) => (e as HTMLElement).dataset.stage!))
      expect(steps.length).toBe(simulation.endsWith('followability') ? 5 : 8)
      for (const step of steps) {
        await page.locator(`[data-stage="${step}"]`).click()
        const tabs = await page.locator('[data-setup-tab]').evaluateAll((all) => all.map((e) => (e as HTMLElement).dataset.setupTab!))
        for (const tab of tabs.length ? tabs : ['']) {
          if (tab) await page.locator(`[data-setup-tab="${tab}"]`).click()
          await expect.poll(() => below(page), { message: [language, step, tab].join(' ') }).toEqual([])
          // The words of the bend directions stay inside their buttons, beside the drawing of the bend.
          if (simulation === 'welt_followability' && tab === 'path') {
            const wide = await page.locator('[data-testid="bend-direction"] button').evaluateAll((all) =>
              all.filter((button) => button.scrollWidth > button.clientWidth).map((button) => button.textContent))
            expect(wide).toEqual([])
            await expect(page.getByTestId('welt-plan-guide')).toBeVisible()
          }
        }
      }
    }
  })
}
