import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { testExhibit } from './exhibit-browser.mjs';

const directory = join(dirname(fileURLToPath(import.meta.url)), 'screenshots');
await mkdir(directory, { recursive: true });
const address = process.env.ATLAS_URL || 'http://127.0.0.1:4178';
const legacyAddress = new URL('#mode=assembly', address).href;
const expectedRenderer = process.env.ATLAS_RENDERER || 'webgpu';
const browser = await chromium.launch({
  channel: process.env.ATLAS_BROWSER || 'chrome',
  headless: true,
  args: ['--enable-unsafe-webgpu', '--enable-webgl', '--enable-unsafe-swiftshader'],
});
const errors = [];
const externalRequests = [];
const page = await browser.newPage({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 1,
  reducedMotion: 'reduce',
});
page.on('pageerror', (error) => errors.push(error.message));
page.on('console', (msg) => {
  if (msg.type() === 'error') errors.push(msg.text());
});
page.on('request', (request) => {
  if (/^https?:/.test(request.url()) && new URL(request.url()).origin !== new URL(address).origin)
    externalRequests.push(request.url());
});
const press = (id) => page.locator(`[data-action="${id}"]:visible`).first().click();
const mode = (id) => page.locator(`[data-mode="${id}"]`).click();
const capture = async (name) => {
  await page.locator('#scene[data-ready=true] canvas').waitFor();
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await page.screenshot({ path: join(directory, name + '.png'), animations: 'disabled' });
};
async function setRange(name, value) {
  await page.locator(`[data-range="${name}"]`).fill(String(value));
}
try {
  await page.goto(legacyAddress);
  await page.locator('#scene[data-ready=true] canvas').waitFor({ timeout: 60000 });
  assert.equal(await page.locator('#scene').getAttribute('data-renderer'), expectedRenderer);
  assert.deepEqual(
    await page.locator('[data-mode]').evaluateAll((buttons) => buttons.map((button) => button.dataset.mode)),
    ['vehicle', 'assembly', 'simulation'],
  );
  await page.evaluate(() => document.fonts.ready);
  const canvasAtStart = await page.locator('#scene canvas').elementHandle();
  assert.ok(canvasAtStart);
  await capture('01-construction');
  await page.locator('[data-view="assembled"]').click();
  await page.locator('[data-view="transparent"]').click();
  await setRange('explode', 75);
  assert.equal(await page.locator('[data-output=explode]').innerText(), '75%');
  assert.equal(await page.locator('[data-range=explode]').evaluate((input) => input === document.activeElement), true);
  await setRange('explode', 0);
  await page.locator('[data-view=cutaway]').click();
  const rearGroup = page.locator('[data-fold=rear]');
  await rearGroup.focus();
  await page.keyboard.press('Enter');
  assert.equal(await rearGroup.getAttribute('aria-expanded'), 'false');
  assert.equal(await rearGroup.evaluate((button) => button === document.activeElement), true);
  await page.keyboard.press('Enter');
  const search = page.locator('#part-search');
  await search.fill('33108663457');
  assert.equal(await search.evaluate((input) => input === document.activeElement), true);
  await page.locator('#tree-content [data-part=pump]').click();
  assert.match(await page.locator('#inspector').innerText(), /33108663457/);
  await press('isolate');
  assert.match(await page.locator('#view-caption').innerText(), /Изолирован/);
  await press('show-all');
  await press('hide-part');
  await press('show-all');
  await press('related');
  await press('zoom-in');
  await press('reset-view');
  await page.locator('#scene canvas').focus();
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('Home');
  await mode('vehicle');
  await press('play');
  await page.waitForTimeout(500);
  await press('play');
  await capture('02-transmission');
  await mode('simulation');
  assert.equal(
    await page.locator('#scene canvas').evaluate((canvas, initial) => canvas === initial, canvasAtStart),
    true,
  );
  await canvasAtStart.dispose();
  const scenarioIds = await page
    .locator('[data-scenario]')
    .evaluateAll((buttons) => buttons.map((b) => b.dataset.scenario));
  assert.equal(scenarioIds.length, 10);
  for (const id of scenarioIds) {
    const selector = page.locator(`[data-scenario="${id}"]`);
    await selector.click();
    assert.equal(
      await page.locator('#inspector .item-name').innerText(),
      await selector.locator('span:last-child').innerText(),
    );
    await press('step');
  }
  await page.locator('[data-scenario="front-slip"]').click();
  await press('sim-settings');
  await setRange('throttle', 85);
  await page.locator('[data-check=manual]').check();
  await setRange('manual', 80);
  await press('close-dialog');
  await press('step');
  await press('play');
  await page.waitForTimeout(900);
  await press('play');
  assert.notEqual(await page.locator('[data-val=pressure]').innerText(), 'Нет');
  await capture('03-simulation');
  await press('vehicle-info');
  assert.match(await page.locator('dialog').innerText(), /11DG · ECE/);
  await press('close-dialog');
  await press('sources');
  const [research] = await Promise.all([page.waitForEvent('download'), page.locator('dialog a[download]').click()]);
  const downloadedResearch = await readFile(await research.path(), 'utf8');
  assert.match(downloadedResearch, /33108841514/);
  assert.ok((await page.locator('dialog a').count()) >= 6);
  await press('close-dialog');
  await mode('assembly');
  await setRange('explode', 65);
  await capture('08-exploded');
  await page.locator('#part-search').fill('фрикционный диск');
  await page.locator('#tree-content [data-part=friction-disc]').click();
  await press('isolate');
  await capture('09-friction-disc');
  await mode('assembly');
  await page.setViewportSize({ width: 820, height: 1180 });
  await capture('06-tablet');
  await press('outline');
  await page.locator('#outline [data-part=pinion]').click();
  assert.equal(await page.locator('.drawer-open').count(), 0);
  await page.setViewportSize({ width: 390, height: 844 });
  await mode('assembly');
  assert.equal(await page.locator('.mobile-tools [data-action=outline]:visible').count(), 1);
  assert.equal(await page.locator('.mobile-tools [data-action=inspector]:visible').count(), 1);
  await capture('07-mobile');
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.reload();
  await page.locator('#scene[data-ready=true]').waitFor();
  assert.match(page.url(), /mode=assembly/);
  await page.setViewportSize({ width: 1280, height: 820 });
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  const label = page.locator('#scene svg text').filter({ hasText: 'Пакет фрикционов' }).first();
  await label.click();
  assert.match(await page.locator('#inspector .item-name').innerText(), /пакет/i);
  await mode('assembly');
  const canvas = await page.locator('#scene canvas').boundingBox();
  assert.ok(canvas);
  const x = canvas.x + canvas.width * 0.54,
    y = canvas.y + canvas.height * 0.52;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 70, y + 10, { steps: 9 });
  await page.mouse.up();
  assert.equal(new URLSearchParams(new URL(page.url()).hash.slice(1)).get('part'), 'assembly');
  await press('reset-view');
  assert.deepEqual(errors, []);
  assert.deepEqual(externalRequests, []);
  const fallback = await browser.newPage({ reducedMotion: 'reduce' });
  await fallback.addInitScript(() => {
    Object.defineProperty(Navigator.prototype, 'gpu', { get: () => undefined });
  });
  await fallback.goto(legacyAddress);
  await fallback.locator('#scene[data-renderer=webgl2][data-ready=true]').waitFor();
  await fallback.locator('[data-mode=vehicle]').click();
  assert.match(await fallback.locator('#inspector').innerText(), /двигател/i);
  await fallback.close();
  const textOnly = await browser.newPage({ reducedMotion: 'reduce' });
  await textOnly.addInitScript(() => {
    Object.defineProperty(Navigator.prototype, 'gpu', { get: () => undefined });
    const oldContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...args) {
      return type === 'webgl2' || type === 'webgl' ? null : oldContext.call(this, type, ...args);
    };
  });
  await textOnly.goto(legacyAddress);
  await textOnly.locator('#scene[data-ready=unavailable]').waitFor();
  await textOnly.locator('[data-mode=vehicle]').click();
  assert.match(await textOnly.locator('#inspector').innerText(), /двигател/i);
  await textOnly.close();
  await testExhibit(browser, address, directory, expectedRenderer);
  console.log(`Проверены три раздела атласа (${expectedRenderer}), резервный WebGL 2 и режим без 3D.`);
} finally {
  await browser.close();
}
