# Выпуск Atlas и Meridian

**Оба поддомена обслуживают одну сборку BMW X1 F48 Atlas.** Для штатного релиза возьмите один образ из GHCR, примените его к Atlas и Meridian и проверьте каждый сайт отдельно. Имена хостов, доступ и команды Ansible хранятся в отдельном репозитории `homelab`, раздел **BMW Atlas website** в `docs/content/manual/vpn-deployment.md`. Сверяйте адреса с текущей конфигурацией этого репозитория.

## 1. Проверить и собрать

В чистом worktree проверьте нужный коммит, [локальную сборку и браузер](AGENTS.md#local-workflow). Новые материалы из каталогов вне `public/` могут требовать изменений в [.dockerignore](.dockerignore) и [Dockerfile](Dockerfile). Проверьте, что в сборку вошли все импортируемые ресурсы и только предназначенные для публикации данные.

Пуш в `master` запускает [GitHub Actions](.github/workflows/container.yml). Перед публикацией CI один раз [проверяет запуск гаража через WebGL 2](qa/webgl-smoke.mjs). Внутри сборки запускаются тесты и проверка типов. После успеха GHCR получает образы для `linux/amd64` и `linux/arm64`. Смена версии на серверах выполняется отдельным шагом. Пуш рабочей ветки образ для выпуска не публикует.

## 2. Выбрать один образ

Убедитесь, что в [истории запусков](https://github.com/nazarukroman/bmw-x1-f48-atlas/actions/workflows/container.yml) успешно завершился запуск для выбранного полного SHA. Более новый пуш может отменить идущую сборку. В checkout выпуска с Docker Buildx проверьте

```sh
revision=$(git rev-parse HEAD)
image="ghcr.io/nazarukroman/bmw-x1-f48-atlas:sha-$revision"
docker buildx imagetools inspect "$image"
```

Сохраните ссылку вида `ghcr.io/nazarukroman/bmw-x1-f48-atlas:sha-<commit>@sha256:<index>`. Используйте digest всего индекса. Для обеих платформ проверьте метку образа `org.opencontainers.image.revision` и запишите digest объекта конфигурации каждой платформы для проверки ID контейнера. Плавающий тег `latest` может измениться во время выпуска.

## 3. Обновить сайты

1. В чистой копии `homelab` запишите предыдущий образ и контрольные суммы обоих сайтов. Обновите общую ссылку на образ для Atlas и Meridian. Оставьте отдельные настройки доменов без изменений.
2. Выполните предварительную проверку из раздела **BMW Atlas website**. В выводе `--list-hosts` должны присутствовать ровно две ожидаемые цели. Проверьте изменения Compose через `--check`, загрузите образ и сверьте его ID для архитектуры каждого хоста.
3. Примените только задачи сайта. Проверьте состояние обоих контейнеров, HTTPS и публичные файлы. Сохраните проверенную версию в Git инфраструктуры.

## 4. Подтвердить результат

В каталоге проверенной сборки получите список имён и SHA-256. Bun добавляет хеши в имена файлов. Используйте имена текущего выпуска. Если сборочная среда отличается, источником ожидаемых байтов служит опубликованный образ.

```sh
(cd dist && shasum -a 256 index.html exterior-*.glb cabin-*.glb underfloor-*.glb tyre-*.glb daylight-*.hdr garage-*.hdr)
```

Для каждого домена задайте `ATLAS_URL` равным его HTTPS-адресу без завершающего слеша. В том же терминале выполните

```sh
: "${ATLAS_URL:?Set the HTTPS origin for the site being checked}"
export ATLAS_URL
repo="$PWD"
report_dir=$(mktemp -d)
echo "$report_dir"
(cd dist && shasum -a 256 index.html exterior-*.glb cabin-*.glb underfloor-*.glb tyre-*.glb daylight-*.hdr garage-*.hdr) > "$report_dir/SHA256SUMS"
(
  set -e
  cd "$report_dir"
  while read -r digest file
  do
    curl --fail --silent --show-error "$ATLAS_URL/$file" -o "$file"
  done < SHA256SUMS
  shasum -a 256 -c SHA256SUMS
)
bun run test:browser
cp -R qa/screenshots "$report_dir/screenshots"
(cd "$report_dir" && node "$repo/qa/inspection-browser.mjs")
```

Команды сверяют файлы на домене с локальной сборкой. Для корневого URL проверьте, что он отдаёт тот же HTML, что и `/index.html`. Сравните SHA-256 также с файлами внутри работающего контейнера. Добавьте файл, затронутый релизом, например JS или CSS. Для каждого домена используйте отдельный каталог результатов. Осмотрите кузов и режим `/?study=exterior&view=underside`, проверьте дверь, тренажёр и статичный режим без GPU.

## Откат

Если обновился только один сайт, зафиксируйте расхождение и причину. Повторите неуспешный шаг с тем же digest либо восстановите предыдущую проверенную версию в конфигурации и примените её теми же задачами сайта. Затем снова проверьте оба адреса. Итог выпуска должен содержать SHA приложения, digest индекса, коммит инфраструктуры и результаты по каждому домену.
