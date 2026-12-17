import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright';

const root = process.env.ATLAS_URL ?? 'http://127.0.0.1:4198';
const out = 'blender/podium/review';
const routes = [
  ['corner', '/?study=corner&backend=webgl2', '.study-view[data-ready=corner]', '.study-view .study-poster'],
  ['podium', '/', '#exhibit-scene[data-ready=true]', '.exhibit-poster'],
  ['drivetrain', '/#mode=assembly', '#scene[data-ready=true]', '.atlas-poster'],
  ['front', '/?study=exterior&view=front', '.study-view[data-ready=exterior]', '.study-view .study-poster'],
  ['front-seat', '/?study=cabin&view=front-seat', '.study-view[data-ready=cabin]', '.study-view .study-poster'],
  ['rear-seat', '/?study=cabin&view=rear-seat', '.study-view[data-ready=cabin]', '.study-view .study-poster'],
  ['rear', '/?study=exterior&view=rear', '.study-view[data-ready=exterior]', '.study-view .study-poster'],
  ['underfloor', '/?study=underfloor', '.study-view[data-ready=underfloor]', '.study-view .study-poster'],
  ['underside', '/?study=exterior&view=underside', '.study-view[data-ready=exterior]', '.study-view .study-poster'],
  ['tyre', '/?study=tyre', '.study-view[data-ready=tyre]', '.study-view .study-poster'],
  ['tread', '/?study=tyre&view=tread', '.study-view[data-ready=tyre]', '.study-view .study-poster'],
  ['sidewall', '/?study=tyre&view=sidewall', '.study-view[data-ready=tyre]', '.study-view .study-poster'],
];
const tyreViews = [
  ['tread', 'Протектор'],
  ['sidewall', 'Боковина'],
];
const axleViews = [
  ['front-axle', 'Передняя ось'],
  ['rear-axle', 'Задняя ось'],
];
const browser = await chromium.launch({ channel: 'chrome', headless: true });
const observations = [];
await mkdir(out, { recursive: true });

function monitor(scenario) {
  window.contextRequests = [];
  for (const canvas of [HTMLCanvasElement, globalThis.OffscreenCanvas].filter(Boolean)) {
    const get = canvas.prototype.getContext;
    canvas.prototype.getContext = function (kind, ...args) {
      window.contextRequests.push(kind);
      if (scenario === 'context-null' && kind === 'webgpu') return null;
      return get.call(this, kind, ...args);
    };
  }
  if (scenario === 'missing') Object.defineProperty(Navigator.prototype, 'gpu', { get: () => undefined });
  if (scenario === 'adapter-null') GPU.prototype.requestAdapter = async () => null;
  if (scenario === 'device-rejected')
    GPUAdapter.prototype.requestDevice = async () => {
      throw new Error('Test device rejection');
    };
  if (scenario === 'lost' || scenario === 'lost-at-init') {
    const request = GPUAdapter.prototype.requestDevice;
    GPUAdapter.prototype.requestDevice = async function (...args) {
      const device = await request.apply(this, args);
      const actual = device.lost;
      const injected = new Promise((resolve) => {
        window.loseDevice = () => resolve({ reason: 'unknown', message: 'Test device loss' });
        if (scenario === 'lost-at-init') window.loseDevice();
      });
      Object.defineProperty(device, 'lost', { value: Promise.race([actual, injected]) });
      return device;
    };
  }
}

async function audit(page, route, scenario) {
  const requests = await page.evaluate(() => window.contextRequests);
  const webgl = requests.filter((type) => /webgl/i.test(type));
  assert.deepEqual(webgl, [], route + ' ' + scenario);
  observations.push({ route, scenario, contexts: [...new Set(requests)], webglRequests: webgl.length });
}

async function switchToExteriorDuringRedraw(page) {
  const load = Promise.withResolvers();
  await page.route(
    '**/exterior*.glb',
    async (route) => {
      await load.promise;
      await route.continue();
    },
    { times: 1 },
  );
  try {
    await page.evaluate(async () => {
      const light = document.querySelector('select[aria-label="Свет"]');
      const part = document.querySelector('select[aria-label="Узел"]');
      light.value = 'daylight';
      light.dispatchEvent(new Event('change', { bubbles: true }));
      part.value = 'exterior';
      part.dispatchEvent(new Event('change', { bubbles: true }));
      await new Promise(requestAnimationFrame);
    });
    assert.equal(await page.locator('.study-view').getAttribute('data-ready'), null);
    assert.equal(await page.locator('.study-view canvas').isVisible(), false);
  } finally {
    load.resolve();
  }
}

async function usableImage(image) {
  await image.waitFor({ state: 'visible', timeout: 9000 });
  assert.ok(
    await image.evaluate(async (img) => {
      await img.decode();
      return img.naturalWidth > 100 && img.getBoundingClientRect().height > 40;
    }),
  );
}

try {
  for (const scenario of ['missing', 'adapter-null', 'device-rejected', 'context-null', 'lost-at-init', 'lost']) {
    for (const [name, path, ready, poster] of routes) {
      const page = await browser.newPage({ viewport: { width: 1100, height: 740 } });
      await page.addInitScript(monitor, scenario);
      await page.goto(root + path);
      if (scenario === 'lost') {
        await page.locator(ready).waitFor();
        await page.evaluate(() => window.loseDevice());
      }
      await usableImage(page.locator(poster));
      assert.equal(await page.locator('.study-view canvas, #exhibit-scene canvas, #scene canvas').count(), 0);
      if (name === 'front') assert.match(await page.locator(poster).getAttribute('src'), /front-bumper-.*jpg/);
      if (name.endsWith('-seat')) assert.ok((await page.locator(poster).getAttribute('src')).includes(name));
      if (name === 'rear') assert.match(await page.locator(poster).getAttribute('src'), /bumper.*jpg/);
      if (name === 'underfloor' || name === 'underside')
        assert.match(await page.locator(poster).getAttribute('src'), /underfloor-.*jpg/);
      if (name === 'tyre' || tyreViews.some(([id]) => name === id))
        assert.ok((await page.locator(poster).getAttribute('src')).includes('/' + name + '-'));
      if (name === 'corner' && scenario === 'missing') {
        await page.screenshot({ path: out + '/webgpu-poster.jpg', quality: 90 });
        const modes = page.getByLabel('Узел', { exact: true });
        const sources = new Set();
        for (const id of await modes
          .locator('option')
          .evaluateAll((options) => options.map((option) => option.value))) {
          await modes.selectOption(id);
          await usableImage(page.locator(poster));
          sources.add(await page.locator(poster).getAttribute('src'));
        }
        assert.equal(sources.size, await modes.locator('option').count());
      }
      await audit(page, name, scenario);
      await page.close();
    }
  }

  for (const path of ['**/*.hdr', '**/daylight-shadow-*.webp']) {
    const fallback = await browser.newPage();
    await fallback.addInitScript(monitor, 'available');
    await fallback.route(path, (route) => route.abort());
    await fallback.goto(root + '/?study=exterior');
    await fallback.locator('.study-view[data-ready=exterior][data-backend=webgpu]').waitFor();
    assert.equal(await fallback.getByLabel('Свет', { exact: true }).inputValue(), 'soft');
    await audit(fallback, 'exterior', path.endsWith('.hdr') ? 'missing-daylight' : 'missing-shadow');
    await fallback.close();
  }

  const page = await browser.newPage({
    viewport: { width: 1440, height: 820 },
    deviceScaleFactor: 1,
    reducedMotion: 'reduce',
  });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error' || /attribute "uv" not found/i.test(m.text())) errors.push(m.text());
  });
  await page.addInitScript(monitor, 'available');
  await page.goto(root + routes[0][1]);
  const view = page.locator('.study-view');
  const canvas = view.locator('canvas');
  const light = page.getByLabel('Свет', { exact: true });
  await page.locator(routes[0][2]).waitFor();
  assert.equal(await view.getAttribute('data-backend'), 'webgpu');
  assert.equal(await light.inputValue(), 'daylight');
  for (const img of await page.locator('.study-references img').all()) await usableImage(img);
  const videoPage = await browser.newPage();
  const videoUrl = await page.getByRole('link', { name: 'Видео вращения в Blender и Three.js' }).getAttribute('href');
  const videoResponse = await videoPage.goto(new URL(videoUrl, page.url()).href);
  assert.match(videoResponse.headers()['content-type'], /video\/mp4/);
  await videoPage.waitForFunction(() => document.querySelector('video')?.readyState >= 2);
  assert.ok(await videoPage.locator('video').evaluate((video) => video.duration >= 6 && video.videoWidth > 1000));
  await videoPage.close();
  await page.screenshot({ path: out + '/comparison-desktop.jpg', quality: 94 });
  await view.screenshot({ path: out + '/three-matched.png' });
  const recording = process.env.ATLAS_ORBIT_DIR;
  if (recording) {
    await mkdir(recording, { recursive: true });
    const box = await canvas.boundingBox();
    const height = await canvas.evaluate((element) => element.clientHeight);
    const startX = box.x + box.width * 0.75;
    const y = box.y + box.height / 2;
    await page.mouse.move(startX, y);
    await page.mouse.down();
    for (let frame = 0; frame <= 60; frame++) {
      await page.mouse.move(startX - (height * frame * 0.02) / (2 * Math.PI), y);
      await canvas.screenshot({ path: recording + '/three-' + String(frame).padStart(2, '0') + '.png' });
    }
    await page.mouse.up();
    await page.getByRole('button', { name: 'Вернуть ракурс' }).click();
  }
  await light.selectOption('raking');
  const orbit = [];
  for (let i = 0; i < 6; i++) {
    if (i) {
      await canvas.focus();
      await page.keyboard.press('ArrowRight');
      await page.keyboard.press('ArrowRight');
      await canvas.blur();
    }
    const buf = await view.screenshot({ path: out + '/three-orbit-' + i + '.png' });
    orbit.push(createHash('sha256').update(buf).digest('hex'));
  }
  assert.equal(new Set(orbit).size, 6);
  await page.getByRole('button', { name: 'Вернуть ракурс' }).click();
  await page.getByRole('button', { name: 'Проверить блики' }).click();
  const sweeps = [];
  for (let i = 0; i < 5; i++) {
    await page.evaluate(
      () =>
        new Promise((resolve) => {
          let n = 0;
          function step() {
            if (++n === 9) resolve();
            else requestAnimationFrame(step);
          }
          requestAnimationFrame(step);
        }),
    );
    const buf = await view.screenshot({ path: out + '/three-light-' + i + '.png' });
    sweeps.push(createHash('sha256').update(buf).digest('hex'));
  }
  assert.equal(new Set(sweeps).size, 5);
  await page.getByRole('button', { name: 'Проверить блики' }).waitFor({ timeout: 10000 });
  await page.getByRole('button', { name: 'Наложения кузова' }).click();
  const dialog = page.getByRole('dialog');
  assert.equal(await dialog.getByRole('option').count(), 5);
  for (let i = 0; i < 5; i++) {
    await dialog.getByRole('combobox').selectOption(String(i));
    for (const img of await dialog.locator('img').all()) await usableImage(img);
  }
  assert.match(await dialog.locator('figcaption').innerText(), /Солнечногорск/);
  await dialog.getByRole('slider').fill('0');
  await page.waitForFunction(
    () => getComputedStyle(document.querySelector('.photo-overlay img:last-child')).opacity === '0',
  );
  await dialog.getByRole('slider').fill('100');
  await page.waitForFunction(
    () => getComputedStyle(document.querySelector('.photo-overlay img:last-child')).opacity === '1',
  );
  await page.keyboard.press('Escape');
  const bodyFrames = [];
  const underfloorFrames = [];
  const tyreFrames = [];
  for (const mode of [
    'exterior',
    'cabin',
    'exhaust',
    'wheel',
    'forma',
    'rotor',
    'outlet',
    'cargo',
    'engine',
    'tyre',
    'underfloor',
  ]) {
    if (mode === 'exterior') await switchToExteriorDuringRedraw(page);
    else await page.getByLabel('Узел', { exact: true }).selectOption(mode);
    await page.locator('.study-view[data-ready="' + mode + '"]').waitFor();
    assert.equal(await light.inputValue(), mode === 'exterior' ? 'daylight' : 'soft');
    if (['cabin', 'exhaust', 'exterior'].includes(mode))
      await view.screenshot({ path: out + '/three-' + mode + '.jpg', quality: 91 });
    if (mode === 'exterior') {
      await page.getByRole('button', { name: 'Сравнить с фото' }).click();
      for (const photo of await page.getByRole('dialog').locator('img').all()) await usableImage(photo);
      await page.keyboard.press('Escape');
      for (const pose of ['front', 'side', 'rear']) {
        if (pose !== 'front') {
          await canvas.focus();
          for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowRight');
          await canvas.blur();
        }
        const frame = await view.screenshot({ path: out + '/body-orbit-' + pose + '.jpg', quality: 92 });
        bodyFrames.push(createHash('sha256').update(frame).digest('hex'));
      }
      assert.equal(new Set(bodyFrames).size, 3);
      await page.getByRole('button', { name: 'Проверить блики' }).click();
      await page.evaluate(() => new Promise((resolve) => setTimeout(resolve, 550)));
      const lit = await view.screenshot({ path: out + '/body-light-rear.jpg', quality: 92 });
      assert.notEqual(createHash('sha256').update(lit).digest('hex'), bodyFrames[2]);
      await page.getByRole('button', { name: 'Остановить свет' }).click();
    }
    if (mode === 'tyre' || mode === 'underfloor') {
      const frames = mode === 'tyre' ? tyreFrames : underfloorFrames;
      const details = mode === 'tyre' ? tyreViews : axleViews;
      const overview = await canvas.screenshot({ path: out + '/' + mode + '-webgpu.jpg', quality: 92 });
      frames.push(createHash('sha256').update(overview).digest('hex'));
      for (const [id, label] of details) {
        const button = page.getByRole('button', { name: label, exact: true });
        await button.click();
        assert.equal(await button.getAttribute('aria-pressed'), 'true');
        assert.equal(new URL(page.url()).searchParams.get('view'), id);
        const frame = await canvas.screenshot({ path: out + '/' + id + '.jpg', quality: 92 });
        frames.push(createHash('sha256').update(frame).digest('hex'));
      }
      assert.equal(new Set(frames).size, 1 + details.length);
      await page.getByRole('button', { name: details.at(-1)[1], exact: true }).click();
      assert.equal(new URL(page.url()).searchParams.has('view'), false);
      await audit(page, mode, 'available');
    }
    if (mode === 'cabin') {
      const rearView = page.getByRole('button', { name: 'Задние дефлекторы' });
      await rearView.click();
      assert.equal(await rearView.getAttribute('aria-pressed'), 'true');
      await view.screenshot({ path: out + '/three-rear-console.jpg', quality: 92 });
      await rearView.click();
    }
  }
  await page.goto(root + '/?study=exterior&view=front');
  await page.locator('.study-view[data-ready=exterior]').waitFor();
  assert.equal(
    await page.getByRole('button', { name: 'Передний бампер', exact: true }).getAttribute('aria-pressed'),
    'true',
  );
  const noseFrames = [];
  assert.equal(await light.inputValue(), 'daylight');
  for (const pose of ['daylight', 'soft', 'raking', 'turned']) {
    if (pose === 'soft' || pose === 'raking') await light.selectOption(pose);
    if (pose === 'turned') {
      await canvas.focus();
      await page.keyboard.press('ArrowRight');
      await page.keyboard.press('ArrowRight');
      await canvas.blur();
    }
    const frame = await view.screenshot({ path: out + '/front-bumper-webgpu-' + pose + '.jpg', quality: 95 });
    noseFrames.push(createHash('sha256').update(frame).digest('hex'));
  }
  assert.equal(new Set(noseFrames).size, 4);
  await page.getByRole('button', { name: 'Проверить блики' }).click();
  await page.getByRole('button', { name: 'Остановить свет' }).waitFor();
  await page.getByRole('button', { name: 'Проверить блики' }).waitFor();
  await audit(page, 'front-bumper', 'available');
  await page.goto(root + '/?study=cabin&view=front-seat');
  await page.locator('.study-view[data-ready=cabin]').waitFor();
  const seats = ['Переднее сиденье', 'Задний ряд'];
  for (const [index, label] of seats.entries()) {
    const control = page.getByRole('button', { name: label, exact: true });
    if (index) await control.click();
    assert.equal(await control.getAttribute('aria-pressed'), 'true');
    const file = index ? 'rear-seat-webgpu.jpg' : 'front-seat-webgpu.jpg';
    await view.screenshot({ path: out + '/' + file, quality: 92 });
    await audit(page, file, 'available');
  }
  await page.goto(root + '/?study=exterior&view=rear');
  await page.locator('.study-view[data-ready=exterior]').waitFor();
  const bumper = page.getByRole('button', { name: 'Задний бампер' });
  assert.equal(await bumper.getAttribute('aria-pressed'), 'true');
  const bumperFrames = [];
  for (const angle of ['rear-quarter', 'profile', 'light']) {
    if (angle === 'profile') {
      await canvas.focus();
      for (let i = 0; i < 6; i++) await page.keyboard.press('ArrowLeft');
      await canvas.blur();
    }
    if (angle === 'light') {
      await page.getByRole('button', { name: 'Вернуть ракурс' }).click();
      await page.getByRole('button', { name: 'Проверить блики' }).click();
      await page.evaluate(() => new Promise((resolve) => setTimeout(resolve, 460)));
    }
    const buf = await view.screenshot({ path: out + '/bumper-' + angle + '.jpg', quality: 94 });
    bumperFrames.push(createHash('sha256').update(buf).digest('hex'));
  }
  assert.equal(new Set(bumperFrames).size, 3);
  await bumper.click();
  assert.equal(new URL(page.url()).searchParams.has('view'), false);
  await page.goto(root + '/?study=cabin&view=door');
  await page.locator('.study-view[data-ready=cabin]').waitFor();
  assert.equal(await page.getByRole('button', { name: 'Стеклоподъёмники' }).getAttribute('aria-pressed'), 'true');
  await view.screenshot({ path: out + '/door-switches-webgpu.jpg', quality: 92 });
  await page.getByLabel('Узел', { exact: true }).selectOption('exhaust');
  await page.locator('.study-view[data-ready=exhaust]').waitFor();
  assert.equal(new URL(page.url()).searchParams.has('view'), false);
  await page.getByRole('button', { name: 'Правая труба' }).click();
  const closed = await view.screenshot({ path: out + '/valve-closed.png' });
  await page.getByRole('button', { name: 'Открыть заслонку' }).click();
  assert.ok(Number(await view.getAttribute('data-valve')) < -1.4);
  const opened = await view.screenshot({ path: out + '/valve-open.png' });
  assert.notDeepEqual(closed, opened);
  await page.getByRole('button', { name: 'Закрыть заслонку' }).click();
  assert.equal(Number(await view.getAttribute('data-valve')), 0);
  await audit(page, 'inspection', 'available');
  await page.goto(root + '/');
  await page.locator(routes[1][2]).waitFor();
  assert.equal(await page.locator('#exhibit-scene').getAttribute('data-appearance'), 'detailed');
  await page.locator('.exhibit-cover').waitFor({ state: 'hidden' });
  await page.screenshot({ path: out + '/podium.jpg', quality: 92 });
  await audit(page, 'podium', 'available');
  const mobile = await browser.newPage({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 1,
    isMobile: true,
    hasTouch: true,
  });
  await mobile.addInitScript(monitor, 'available');
  await mobile.goto(root + '/?study=corner');
  await mobile.locator(routes[0][2]).waitFor();
  assert.equal(await mobile.getByLabel('Свет', { exact: true }).inputValue(), 'daylight');
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await mobile.screenshot({ path: out + '/comparison-mobile.jpg', fullPage: true, quality: 92 });
  await audit(mobile, 'mobile-emulation', 'available');
  for (const [detail, label, file] of [
    ['front', 'Передний бампер', 'front-bumper-mobile.jpg'],
    ['rear', 'Задний бампер', 'bumper-mobile.jpg'],
    ['underside', 'Снизу', 'underside-mobile.jpg'],
  ]) {
    await mobile.goto(root + '/?study=exterior&view=' + detail);
    const viewport = mobile.locator('.study-view[data-ready=exterior][data-backend=webgpu]');
    await viewport.waitFor();
    assert.equal(await mobile.getByRole('button', { name: label }).getAttribute('aria-pressed'), 'true');
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await viewport.screenshot({ path: out + '/' + file, quality: 91 });
    await audit(mobile, detail + '-mobile-emulation', 'available');
  }
  await mobile.goto(root + '/?study=tyre&view=tread');
  await mobile.locator('.study-view[data-ready=tyre][data-backend=webgpu]').waitFor();
  for (const [id, label] of tyreViews) {
    const button = mobile.getByRole('button', { name: label, exact: true });
    if (id === 'sidewall') await button.tap();
    assert.equal(await button.getAttribute('aria-pressed'), 'true');
    assert.equal(new URL(mobile.url()).searchParams.get('view'), id);
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await mobile.screenshot({ path: out + '/' + id + '-mobile.jpg', fullPage: true, quality: 92 });
    await audit(mobile, id + '-mobile-emulation', 'available');
  }
  await mobile.goto(root + '/?study=underfloor');
  await mobile.locator('.study-view[data-ready=underfloor][data-backend=webgpu]').waitFor();
  const mobileCanvas = await mobile.locator('.study-view canvas').boundingBox();
  const mobileTools = await mobile.locator('.study-tools').boundingBox();
  assert.ok(Math.abs(mobileCanvas.y + mobileCanvas.height - mobileTools.y) < 1);
  assert.ok(mobileTools.y + mobileTools.height <= mobile.viewportSize().height + 1);
  await mobile.screenshot({ path: out + '/underfloor-mobile.jpg', quality: 92, fullPage: true });
  for (const [id, label] of axleViews) {
    const button = mobile.getByRole('button', { name: label, exact: true });
    await button.tap();
    assert.equal(await button.getAttribute('aria-pressed'), 'true');
    assert.equal(new URL(mobile.url()).searchParams.get('view'), id);
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await mobile.screenshot({ path: out + '/' + id + '-mobile.jpg', quality: 92, fullPage: true });
  }
  await audit(mobile, 'underfloor-mobile-emulation', 'available');
  assert.deepEqual(errors, []);
  const info = await (await browser.newBrowserCDPSession()).send('SystemInfo.getInfo');
  await writeFile(
    out + '/browser.json',
    JSON.stringify(
      {
        browser: browser.version(),
        gpu: info.gpu.devices.map(({ deviceString, vendorString }) => ({ deviceString, vendorString })),
        observations,
        orbit,
        bodyFrames,
        underfloorFrames,
        tyreFrames,
        noseFrames,
        bumperFrames,
        sweeps,
      },
      null,
      2,
    ) + '\n',
  );
  console.log(
    browser.version(),
    observations.length,
    'checks, 0 WebGL requests, 6 orbit frames, 5 fixed-camera lighting frames',
  );
} finally {
  await browser.close();
}
