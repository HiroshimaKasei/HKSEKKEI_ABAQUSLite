import { expect, test } from './fixtures'
import { settleViewport } from './viewport-ready'
import { openSetupTab } from './setup-panel'

type Triangle = number[][]

/** Binary STL of a flat plate at Y = y spanning the given X and Z ranges. */
function plate(y: number, [x0, x1]: number[], [z0, z1]: number[]) {
  return stl([
    [[x0, y, z0], [x1, y, z0], [x1, y, z1]],
    [[x0, y, z0], [x1, y, z1], [x0, y, z1]],
  ])
}

/** A 2 mm grid sheet at Y = y with a 4 × 2 mm opening centred at each (x, z). */
function sheet(y: number, holes: number[][]) {
  const triangles: Triangle[] = []
  for (let x = -30; x < 30; x += 2)
    for (let z = -20; z < 170; z += 2) {
      if (holes.some(([hx, hz]) => x + 1 > hx - 2 && x + 1 < hx + 2 && z + 1 > hz - 1 && z + 1 < hz + 1)) continue
      triangles.push([[x, y, z], [x + 2, y, z], [x + 2, y, z + 2]], [[x, y, z], [x + 2, y, z + 2], [x, y, z + 2]])
    }
  return stl(triangles)
}

function stl(triangles: Triangle[]) {
  const buffer = Buffer.alloc(84 + 50 * triangles.length)
  buffer.writeUInt32LE(triangles.length, 80)
  triangles.forEach((corners, i) => {
    let offset = 84 + 50 * i + 12
    for (const corner of corners)
      for (const value of corner) {
        buffer.writeFloatLE(value, offset)
        offset += 4
      }
  })
  return buffer
}

async function clipModel(page: import('@playwright/test').Page) {
  await page.goto('/')
  // Settings prefill the type after load; select it once that has happened.
  const type = page.getByLabel('Simulation type')
  await expect(async () => {
    await type.selectOption('clip_followability')
    await expect(type).toHaveValue('clip_followability', { timeout: 500 })
  }).toPass()
  await page.waitForTimeout(300)
  await expect(type).toHaveValue('clip_followability')
  await page.getByTestId('file-new').click()
  await expect(page.locator('.workspace').getByText('3D clip-mounted seal followability', { exact: true }).first())
    .toBeVisible({ timeout: 15000 })

  // A 10 x 4 mm section whose bottom edge crosses the origin: the automatic clip face.
  const section: (number | string)[] = [0, 'SECTION', 2, 'HEADER', 9, '$INSUNITS', 70, 4,
    0, 'ENDSEC', 0, 'SECTION', 2, 'ENTITIES']
  const corners = [[-5, 0], [5, 0], [5, 4], [-5, 4]]
  corners.forEach(([x, y], i) => {
    const [nextX, nextY] = corners[(i + 1) % corners.length]
    section.push(0, 'LINE', 8, 'SEAL', 10, x, 20, y, 11, nextX, 21, nextY)
  })
  section.push(0, 'ENDSEC', 0, 'EOF')
  await page.locator('input[type=file][accept=".dxf,.dwg"]').setInputFiles({
    name: 'seal.dxf', mimeType: 'application/dxf', buffer: Buffer.from(section.join('\n') + '\n'),
  })
  await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2', { timeout: 60000 })
  await page.locator('[data-stage="mesh"]').click()
  const setup = page.getByTestId('clip-setup')
  await expect(setup).toBeVisible()
  await expect(page.getByTestId('vtk-viewport')).toHaveAttribute('data-dimension', '3D')
}

test('clip followability: import a panel, space clips and aim them at the panel', async ({ page }) => {
  await clipModel(page)

  // The panel sits 8 mm below the clip face, across the whole 150 mm seal.
  await page.getByTestId('clip-panel-file').setInputFiles({
    name: 'panel.stl', mimeType: 'model/stl', buffer: plate(-8, [-30, 30], [-20, 170]),
  })
  await expect(page.getByTestId('clip-panel')).toContainText('panel.stl')
  await expect(page.getByTestId('clip-panel')).toContainText('2 triangles')

  await openSetupTab(page, 'clips')
  // The clip face is known in the flat view too, so its fold stays closed.
  const face = page.getByTestId('clip-face')
  await page.getByRole('button', { name: '2D', exact: true }).click()
  await expect(page.locator('.canvas-card')).toContainText('XY section')
  await page.waitForTimeout(500)
  await expect(face).not.toHaveAttribute('open')
  await expect(face.locator('.clip-issue')).toHaveCount(0)
  await page.getByRole('button', { name: '3D', exact: true }).click()
  const list = page.getByTestId('clip-list')
  await list.getByRole('spinbutton', { name: 'Number of clips' }).fill('3')
  await list.getByRole('spinbutton', { name: 'Number of clips' }).press('Tab')
  await page.getByTestId('clip-space').click()
  for (const id of ['clip1', 'clip2', 'clip3']) await expect(page.getByTestId('clip-row-' + id)).toBeVisible()
  await expect(page.getByTestId('clip-hole-clip1')).toContainText('No hole yet')

  await settleViewport(page)
  // Projected holes come from the live preview; wait until each clip has one.
  for (const id of ['clip1', 'clip2', 'clip3'])
    await expect(page.getByTestId('clip-row-' + id).getByRole('button', { name: 'Straight ahead' })).toBeEnabled()
  await page.getByTestId('clip-project-all').click()
  for (const id of ['clip1', 'clip2', 'clip3']) {
    // Straight ahead of a clip on the -Y face is the plate point 8 mm below it.
    await expect(page.getByTestId('clip-hole-' + id)).toContainText('Hole (panel coordinates)')
    await expect(page.getByTestId('clip-hole-' + id)).toContainText('-8')
    await expect(page.getByTestId('clip-row-' + id)).toContainText('travel 7.30 mm')
  }
  await expect(page.getByText(/clip\(s\) have no hole/)).toHaveCount(0)

  // The interaction and step defaults mirror the reference model.
  await openSetupTab(page, 'step')
  await expect(page.getByTestId('clip-contact').getByRole('spinbutton', { name: /Friction/ })).toHaveValue('0.7')
  await expect(page.getByTestId('clip-step')).toContainText('ENCASTRE')
})

test('clip followability: lay clips out at a pitch and bind them to panel holes', async ({ page }) => {
  await clipModel(page)
  // Openings below the clip line at 25, 75 and 125 mm, plus one off to the side.
  await page.getByTestId('clip-panel-file').setInputFiles({
    name: 'holes.stl', mimeType: 'model/stl', buffer: sheet(-8, [[0, 25], [0, 75], [0, 125], [20, 75]]),
  })
  await expect(page.getByTestId('clip-hole-count')).toHaveText('4 hole(s) found in the panel')

  await openSetupTab(page, 'clips')
  const list = page.getByTestId('clip-list')
  const pitch = list.getByRole('spinbutton', { name: 'Clip pitch' })
  await pitch.fill('50')
  await pitch.press('Tab')
  await expect(page.getByTestId('clip-pitch-fit')).toHaveText('3 clip(s) fit, centred on the seal')
  await page.getByTestId('clip-pitch').click()
  for (const id of ['clip1', 'clip2', 'clip3']) await expect(page.getByTestId('clip-row-' + id)).toBeVisible()
  await expect(page.getByTestId('clip-row-clip1').getByRole('spinbutton', { name: 'Distance from the start' })).toHaveValue('25')
  await expect(page.getByTestId('clip-gap-clip2')).toHaveText('pitch 50.00 mm')

  await settleViewport(page)
  await expect(page.getByTestId('clip-nearest-all')).toBeEnabled()
  for (const id of ['clip1', 'clip2', 'clip3'])
    await expect(page.getByTestId('clip-nearest-' + id)).toBeEnabled()
  await page.getByTestId('clip-nearest-all').click()
  for (const [id, hole] of [['clip1', 'H1'], ['clip2', 'H2'], ['clip3', 'H3']]) {
    await expect(page.getByTestId('clip-hole-' + id)).toContainText(`Bound to hole ${hole} (4.00 × 2.00 mm)`)
    await expect(page.getByTestId('clip-row-' + id)).toContainText('travel 7.30 mm')
  }

  // Three path lines and the hole discs can be hidden; they return for the clip tools.
  const host = page.locator('.seal-vtk-host')
  await expect(host).toHaveAttribute('data-guides', '4')
  await page.getByTestId('annotations-toggle').click()
  await expect(host).toHaveAttribute('data-guides', '0')
  await page.getByTestId('clip-add-pick').click()
  await expect(host).toHaveAttribute('data-guides', '4')
  await page.getByTestId('clip-add-pick').click()
  await expect(host).toHaveAttribute('data-guides', '0')
  // A tool that is still on ends with its tab.
  await page.getByTestId('clip-add-pick').click()
  await expect(host).toHaveAttribute('data-guides', '4')
  await openSetupTab(page, 'step')
  await expect(host).toHaveAttribute('data-guides', '0')
})
