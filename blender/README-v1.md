# Первая версия реконструкции F48 LCI

Откройте `BMW-X1-F48-LCI.blend` в Blender 5.3.0. Единица сцены — метр. Перед автомобиля направлен по −X, левая сторона — по −Y, вверх — по +Z. Коллекции в Outliner позволяют изолировать зоны. В `Control cameras` сохранены пять подобранных камер с упакованными фотографиями. Базовая сцена открывается в нейтральном положении. [Отчёт и фотосравнения](REPORT-v1.md)

Геометрия построена скриптами этого каталога из сечений, кривых и мешей. Кожа, резина, ковёр, графика дисплея и приборов лежат в `textures/` и упакованы в сцену. Для отражений упакована студийная карта из поставки Blender. Веб-режим загружает один GLB выбранной зоны. Имена `Door_FrontL`, `Bonnet_Hinge`, `Tailgate_Hinge`, `Steering_Wheel`, `Wheel_FrontL` и `ExhaustFlap_Right` сохраняют локальные оси. Шарниры дверей и крышек оценены по внешним фото. Точный механизм петель и внутренняя отделка проёмов требуют съёмки.

### Экспорт из редактируемого файла

Команды запускаются из корня `bmw-x1-f48-atlas` на macOS. Экспорт собирает статические поверхности по зонам, сохраняет подвижные узлы и записывает семь файлов в `public/models/study/`.

```sh
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
"$BLENDER" -b blender/BMW-X1-F48-LCI.blend --python-exit-code 1 -P blender/export_modes.py
bun run build
PORT=4184 bun run preview
```

Для локальной проверки валидатора можно установить официальный пакет в отдельный каталог. Браузерная проверка использует установленный Google Chrome и запущенный предпросмотр.

```sh
npm install --prefix /tmp/atlas-gltf-check gltf-validator@2.0.0-dev.3.10
NODE_PATH=/tmp/atlas-gltf-check/node_modules node qa/validate-study.cjs
node qa/study-browser.mjs
```

### Пересборка геометрии и фотосравнений

`build.py` заново создаёт мастер-сцену и выходные файлы. Сохраните отдельную копию перед пересборкой, если редактировали геометрию вручную. Для редактированного мастера достаточно команды экспорта выше. `face_textures.py` генерирует исходные PNG приборов и карты при необходимости. Зерно кожи, резины и ковра создаётся с фиксированным начальным значением.

Для сравнения укажите путь к распакованному архиву, где лежат `README.md` и `sources.csv`. Скриптам обработки изображений нужны Python 3, NumPy, SciPy и Pillow. Скрипты Blender используют встроенный Python. Ручные контуры расположены в `review/outlines.json`, точки соответствия — в `fit_views.py`.

```sh
REFERENCES="/path/to/BMW-X1-F48-LCI-2022"
"$BLENDER" -b --python-exit-code 1 -P blender/build.py
python3 blender/fit_views.py "$REFERENCES"
"$BLENDER" -b blender/BMW-X1-F48-LCI.blend --python-exit-code 1 -P blender/save_cameras.py -- "$REFERENCES"
"$BLENDER" -b blender/BMW-X1-F48-LCI.blend --python-exit-code 1 -P blender/match_photos.py
"$BLENDER" -b blender/BMW-X1-F48-LCI.blend --python-exit-code 1 -P blender/zone_views.py
python3 blender/review.py "$REFERENCES"
```

Первичный эскиз сохранён под именами `renders/draft-*.png`. Для отдельного прогона эскиза доступен параметр `-- --draft`. В готовом мастере можно выставить кадр 1 или 48 для демонстрации заслонки. Экспортёр использует кадр 1 как исходное положение и затем возвращает выбранный кадр.
