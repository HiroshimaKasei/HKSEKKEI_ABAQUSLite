import type { Revision } from '../src/api'
import { registerTestMaterials } from './libraryFixture'
import { currentSetupId, saveRevision } from './save'
import { expect, test } from './fixtures'
import { openSetupTab } from './setup-panel'
import { openBentResult } from './bent-result'

test('new Welt model keeps its simulation type and exposes its path inputs', async ({ page }) => {
  await page.goto('/')
  const selector = page.getByRole('combobox', { name: 'Simulation type' })
  await expect(selector).toHaveValue('compression')
  await selector.selectOption('welt_followability')
  await page.getByTestId('file-new').click()
  await expect(page.getByText('3D Welt W/S followability', { exact: true }).first()).toBeVisible()
  await page.locator('[data-stage="mesh"]').click()
  await expect(page.getByText('Bend radius', { exact: false }).first()).toBeVisible()
  await expect(page.locator('[data-stage="motion"]')).toHaveCount(0)
  const revision = await (await page.request.get('/api/revisions/' + (await currentSetupId(page)))).json()
  expect(revision.setup.analysis.template).toBe('static_welt_followability')
  expect(revision.setup.extrusion).toMatchObject({ length: 100, radius: 50, tangent_angle: 40, axial_size: 1 })
  expect(revision.setup.mesh.size).toBe(1)
  const diagram = page.getByTestId('welt-path-diagram')
  const guide = page.getByTestId('welt-plan-guide')
  const angle = page.getByRole('spinbutton', { name: /Final tangent angle/ })
  const radius = page.getByRole('spinbutton', { name: /Bend radius/ })
  const change = async (input: typeof angle, value: string) => { await input.fill(value); await input.press('Tab') }
  await expect(diagram).toBeVisible()
  const initialTip = (await guide.getAttribute('data-tip'))!.split(',').map(Number)
  expect(initialTip[0]).toBeCloseTo(61.040069, 5)
  await expect(guide).toHaveAttribute('data-direction', 'right')
  await change(angle, '90')
  await expect(guide).toHaveAttribute('data-tip', '0,100')
  await expect(diagram).toContainText('Straight guide')
  await change(angle, '40')
  await change(radius, '150')
  await expect(page.getByText(/This bend needs at least/)).toBeVisible()
  await expect(diagram).toHaveCount(0)
})

test('Welt partitions and assigns on XY before sweeping with separate mesh sizes', async ({ page, request }) => {
  await registerTestMaterials(request)
  const model = await (await request.post('/api/projects', { data: { name: 'Split Welt', simulation: 'welt_followability' } })).json()
  await page.goto('/#workspace/' + model.id)
  const pairs: (string | number)[] = [0, 'SECTION', 2, 'HEADER', 9, '$INSUNITS', 70, 4, 0, 'ENDSEC', 0, 'SECTION', 2, 'ENTITIES']
  const ring = [[-3, 0], [3, 0], [3, 2], [-3, 2]]
  for (const [index, [x, y]] of ring.entries()) {
    const [ex, ey] = ring[(index + 1) % ring.length]
    pairs.push(0, 'LINE', 8, 'SEAL', 10, x, 20, y, 11, ex, 21, ey)
  }
  pairs.push(0, 'ENDSEC', 0, 'EOF')
  await page.locator('input[type=file]').setInputFiles({
    name: 'section.dxf', mimeType: 'application/dxf', buffer: Buffer.from(pairs.join('\n') + '\n'),
  })
  await expect(page.locator('.workspace')).toHaveAttribute('data-save-number', '2', { timeout: 60000 })
  const stage = (name: string) => page.locator('[data-stage="' + name + '"]').click()
  await stage('components')
  const viewport = page.getByTestId('vtk-viewport')
  await expect(viewport).toHaveAttribute('data-dimension', '2D')
  await page.locator('.region-list button').first().click()
  await page.getByRole('button', { name: /Precision entry/ }).click()
  for (const [label, value] of [['start X', '-4'], ['end X', '4'], ['start Y', '1'], ['end Y', '1']]) {
    const input = page.getByLabel('Cut ' + label + ' (mm)')
    await input.fill(value)
    await input.press('Tab')
  }
  await page.getByRole('button', { name: 'Add guide from coordinates' }).click()
  await expect(page.getByTestId('partition-plan')).toContainText('2 regions')
  await page.getByRole('button', { name: 'Apply partition' }).click()
  await expect(page.locator('.region-list button')).toHaveCount(2)
  for (const [index, material] of ['QA Dense EPDM', 'QA Cellular EPDM'].entries()) {
    await stage('components')
    await page.locator('.region-list button').nth(index).click()
    await page.getByTestId('assign-material').click()
    await expect(viewport).toHaveAttribute('data-dimension', '2D')
    await page.getByLabel('Assign from the material library').selectOption({ label: material })
    await saveRevision(page)
  }
  await stage('mesh')
  await openSetupTab(page, 'mesh')
  await page.getByRole('button', { name: '2D', exact: true }).click()
  await expect(viewport).toHaveAttribute('data-dimension', '2D')
  const axialControl = page.getByRole('combobox', { name: 'Lengthwise mesh control' })
  await expect(page.getByLabel(/Profile mesh size/)).toHaveValue('1')
  await expect(page.getByLabel(/Lengthwise mesh size/)).toHaveValue('1')
  await axialControl.selectOption('count')
  await expect(page.getByRole('spinbutton', { name: 'Longitudinal subdivisions' })).toBeVisible()
  await axialControl.selectOption('size')
  await page.getByRole('combobox', { name: 'Local edge' }).selectOption({ index: 1 })
  for (const [name, value] of [['Profile mesh size', '0.6'], ['Lengthwise mesh size', '2.8'], ['Edge size (mm)', '0.4']]) {
    const input = page.getByLabel(name, { exact: false })
    await input.fill(value)
    await input.press('Tab')
  }
  await saveRevision(page)
  const head: Revision = await (await request.get('/api/revisions/' + (await currentSetupId(page)))).json()
  expect(head.setup.dimension).toBe('3D')
  expect(head.setup.mesh.size).toBe(0.6)
  expect(Object.values(head.setup.mesh.local)).toContain(0.4)
  expect(head.setup.extrusion.axial_size).toBe(2.8)
  expect(new Set(head.setup.faces.map(f => f.material)).size).toBe(2)
  await page.getByRole('button', { name: 'Generate mesh', exact: true }).click()
  await expect(viewport).toHaveAttribute('data-dimension', '3D')
  await expect(page.getByTestId('mesh-status')).toContainText('Mesh ready', { timeout: 60000 })
  // The mesh check always draws its lines; only a result may leave them out.
  await expect(viewport).toHaveAttribute('data-mirrored', 'off')
  expect(await viewport.locator('.seal-vtk-host').getAttribute('data-dense-edges')).toBeNull()
})

test('the bend direction is chosen, drawn and saved, and an older angle keeps its side', async ({ page, request }) => {
  const made: Revision = await (
    await request.post('/api/projects', { data: { name: 'Bend sides', simulation: 'welt_followability' } })
  ).json()
  // Before the direction existed, an angle above 90 degrees meant a bend to -X.
  made.setup.extrusion.tangent_angle = 140
  const old = await request.put('/api/projects/' + made.project, { data: { base: made.id, setup: made.setup } })
  expect(old.ok(), await old.text()).toBeTruthy()
  await page.goto('/#workspace/' + made.project)
  await page.locator('[data-stage="mesh"]').click()
  const guide = page.getByTestId('welt-plan-guide')
  const choice = page.getByTestId('bend-direction')
  const angle = page.getByRole('spinbutton', { name: /Final tangent angle/ })
  await expect(choice.locator('[aria-pressed="true"]')).toHaveText('Left (−X)')
  await expect(angle).toHaveValue('40')
  const tip = async () => (await guide.getAttribute('data-tip'))!.split(',').map(Number)
  const bent = async () => {
    const id = await currentSetupId(page)
    return ((await (await request.get('/api/revisions/' + id)).json()) as Revision).setup.extrusion
  }
  for (const [side, axis, title, end] of [
    ['right', '+X', 'Bend seen from above', [61.040069, 74.534083]],
    ['left', '−X', 'Bend seen from above', [-61.040069, 74.534083]],
    ['up', '+Y', 'Bend seen from the side', [74.534083, 61.040069]],
    ['down', '−Y', 'Bend seen from the side', [74.534083, -61.040069]],
  ] as const) {
    await choice.locator(`[data-direction="${side}"]`).click()
    await expect(guide).toHaveAttribute('data-direction', side)
    await expect(choice.locator('[aria-pressed="true"]')).toHaveAttribute('data-direction', side)
    await expect(page.getByRole('spinbutton', { name: 'Final tangent angle from ' + axis })).toHaveValue('40')
    await expect(page.getByTestId('welt-path-diagram')).toContainText(title)
    await expect(page.getByTestId('welt-path-diagram').locator('svg[role=img]')).toContainText('θ 50°')
    const at = await tip()
    for (const [i, value] of end.entries()) expect(at[i]).toBeCloseTo(value, 4)
    await saveRevision(page)
    expect(await bent()).toMatchObject({ bend_direction: side, tangent_angle: 40 })
  }
})

for (const [side, words] of [['up', 'Bends 60° to the side Up (+Y)'], ['left', 'Bends 60° to the side Left (−X)']] as const) {
  test('a result bent ' + side + ' shows its direction, its angle and the height along the bend', async ({ page, request }) => {
    await openBentResult(page, request, side)
    await expect(page.getByTestId('welt-bend')).toContainText(words)
    await expect(page.locator('[data-angle-mark]').first()).toHaveAttribute('data-angle-mark', 'θ 60°')
    await expect(page.getByTestId('playback')).toContainText('1 / 3')
    await page.getByTestId('playback').locator('input[type=range]').focus()
    await page.keyboard.press('End')
    await expect(page.getByTestId('playback')).toContainText('3 / 3')
    // Every section lost a tenth of its height, whichever way the seal turned.
    const heights = () => page.locator('[data-testid=welt-result] .js-plotly-plot').evaluate(
      (plot) => (plot as unknown as { data: { y: number[] }[] }).data[0].y.map(Number))
    await expect.poll(async () => Math.max(...(await heights()))).toBeLessThan(-0.3)
    const last = await heights()
    expect(Math.max(...last) - Math.min(...last)).toBeLessThan(1e-3)
  })
}

test('a finished bend is shown as one whole unit and the mirrored half can be switched off', async ({ page, request }) => {
  await openBentResult(page, request, 'up')
  const view = page.getByTestId('vtk-viewport')
  const host = view.locator('.seal-vtk-host')
  const mirror = page.getByTestId('mirror-half')
  await expect(mirror).toBeInViewport()
  await expect(mirror).toBeChecked()
  await expect(view).toHaveAttribute('data-mirrored', 'on')
  await expect(view).toContainText('mirrored at Z = 0')
  await expect(host).toHaveAttribute('data-mirrored-actors', (await host.getAttribute('data-actors'))!)
  await expect(page.getByTestId('mirror-apart')).toHaveCount(0)

  // The first view holds both ends of the unit: the bent end lies 60 mm along.
  const at = async (point: number[]) => {
    const { origin, ax, ay, az } = JSON.parse((await host.getAttribute('data-projection'))!)
    return [0, 1].map(k => origin[k] + ax[k] * point[0] + ay[k] * point[1] + az[k] * point[2])
  }
  const inside = async (point: number[]) => {
    const box = (await host.boundingBox())!
    const [x, y] = await at(point)
    return x > 0 && y > 0 && x < box.width && y < box.height
  }
  expect(await inside([0, 0, -60])).toBe(true)
  expect(await inside([0, 0, 60])).toBe(true)

  // Both ends are really painted, and the end of the copy only while it is on.
  await page.getByLabel('Field', { exact: true }).selectOption('Umag')
  await page.getByLabel('Probe mode').selectOption('node')
  const painted = async (z: number) => {
    // Read again each time: a notice that arrives later moves the picture down.
    const box = (await host.boundingBox())!
    const [x, y] = await at([0, 2, z])
    const shot = await page.screenshot({ clip: { x: box.x + x - 6, y: box.y + y - 6, width: 12, height: 12 } })
    return page.evaluate(async (data) => {
      const image = await createImageBitmap(await (await fetch('data:image/png;base64,' + data)).blob())
      const canvas = new OffscreenCanvas(image.width, image.height)
      const context = canvas.getContext('2d')!
      context.drawImage(image, 0, 0)
      const pixels = context.getImageData(0, 0, image.width, image.height).data
      let coloured = 0
      for (let i = 0; i < pixels.length; i += 4)
        if (Math.max(pixels[i], pixels[i + 1], pixels[i + 2]) - Math.min(pixels[i], pixels[i + 1], pixels[i + 2]) > 60) coloured++
      return coloured / (pixels.length / 4)
    }, shot.toString('base64'))
  }
  await expect.poll(() => painted(-55)).toBeGreaterThan(0.3)
  await expect.poll(() => painted(55)).toBeGreaterThan(0.3)

  // A pick on the copy names the node it was copied from.
  const [x, y] = await at([0, 0, 60])
  await host.click({ position: { x, y } })
  await expect(page.getByText(/WS-1 · node \d+ \(picked on the mirrored half; values are from the simulated half\) · \|U\|/)).toBeVisible()

  // Switching keeps a view the user has moved, and brings nothing else along.
  await host.hover()
  await page.mouse.wheel(0, 60)
  const camera = await host.getAttribute('data-camera')
  await mirror.uncheck()
  await expect(view).toHaveAttribute('data-mirrored', 'off')
  await expect(host).toHaveAttribute('data-mirrored-actors', '0')
  expect(await host.getAttribute('data-camera')).toBe(camera)
  await expect.poll(() => painted(55)).toBe(0)
  await expect.poll(() => painted(-55)).toBeGreaterThan(0.3)
  await expect(page.getByText(/picked on the mirrored half/)).toHaveCount(0)
  await mirror.check()
  await expect.poll(() => painted(55)).toBeGreaterThan(0.3)
  expect(await host.getAttribute('data-camera')).toBe(camera)

  // Mesh lines step back when they would hide the colours.
  const hint = page.getByText('Zoom in to see the mesh edges')
  await page.getByRole('button', { name: 'Fit and reset view' }).click()
  for (let i = 0; i < 3; i++) await page.getByRole('button', { name: 'Zoom in' }).click()
  await expect(host).toHaveAttribute('data-dense-edges', 'false')
  await expect(hint).toHaveCount(0)
  for (let i = 0; i < 6; i++) await page.getByRole('button', { name: 'Zoom out' }).click()
  await expect(host).toHaveAttribute('data-dense-edges', 'true')
  await expect(hint).toBeVisible()
})

test('an OTR result has the mirrored half too, a clip result has no such switch', async ({ page, request }) => {
  let kind = 'otr'
  await page.route(/results\.json/, async route => {
    const response = await route.fetch()
    const { welt, ...index } = await response.json()
    const otr = { target: welt.target, length: 60, guide_length: 60, radius: 30, tangent_angle: 30, base_tilt: 0 }
    await route.fulfill({ response, json: { ...index, ...(kind === 'otr' ? { otr } : { clip: { friction: 0.7, clips: [] } }) } })
  })
  await openBentResult(page, request, 'up', 'otr-result')
  const view = page.getByTestId('vtk-viewport')
  await expect(page.getByTestId('mirror-half')).toBeChecked()
  await expect(view).toHaveAttribute('data-mirrored', 'on')
  kind = 'clip'
  await page.reload()
  await expect(page.getByTestId('clip-result')).toBeVisible()
  await expect(view).toHaveAttribute('data-mirrored', 'off')
  await expect(page.getByTestId('mirror-half')).toHaveCount(0)
})

for (const lang of ['en', 'ja'])
  test('the choices above a result stay readable in the smallest window (' + lang + ')', async ({ page, request }) => {
    await page.addInitScript(value => localStorage.setItem('abaqus-qol.language', value), lang)
    await openBentResult(page, request, 'up')
    const title = page.locator('.mirror-title')
    const widths = () => title.locator('select').evaluateAll(items => items.map(item => item.clientWidth))
    const natural = await widths()
    for (const sidebar of ['collapsed', 'expanded'])
      for (const [width, height] of [[800, 560], [1178, 660]]) {
        await page.setViewportSize({ width, height })
        await page.evaluate(value => localStorage.setItem('abaqus-qol.sidebar', value), sidebar)
        await page.reload()
        await expect(page.getByTestId('welt-bend')).toBeVisible()
        expect(await widths(), `${sidebar} ${width}`).toEqual(natural)
        // Every choice lies inside the header, and the header ends above the picture.
        expect(await title.evaluate(node => {
          const outer = node.getBoundingClientRect()
          return [...node.children].every(child => {
            const inner = child.getBoundingClientRect()
            return inner.left >= outer.left && inner.right <= outer.right && inner.top >= outer.top && inner.bottom <= outer.bottom
          }) && node.nextElementSibling!.getBoundingClientRect().top >= outer.bottom - 0.5
        }), `${sidebar} ${width}`).toBe(true)
      }
  })

test('a run solved without the symmetry plane is mirrored only on request, with a note', async ({ page, request }) => {
  await page.route(/results\.json/, async route => {
    const response = await route.fetch()
    const index = await response.json()
    delete index.sets.xy_symmetry
    await route.fulfill({ response, json: index })
  })
  await openBentResult(page, request, 'left')
  const view = page.getByTestId('vtk-viewport')
  await expect(page.getByTestId('mirror-half')).not.toBeChecked()
  await expect(view).toHaveAttribute('data-mirrored', 'off')
  await page.getByTestId('mirror-half').check()
  await expect(view).toHaveAttribute('data-mirrored', 'on')
  await expect(page.getByTestId('mirror-apart')).toContainText('may not join')
})
