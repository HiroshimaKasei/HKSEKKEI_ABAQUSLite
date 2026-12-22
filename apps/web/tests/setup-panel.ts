import type { Page } from '@playwright/test'

/** Opens every folded explanation in the setup panel. */
export async function showDetails(page: Page) {
  await page.locator('.right details.setup-more').first().waitFor()
  await page.evaluate(() => {
    for (const block of document.querySelectorAll<HTMLDetailsElement>('.right details.setup-more')) block.open = true
  })
}

/** Opens one tab of the long 3D setups inside the mesh step. */
export async function openSetupTab(page: Page, id: string) {
  await page.locator(`[data-setup-tab="${id}"]`).click()
}
