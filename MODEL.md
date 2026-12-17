# Редактирование BMW X1 F48 LCI

[Мастер Blender](blender/podium/BMW-X1-F48-xDrive20i.blend) · [Референсы](REFERENCES.md) · [Журнал проходов и измерений](blender/podium/README.md) · [Открытые вопросы](ROADMAP.md)

## Как открыть и что сохранить

В Blender 5.3 выберите **File → Open**, откройте `blender/podium/BMW-X1-F48-xDrive20i.blend` и выберите сцену **BMW X1 | exterior and cabin**. Наведите указатель на область 3D и нажмите **Ctrl + Space**, затем **Z → Material Preview**. Для окончательной оценки откройте экспорт в Chrome с WebGPU. Свет предпросмотра Blender отличается от света подиума.

Для сравнения запишите SHA коммита, размер GLB и исходные кадры. Работайте в отдельном worktree. Сохраните редактируемый мастер с упакованными текстурами и относительными путями. Скрипты `refine_*.py` из журнала применялись к разным исходным версиям. Перед повторным запуском проверьте ожидаемый исходник и назначение скрипта.

## Какие узлы использует приложение

| Узел в мастере | Зачем сохранять имя, родителя и локальные оси |
| --- | --- |
| `Exterior`, `Cabin`, `Brakes`, `DriverDoor` | [Загрузчик](src/geometry/f48-lci.ts) ищет их по имени. Выбор лучом, слои и переход в салон зависят от разделения групп. Дверь в Three.js вращается по Y |
| `WheelFrontLeft`, `WheelFrontRight`, `WheelRearLeft`, `WheelRearRight` | Вращаются по локальной Z в Three.js. Выбор заднего колеса открывает привод. База в GLB равна 2,67 м, подиум масштабирует её по осям тренажёра |
| `Exterior` → `Underfloor study` | В [сцене подиума](src/exhibit-scene.ts) имя после загрузки — `Underfloor_study`. При прозрачном кузове группа скрывается для осмотра учебного привода |
| `PassengerDoorFront`, `PassengerDoorRear`, `ExhaustFlap_Right` | [Режимы осмотра](src/study.ts) открывают двери для каждого ряда и поворачивают заслонку выпуска |
| `TyreFrontLeft` и остальные три шины | Четыре экземпляра используют одну сетку. Левую переднюю шину экспортируют отдельно и ставят на `Wheel_FrontL` в двух вариантах диска |

[Экспортёр](blender/podium/inspect_scene.py) пишет семь файлов в [public/models/inspection](public/models/inspection). `exterior.glb` содержит всю машину. `corner.glb` и `cabin.glb` выбирают детали по именам. `cargo.glb` использует группу багажника, `exhaust.glb` — выпуск, `underfloor.glb` — днище с колёсами, тормозами и выпуском, `tyre.glb` — отдельную шину. После правки общей детали проверьте все её представления. Дополнительные [модели исследования](public/models/study) загружаются отдельно.

## Форма и материалы

1. Сначала [совместите камеры с фото](REFERENCES.md#как-сравнивать-форму). Проверьте силуэт и посадку колёс, затем локальные поверхности. В нескольких ракурсах проследите, как блик проходит от крыла через дверь. Сравните [серый материал](blender/podium/review/xline-2022/gaps/clay.jpg) и [полосу света](blender/podium/review/xline-2022/gaps/strip.jpg).
2. Проверьте зазоры и пересечения при движении. Один замер при закрытой двери пропускает [пересечение у петли](blender/podium/review/xline-2022/gaps/hinge.png). Для днища осмотрите соединения с колёсами и сделайте медленный пролёт камеры вдоль щитков.
3. Затем настройте материалы. У `CarPaint` исходный графитовый оттенок задан в линейном RGB. [Параметры лака и примеры](blender/podium/README.md#графитовый-металлик--14-декабря-2026) привязаны к конкретному проходу. Сравните стекло, резину, сатин и оптику при дневном, мягком и скользящем свете. Сохраняйте названия `Tyre tread blocks` и `Tyre sidewall` у заменяемой резины дисков.
4. Сравните [освещение гаража](src/garage.ts) и [материалы главной страницы](src/exterior-materials.ts) со [студийным светом](src/exhibit-studio.ts) и [дневной картой](public/inspection/daylight.hdr). [Контактная тень](public/inspection/daylight-shadow.webp) рассчитана для закрытых дверей. После экспорта проверьте привязку тени и локальные оси колёс. Расчёт фактуры шин и дисков на главной использует координаты после упаковки Meshopt. [Контрольные кадры](blender/podium/review/xline-2022/garage/README.md).

## Измерения и штатный экспорт

Из корня проекта задайте путь к Blender. На macOS подойдёт `BLENDER=/Applications/Blender.app/Contents/MacOS/Blender`. Для измерений достаточно установленного Blender.

```sh
BLENDER=${BLENDER:-blender}
MASTER=blender/podium/BMW-X1-F48-xDrive20i.blend
checks=$(mktemp -d)
echo "$checks"
wc -c public/models/inspection/*.glb > "$checks/before.txt"
"$BLENDER" -b "$MASTER" --python-exit-code 1 -P blender/podium/verify-underfloor.py -- "$checks/floor.json"
"$BLENDER" -b "$MASTER" --python-exit-code 1 -P blender/podium/verify-panel-gaps.py -- "$checks/gaps.json"
```

Для упаковки задайте `GLTF_TOOLS` как абсолютный путь к каталогу с отдельными зависимостями Node.js. [Список пакетов и версии](blender/podium/README.md#экспорт-и-проверка) указан в журнале. Обычная установка зависимостей сайта их не включает. После сохранения изменений в мастере запустите в том же терминале

```sh
: "${GLTF_TOOLS:?Set GLTF_TOOLS to the glTF tools directory}"
"$BLENDER" -b "$MASTER" --python-exit-code 1 -P blender/podium/inspect_scene.py -- export &&
node blender/podium/pack.mjs "$GLTF_TOOLS" &&
node blender/podium/verify-rear.mjs "$GLTF_TOOLS" public/models/inspection "$checks/rear.json" &&
wc -c public/models/inspection/*.glb > "$checks/after.txt"
```

[Упаковщик](blender/podium/pack.mjs) перекодирует текстуры, применяет Meshopt и обновляет [отчёт glTF](blender/podium/review/gltf-validation.json). На каждый свежий экспорт запускайте его один раз. Сравните размеры, иерархию, точки вращения и ошибки валидатора. Примеры проверки — [иерархия](blender/podium/review/xline-2022/underfloor-fit/hierarchy.json) и [контакты](blender/podium/review/xline-2022/underfloor-fit/underfloor.json).

Выполните [сборку и обе проверки в браузере](AGENTS.md#local-workflow). Проверьте дверь, возврат из салона, слои, осмотр снизу, прямую ссылку изменённого узла и статичный постер. В отчёте приложите парные кадры с одинаковым светом и камерой, крупный план, размеры до и после и оставшиеся расхождения.
