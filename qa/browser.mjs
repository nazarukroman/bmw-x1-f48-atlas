import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const directory = join(dirname(fileURLToPath(import.meta.url)), 'screenshots');
await mkdir(directory, { recursive: true });
const address = process.env.ATLAS_URL || 'http://127.0.0.1:4178';
const browser = await chromium.launch({
  channel: process.env.ATLAS_BROWSER || 'chrome',
  headless: true,
  args: ['--enable-webgl', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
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
  await page.goto(address);
  await page.locator('#scene[data-ready=true] canvas').waitFor({ timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await capture('01-construction');
  await page.locator('[data-view="assembled"]').click();
  await page.locator('[data-view="transparent"]').click();
  await setRange('explode', 75);
  assert.equal(await page.locator('[data-output=explode]').innerText(), '75%');
  await setRange('explode', 0);
  await page.locator('[data-view=cutaway]').click();
  await page.locator('#part-search').fill('33108663457');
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
  await mode('faults');
  const faultIds = await page.locator('[data-fault]').evaluateAll((buttons) => buttons.map((b) => b.dataset.fault));
  assert.equal(faultIds.length, 13);
  for (const id of faultIds) {
    await page.locator(`[data-fault="${id}"]`).click();
    await page.locator('[data-damage=no]').click();
    const healthy = await page.locator('#inspector .info-section p').first().innerText();
    await page.locator('[data-damage=yes]').click();
    assert.notEqual(await page.locator('#inspector .info-section p').first().innerText(), healthy);
  }
  await page.locator('[data-fault="chipped-tooth"]').click();
  await page.locator('[data-damage=no]').click();
  assert.match(await page.locator('#inspector').innerText(), /Исправный узел/);
  await page.locator('[data-damage=yes]').click();
  await press('step');
  await capture('04-faults');
  await page.locator('[data-fault="shaft-vibration"]').click();
  assert.match(await page.locator('#view-caption').innerText(), /трансмиссии/);
  await mode('diagnostics');
  await page.locator('[data-answer=sound]').selectOption('whistle');
  await page.locator('[data-answer=gas]').selectOption('yes');
  await page.locator('[data-answer=rpm]').selectOption('yes');
  assert.match(await page.locator('.candidate-name').first().innerText(), /Двигатель/i);
  await capture('05-diagnostics');
  await press('clear-answers');
  assert.equal(await page.locator('.candidate-name').count(), 0);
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
    const oldContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...args) {
      return type === 'webgl2' || type === 'webgl' ? null : oldContext.call(this, type, ...args);
    };
  });
  await fallback.goto(address);
  await fallback.locator('#scene[data-ready=unavailable]').waitFor();
  await fallback.locator('[data-mode=diagnostics]').click();
  await fallback.locator('[data-answer=rpm]').selectOption('yes');
  assert.match(await fallback.locator('#inspector').innerText(), /двигател/i);
  await fallback.close();
  console.log(
    'Проверены пять разделов, поиск, видимость, камера, шаг, давление, диагностика, планшет и телефон. Внешних запросов и ошибок браузера нет.',
  );
} finally {
  await browser.close();
}
