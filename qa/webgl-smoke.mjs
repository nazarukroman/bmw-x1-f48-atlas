import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const browser = await chromium.launch({
  channel: 'chrome',
  args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'],
});
try {
  const page = await browser.newPage({ viewport: { width: 720, height: 450 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  await page.addInitScript(() => {
    Object.defineProperty(Navigator.prototype, 'gpu', { get: () => undefined });
  });
  await page.goto(process.env.ATLAS_URL ?? 'http://127.0.0.1:4198/');
  const scene = page.locator('#exhibit-scene[data-ready]');
  await scene.waitFor();
  assert.equal(await scene.getAttribute('data-ready'), 'true');
  assert.equal(await scene.getAttribute('data-renderer'), 'webgl2');
  assert.equal(await scene.getAttribute('data-environment'), 'garage');
  const canvas = scene.locator('canvas');
  assert.ok(await canvas.evaluate((el) => el.getContext('webgl2') instanceof WebGL2RenderingContext));
  await page.locator('.exhibit-cover').waitFor({ state: 'hidden' });
  const initial = await canvas.screenshot();
  await canvas.press('ArrowRight');
  await canvas.blur();
  assert.ok(!initial.equals(await canvas.screenshot()), 'The rendered frame should change after rotation');
  assert.deepEqual(errors, []);
  console.log('WebGL 2 fallback rendered the garage and responded to rotation.');
} finally {
  await browser.close();
}
