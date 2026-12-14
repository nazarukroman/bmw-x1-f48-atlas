import assert from 'node:assert/strict';
import { join } from 'node:path';

const cases = [
  { name: 'desktop', width: 1440, height: 900, touch: false, door: [943, 468], discs: [625, 430] },
  { name: 'mobile', width: 390, height: 844, touch: true, door: [244, 459], discs: [240, 287] },
];

async function frameSample(page, action) {
  const sampling = page.evaluate(
    () =>
      new Promise((resolve) => {
        const samples = [];
        const start = performance.now();
        let previous = start;
        function sample(now) {
          samples.push(now - previous);
          previous = now;
          if (now - start < 1450) {
            requestAnimationFrame(sample);
            return;
          }
          samples.sort((a, b) => a - b);
          resolve({
            median: Math.round(samples[Math.floor(samples.length / 2)]),
            p95: Math.round(samples[Math.floor(samples.length * 0.95)]),
          });
        }
        requestAnimationFrame(sample);
      }),
  );
  await action();
  return await sampling;
}

async function swipe(page, from, to) {
  const cdp = await page.context().newCDPSession(page);
  try {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [from] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [to] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  } finally {
    await cdp.detach();
  }
}

async function inspectUnderbody(page, touch, shot) {
  const canvas = page.locator('#exhibit-scene canvas');
  const angle = (name) => page.getByRole('group', { name: 'Ракурс' }).getByRole('button', { name, exact: true });
  const expectStage = (visible) =>
    page.locator(`#exhibit-scene[data-camera=settled][data-stage="${visible}"]`).waitFor({ timeout: 5000 });
  await angle('Профиль').click();
  await expectStage(true);
  if (touch) {
    await swipe(page, { x: 170, y: 520 }, { x: 170, y: 290 });
  } else {
    await canvas.focus();
    for (let step = 0; step < 6; step++) await page.keyboard.press('ArrowDown');
  }
  await expectStage(false);
  assert.equal(await angle('Профиль').getAttribute('aria-pressed'), 'false');
  assert.equal(await angle('Снизу').getAttribute('aria-pressed'), 'true');
  await angle('Профиль').click();
  await expectStage(true);
  await angle('Снизу').click();
  await expectStage(false);
  assert.equal(await angle('Снизу').getAttribute('aria-pressed'), 'true');
  await shot('underside');
  await angle('Три четверти').click();
  await expectStage(true);
  assert.equal(await angle('Три четверти').getAttribute('aria-pressed'), 'true');
}

async function geometryRoutes(browser, address, directory, expectedRenderer, setup) {
  const { width, height, touch, name, door, discs } = setup;
  const page = await browser.newPage({
    viewport: { width, height },
    deviceScaleFactor: touch ? 2 : 1,
    isMobile: touch,
    hasTouch: touch,
    colorScheme: 'dark',
    reducedMotion: 'no-preference',
  });
  const errors = [];
  const requests = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('request', (request) => requests.push(request.url()));
  const scene = page.locator('#exhibit-scene');
  const heading = page.locator('main h1');
  const button = (label) => page.getByRole('button', { name: label, exact: true });
  const click = (x, y) => (touch ? page.touchscreen.tap(x, y) : page.mouse.click(x, y));
  const settled = () => page.locator('#exhibit-scene[data-camera=settled]').waitFor();
  const shot = (stage) => page.screenshot({ path: join(directory, `podium-${name}-${stage}.png`), scale: 'css' });
  try {
    await page.goto(address);
    await page.locator('#exhibit-scene[data-ready=true]').waitFor({ timeout: 60000 });
    assert.equal(await scene.getAttribute('data-renderer'), expectedRenderer);
    assert.equal(await scene.getAttribute('data-appearance'), 'detailed');
    await page.evaluate(() => document.fonts.ready);
    assert.equal(await heading.textContent(), 'BMW X1');
    assert.match(await page.locator('.exhibit-identity p').textContent(), /F48 LCI · xDrive20i · 2022/);
    await shot('01-car');
    const initialRequests = requests.length;
    const initialBytes = await page.evaluate(() =>
      performance
        .getEntriesByType('resource')
        .filter((entry) => entry.name.startsWith(location.origin) && entry.transferSize)
        .reduce(
          (total, entry) => total + entry.encodedBodySize,
          performance.getEntriesByType('navigation')[0].encodedBodySize,
        ),
    );
    const originalWheel = await page.locator('#rear-marker').boundingBox();
    assert.ok(originalWheel);
    const measurements = await frameSample(page, async () => {
      await click(...door);
      await page.locator('main[data-level=interior]').waitFor();
      await page.locator('#exhibit-scene[data-door=open]').waitFor();
      await shot('02-open-door');
      await settled();
    });
    await shot('03-driver');
    assert.equal(await heading.textContent(), 'Салон');
    if (touch) {
      await swipe(page, { x: 170, y: 303 }, { x: 298, y: 315 });
    } else {
      await page.locator('#exhibit-scene canvas').focus();
      await page.keyboard.press('ArrowLeft');
    }
    assert.equal(await heading.textContent(), 'Салон');
    await button('Из салона').click();
    await settled();
    await page.locator('#exhibit-scene[data-door=closed]').waitFor();
    const marker = page.locator('#rear-marker');
    const wheel = await marker.boundingBox();
    assert.ok(wheel);
    assert.ok(
      Math.hypot(wheel.x - originalWheel.x, wheel.y - originalWheel.y) < 0.7,
      'Leaving the cabin restores the previous exterior camera',
    );
    await button('Слои').click();
    await button('Прозрачный кузов').click();
    assert.equal(await scene.getAttribute('data-body'), 'ghost');
    await button('Кузов скрыт').click();
    assert.equal(await scene.getAttribute('data-body'), 'hidden');
    await button('Кузов виден').click();
    await button('Закрыть').click();
    const afterLayers = await marker.boundingBox();
    assert.ok(afterLayers);
    assert.ok(
      Math.hypot(afterLayers.x - wheel.x, afterLayers.y - wheel.y) < 0.7,
      'Changing body layers leaves the camera in place',
    );

    await inspectUnderbody(page, touch, shot);
    await button('Метки').click();
    await marker.waitFor({ state: 'hidden' });
    await click(wheel.x + wheel.width / 2, wheel.y + wheel.height / 2);
    await page.locator('main[data-level=assembly]').waitFor();
    await page.locator('#exhibit-scene[data-camera=moving]').waitFor();
    await settled();
    assert.equal(await scene.getAttribute('data-body'), 'ghost');
    assert.ok(requests.length > initialRequests, 'The rear mechanism is loaded on first entry');
    await shot('04-rear-axle');
    const card = page.getByRole('complementary', { name: 'Карточка узла' });
    const numbers = card.getByRole('link');
    assert.deepEqual(await numbers.allTextContents(), ['33108871238', '33108841514', '33109470035']);
    for (const number of await numbers.all()) {
      assert.equal(new URL(await number.getAttribute('href')).searchParams.get('q'), await number.textContent());
      assert.equal(await number.getAttribute('target'), '_blank');
    }
    assert.doesNotMatch(await card.innerText(), /Источники/);
    await button('Закрыть карточку').click();
    await card.waitFor({ state: 'hidden' });
    assert.equal(await scene.getAttribute('data-body'), 'ghost');
    assert.equal(await scene.getAttribute('data-camera'), 'settled');
    assert.equal(await button('Информация').evaluate((item) => item === document.activeElement), true);
    await button('Информация').click();
    await card.waitFor();
    await page.keyboard.press('Escape');
    await card.waitFor({ state: 'hidden' });
    await button('Информация').click();
    await button('Открыть муфту').click();
    await settled();
    assert.equal(await scene.getAttribute('data-casing'), 'cutaway');
    await shot('05-cutaway');
    const bodyBefore = await scene.getAttribute('data-body');
    await click(...discs);
    await page.locator('main[data-level=part]').waitFor();
    await settled();
    assert.equal(await heading.textContent(), 'Пакет фрикционных дисков');
    assert.equal(await scene.getAttribute('data-body'), bodyBefore);
    await button('Изолировать').click();
    assert.equal(await button('Изолировать').getAttribute('aria-pressed'), 'true');
    await shot('06-discs');
    await button('Слои').click();
    await page.getByRole('slider').fill('75');
    assert.match(await page.locator('dialog output').textContent(), /75%/);
    await button('Закрыть').click();
    await button('К муфте').click();
    await settled();
    assert.equal(await button('Изолировать').getAttribute('aria-pressed'), 'false');
    await button('Как работает муфта').click();
    await button('Пуск').click();
    await button('Пауза').click();
    await button('Шаг вперёд').click();
    assert.equal(await heading.textContent(), 'Поршень сжимает диски');
    await button('Шаг вперёд').click();
    assert.equal(await heading.textContent(), 'Момент идёт к колёсам');
    await button('Слои').click();
    await button('Собрать обратно').click();
    await settled();
    assert.equal(await scene.getAttribute('data-body'), 'visible');
    assert.equal(await heading.textContent(), 'BMW X1');
    await button('В салон').focus();
    await page.keyboard.press('Enter');
    await settled();
    await button('Из салона').click();
    await settled();

    await button('Найти деталь').click();
    const search = page.getByRole('searchbox');
    await search.fill('муфта');
    assert.match(await page.locator('dialog').innerText(), /Муфта полного привода[\s\S]+Задняя эластичная муфта/);
    await search.fill('8-871-237');
    assert.equal(await page.locator('dialog .exhibit-list li').count(), 1);
    await shot('07-search');
    await page.locator('dialog .exhibit-list button').click();
    assert.equal(await heading.textContent(), 'Муфта полного привода');
    await button('Найти деталь').click();
    await search.fill('печка');
    const alias = await page.locator('dialog .exhibit-list').innerText();
    await search.fill('отопитель');
    assert.equal(await page.locator('dialog .exhibit-list').innerText(), alias);
    await search.fill('0000000');
    assert.match(await page.locator('dialog [role=status]').textContent(), /Совпадений нет/);
    await button('Закрыть').click();

    await button('Системы').click();
    await page.getByRole('link', { name: 'Симуляция xDrive' }).click();
    await page.locator('atlas-app #scene[data-ready=true]').waitFor();
    await page.getByRole('link', { name: 'Подиум' }).click();
    await page.locator('main[data-level=podium]').waitFor();
    assert.deepEqual(errors, []);
    assert.ok(requests.every((url) => new URL(url).origin === new URL(address).origin));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    console.log(
      `Подиум ${name}, ${width}×${height}, ${expectedRenderer}: интервалы кадров перехода ${measurements.median} мс (медиана), ${measurements.p95} мс (95-й процентиль). Начальная загрузка ${Math.round(initialBytes / 1024)} КиБ.`,
    );
  } finally {
    await page.close();
  }
}

export async function testExhibit(browser, address, directory, expectedRenderer) {
  for (const setup of cases) await geometryRoutes(browser, address, directory, expectedRenderer, setup);
  const text = await browser.newPage();
  try {
    await text.addInitScript(() => {
      Object.defineProperty(Navigator.prototype, 'gpu', { get: () => undefined });
      const context = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type === 'webgl2' || type === 'webgl' ? null : context.call(this, type, ...args);
      };
    });
    await text.goto(address);
    await text.locator('#exhibit-scene[data-ready=unavailable]').waitFor();
    assert.ok(await text.locator('.exhibit-poster').isVisible());
    assert.equal(await text.getByRole('button', { name: 'Снизу' }).count(), 0);
    await text.getByRole('button', { name: 'Повторить загрузку' }).click();
    await text.locator('#exhibit-scene[data-ready=unavailable]').waitFor();
    await text.getByRole('button', { name: 'Читать без 3D' }).click();
    assert.equal(await text.locator('dialog ol li').count(), 3);
    await text.getByRole('button', { name: 'Закрыть' }).click();
    await text.getByRole('button', { name: 'Найти деталь' }).click();
    await text.getByRole('searchbox').fill('8-871-237');
    await text.locator('dialog .exhibit-list button').click();
    assert.match(await text.locator('.exhibit-card').innerText(), /33108871237/);
  } finally {
    await text.close();
  }
  console.log('Подиум: подтверждены мышь, клавиатура, эмуляция касаний, WebGPU, статичный постер и режим без 3D.');
}
