# Редактируемая реконструкция BMW X1 F48 LCI

Текущие кузов, салон и передний узел локального атласа находятся в [мастере подиума](podium/README.md). Ниже описана вторая версия реконструкции, из которой экспортируются вспомогательные узлы.

Откройте [BMW-X1-F48-LCI-v2.blend](BMW-X1-F48-LCI-v2.blend) в Blender 5.3.0. Сцена открывается в Material Preview, с видом спереди в три четверти. Единица длины — метр. Перед автомобиля направлен по −X, левая сторона — по −Y, вверх — по +Z. В коллекции `Control cameras` сохранены пять камер с упакованными фотографиями. Текстуры отделки, приборов и эмблем лежат в [textures](textures/) и упакованы в файл.

Переднее левое крыло, оптика и колесо находятся в коллекции `Front corner L`. Кадры 1 и 48 показывают два положения правой заслонки. В локальном атласе те же положения доступны в режиме «Выпуск». [Сравнения с фото, ограничения и замеры](REPORT.md)

## Экспорт из открываемого файла

Из корня проекта запустите команды ниже. Экспорт использует сохранённые правки в указанном мастере и пишет семь GLB в `public/models/study/`. Основной экспонат атласа хранится отдельно. Для просмотра кузова откройте `http://127.0.0.1:4186/?study=exterior`, для переднего узла — `http://127.0.0.1:4186/?study=corner`.

```sh
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
"$BLENDER" -b blender/BMW-X1-F48-LCI-v2.blend --python-exit-code 1 -P blender/export_modes.py
bun run build
PORT=4186 bun run preview
```

Проверки используют официальный пакет glTF Validator и установленный Chrome. Для браузерной проверки должен работать локальный предпросмотр.

```sh
npm install --prefix /tmp/atlas-gltf-check gltf-validator@2.0.0-dev.3.10
NODE_PATH=/tmp/atlas-gltf-check/node_modules node qa/validate-study.cjs
ATLAS_URL=http://127.0.0.1:4186 node qa/study-browser.mjs
```

## Восстановление версии из скриптов

Исходной точкой второй итерации служит [первая авторская сцена](BMW-X1-F48-LCI.blend). Скрипт читает её с диска, заменяет панели кузова, достраивает передний узел и сохраняет `BMW-X1-F48-LCI-v2.blend`. Для ручной работы в Blender сохраняйте свои последующие редакции под отдельным именем. [Построение первой сцены с нуля и реестр источников](README-v1.md)

```sh
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
"$BLENDER" -b blender/BMW-X1-F48-LCI.blend --python-exit-code 1 -P blender/body_revision.py
```

Для воспроизведения сравнений нужны Blender, Python 3, Pillow, NumPy и распакованный архив. Скриншот сайта можно передать последним аргументом `review_v2.py`. Фотопроекции используют сохранённые контрольные камеры. Парные рендеры используют одну постановку студии для обеих версий.

```sh
REFERENCES="/path/to/BMW-X1-F48-LCI-2022"
"$BLENDER" -b blender/BMW-X1-F48-LCI.blend --python-exit-code 1 -P blender/revision_studio.py -- before three-quarter profile corner
"$BLENDER" -b blender/BMW-X1-F48-LCI-v2.blend --python-exit-code 1 -P blender/revision_studio.py -- after three-quarter profile corner lamp wheel module-soft module-raking photo-front-quarter photo-profile photo-front photo-rear photo-rear-quarter
python3 blender/review_v2.py "$REFERENCES"
```
