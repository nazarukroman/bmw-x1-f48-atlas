import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';

const origin = process.env.ATLAS_URL || 'http://127.0.0.1:4184';
const out = resolve('blender/podium/review');
await mkdir(out, { recursive: true });
let browser;
let browserVersion;
let graphics;
const rows = [];
try {
  const backend = 'webgpu';
  {
    for (const mode of ['corner', 'exterior', 'exhaust', 'cabin', 'cargo', 'engine', 'underfloor', 'tyre']) {
      browser = await chromium.launch({
        channel: 'chrome',
        headless: true,
        args: ['--disable-background-timer-throttling', '--disable-renderer-backgrounding'],
      });
      browserVersion = browser.version();
      if (!graphics) {
        const client = await browser.newBrowserCDPSession();
        const system = await client.send('SystemInfo.getInfo');
        graphics = {
          renderer: system.gpu.auxAttributes.glRenderer,
          webgpu: system.gpu.featureStatus.webgpu,
          webgl2: system.gpu.featureStatus.webgl2,
        };
        await client.detach();
      }
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
      const page = await ctx.newPage();
      const errors = [];
      page.on('pageerror', (e) => errors.push(e.message));
      page.on('console', (msg) => {
        if (msg.type() === 'error') errors.push(msg.text());
      });
      const cdp = await ctx.newCDPSession(page);
      await cdp.send('Network.enable');
      await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      await page.addInitScript(() => {
        document.addEventListener('DOMContentLoaded', () => {
          const watch = new MutationObserver(() => {
            if (!document.querySelector('.study-view')?.dataset.ready) return;
            requestAnimationFrame(() => performance.mark('study-ready-observed'));
            watch.disconnect();
          });
          watch.observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ['data-ready'] });
        });
      });
      await page.goto(origin + '/?study=' + mode + '&backend=' + backend);
      const view = page.locator('.study-view[data-ready="' + mode + '"]');
      await view.waitFor({ timeout: 40000 });
      const actual = await view.getAttribute('data-backend');
      assert.equal(actual, backend);
      const shot = async () =>
        createHash('sha256')
          .update(await view.screenshot())
          .digest('hex');
      if (mode === 'corner') {
        const initial = await shot();
        await page.getByLabel('Свет', { exact: true }).selectOption('raking');
        assert.notEqual(await shot(), initial);
        await page.getByLabel('Свет', { exact: true }).selectOption('soft');
        await page.locator('canvas').focus();
        await page.keyboard.press('ArrowLeft');
        assert.notEqual(await shot(), initial);
        await page.getByRole('button', { name: 'Вернуть ракурс' }).click();
      }
      if (mode === 'exhaust') {
        await page.getByRole('button', { name: 'Правая труба' }).click();
        const closed = await shot();
        if (backend === 'webgpu') await view.screenshot({ path: out + '/valve-closed.png' });
        await page.getByRole('button', { name: 'Открыть заслонку' }).click();
        assert.ok(Number(await view.getAttribute('data-valve')) < -1.4);
        assert.notEqual(await shot(), closed);
        if (backend === 'webgpu') await view.screenshot({ path: out + '/valve-open.png' });
        await page.getByRole('button', { name: 'Закрыть заслонку' }).click();
        await page.getByRole('button', { name: 'Правая труба' }).click();
      }
      if (mode === 'corner' || mode === 'exterior')
        await page.screenshot({ path: out + '/' + backend + '-' + mode + '.png' });
      const metrics = await page.evaluate(async () => {
        const host = document.querySelector('.study-view');
        const canvas = host.querySelector('canvas');
        const times = [];
        const calls = [];
        await new Promise((resolve) => {
          function onFrame(e) {
            times.push(e.detail);
            calls.push(Number(host.dataset.calls));
            if (times.length === 65) {
              host.removeEventListener('study-frame', onFrame);
              resolve();
              return;
            }
            canvas.dispatchEvent(
              new KeyboardEvent('keydown', { key: times.length % 16 < 8 ? 'ArrowRight' : 'ArrowLeft', bubbles: true }),
            );
          }
          host.addEventListener('study-frame', onFrame);
          canvas.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
        });
        const intervals = times
          .slice(6)
          .map((t, i) => t - times[i + 5])
          .sort((a, b) => a - b);
        const files = performance.getEntriesByType('resource').filter((e) => e.name.startsWith(location.origin));
        const nav = performance.getEntriesByType('navigation')[0];
        return {
          coldMs: +performance.getEntriesByName('study-ready-observed')[0].startTime.toFixed(1),
          medianFrameMs: +intervals[Math.floor(intervals.length / 2)].toFixed(2),
          p95FrameMs: +intervals[Math.floor(intervals.length * 0.95)].toFixed(2),
          drawCalls: Math.max(...calls.slice(5)),
          triangles: Number(host.dataset.triangles),
          requests: files.length + 1,
          transferBytes: nav.transferSize + files.reduce((n, f) => n + f.transferSize, 0),
          modelBytes: files.filter((f) => f.name.endsWith('.glb')).reduce((n, f) => n + f.encodedBodySize, 0),
        };
      });
      assert.equal(errors.length, 0, errors.join('\n'));
      rows.push({ backend, mode, ...metrics });
      console.log(backend, mode, metrics.coldMs, metrics.drawCalls);
      if (mode === 'corner') {
        await page.getByLabel('Узел', { exact: true }).selectOption('engine');
        await page.locator('[data-ready=engine]').waitFor();
      }
      if (mode === 'corner') {
        await page.getByRole('button', { name: 'Сравнить с фото' }).click();
        assert.ok(
          await page
            .locator('dialog[open] img')
            .first()
            .evaluate(async (im) => {
              await im.decode();
              return im.naturalWidth > 600;
            }),
        );
        await page.getByRole('button', { name: 'Закрыть', exact: true }).click();
      }
      await ctx.close();
      await browser.close();
      browser = undefined;
    }
  }
} finally {
  await writeFile(
    out + '/desktop.json',
    JSON.stringify({ browser: browserVersion, graphics, viewport: [1280, 800], rows }, null, 2),
  );
  await browser?.close();
}
