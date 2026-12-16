import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { expect, test } from './fixtures'

const root = resolve(import.meta.dirname, '../../..')
const python = process.env.SEAL_TEST_PYTHON || join(root, '.venv', 'Scripts', 'python.exe')

/** A block with a round void, plus an open sheet, written by the CAD kernel. */
function stepFile(shape: 'solid' | 'sheet') {
  const path = join(mkdtempSync(join(tmpdir(), 'stepmesh-')), shape + '.stp')
  const build = shape === 'solid'
    ? 'a=o.addBox(0,0,0,20,20,10); b=o.addCylinder(10,10,-1,0,0,12,4); o.cut([(3,a)],[(3,b)])'
    : 'o.addRectangle(0,0,0,30,20)'
  execFileSync(python, ['-c',
    'import gmsh,sys; gmsh.initialize([]); gmsh.option.setNumber("General.Terminal",0); o=gmsh.model.occ; '
    + build + '; o.synchronize(); gmsh.write(sys.argv[1]); gmsh.finalize()', path])
  return path
}

test('a STEP solid is imported, meshed, shown and saved as an INP file', async ({ page }) => {
  await page.goto('/#dashboard')
  await page.getByTestId('nav-step-mesh').click()
  await expect(page.getByRole('heading', { name: 'STEP to Abaqus mesh' })).toBeVisible()
  await page.locator('input[type=file]').setInputFiles(stepFile('solid'))
  await expect(page.getByRole('heading', { name: 'solid.stp' })).toBeVisible({ timeout: 60000 })
  await expect(page.getByText('CAD shape (not meshed yet)')).toBeVisible()
  await expect(page.getByLabel('Element type')).toHaveValue('C3D10H')

  await page.getByLabel('Element size').fill('3')
  await page.getByLabel('Element size').press('Enter')
  await expect(page.getByLabel('Smallest element edge')).toHaveValue('1.5')
  await page.getByRole('button', { name: 'Generate solid mesh' }).click()
  const result = page.getByTestId('stepmesh-result')
  await expect(result).toBeVisible({ timeout: 90000 })
  await expect(result).toContainText('No badly shaped elements.')
  await expect(page.getByText(/Mesh, [\d,]+ elements/)).toBeVisible()
  await expect(page.getByTestId('vtk-viewport')).toHaveAttribute('data-scene-actors', '1')

  // On a small window the page itself scrolls, so the last control is reachable.
  await page.setViewportSize({ width: 1280, height: 600 })
  const deleteButton = page.getByRole('button', { name: 'Delete solid.stp' }).first()
  await deleteButton.scrollIntoViewIfNeeded()
  await expect(deleteButton).toBeInViewport()

  const waiting = page.waitForEvent('download')
  await page.getByRole('link', { name: /Save INP file/ }).click()
  const download = await waiting
  expect(download.suggestedFilename()).toBe('solid_C3D10H_3mm.inp')
  const text = readFileSync(await download.path(), 'ascii')
  expect(text).toContain('*Part, name=SOLID')
  expect(text).toContain('*Element, type=C3D10H')
  expect(text).toContain('name=OUTER_SKIN')

  // The finished mesh is still there after a reload, and can be deleted.
  await page.reload()
  await expect(result).toBeVisible()
  await page.getByRole('button', { name: 'Delete solid.stp' }).first().click()
  await expect(page.getByText('Import a STEP file (.stp or .step) to begin.')).toBeVisible()
})

test('a sheet offers surface elements only, and an unreadable file says so', async ({ page }) => {
  await page.goto('/#step-mesh')
  const input = page.locator('input[type=file]')
  await input.setInputFiles({ name: 'bad.stp', mimeType: 'application/step', buffer: Buffer.from('nothing') })
  await expect(page.getByRole('alert')).toContainText('could not be read', { timeout: 60000 })
  await input.setInputFiles(stepFile('sheet'))
  await expect(page.getByText('Surfaces only, no solid')).toBeVisible({ timeout: 60000 })
  await expect(page.getByLabel('Element type').locator('option')).toHaveCount(3)
  await page.getByRole('button', { name: 'Generate surface mesh' }).click()
  await expect(page.getByTestId('stepmesh-result')).toBeVisible({ timeout: 90000 })
})
