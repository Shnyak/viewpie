# WallVision — TODO и журнал выполнения

Единый источник актуальных задач проекта. Перед каждым новым этапом читать этот файл и брать незавершённые пункты отсюда.

## Правила
- Статусы: TODO / IN PROGRESS / BLOCKED / DONE.
- DONE ставить только после проверки. Каждое завершение записывать в журнал с точным временем UTC (ISO 8601), commit/PR и результатом проверки.
- Частично готовые функции не отмечать DONE: разбивать на проверяемые подзадачи.
- Новые требования добавлять сюда сразу после согласования.
- При каждом обновлении отражать актуальные CI, PR и hardware validation.
- Не использовать Docker. Не менять работающие устройства и сеть без отдельного разрешения.
- PR #68 остаётся Draft; merge/release без явного согласования не выполнять.

## Текущий статус (проверено 2026-12-05)
- Основной репозиторий: [Shnyak/wallvision](https://github.com/Shnyak/wallvision), ветка `feature/web-manager-matter`.
- Основной PR: [#68](https://github.com/Shnyak/wallvision/pull/68), открыт, Draft, не слит.
- Текущий branch HEAD до следующего пакетного обновления: `b23df6725d856090d92dbcaa78735d8667cdc98f`.
- CI последнего подтверждённого состояния: [run 47520483545](https://github.com/Shnyak/wallvision/actions/runs/47520483545) — SUCCESS (Rust tests, native pipeline, FFmpeg/DRM renderer, fmt, clippy; Bookworm armhf/arm64 и Trixie arm64 package jobs).
- Спецификация сетевого менеджера подготовлена отдельным commit `37f591dcb61a173ef983a1d14704ed8d976b6cd8`; branch ref пока не перемещён.
- Переименование на clean-install identity `wallvision` и сетевой блок готовятся единым пакетом; новые изменения ещё не опубликованы в ветке и не прошли CI.
- Monitor: [PR #9](https://github.com/Shnyak/wallvision-monitor/pull/9), Draft, не слит; HEAD `29162cabae7c544be6028db41e100ac906f549f3`; [CI run 47500200080](https://github.com/Shnyak/wallvision-monitor/actions/runs/47500200080) — SUCCESS.
- HDMI-CEC: WallVision [PR #63](https://github.com/Shnyak/wallvision/pull/63), Draft; HA integration [PR #48](https://github.com/Shnyak/wallvision-home-assistant-integration/pull/48), Draft. Аппаратная проверка не проводилась.
- Последний опубликованный WallVision release: [v0.3.6](https://github.com/Shnyak/wallvision/releases/tag/v0.3.6). v0.3.7 и Monitor release не опубликованы.
- Проверка на RegMon02/запасном SD: не проводилась. Работающие устройства не изменялись.
- Готовый установочный комплект: не готов.

## Реализованные части (не означают завершение родительских задач)
- [x] Базовый Web Manager встроен в существующий Axum HTTP server; базовые camera/panel workflows и grid assignment editor присутствуют в PR #68.
- [x] ONVIF WS-Discovery / GetDeviceInformation, Media profiles и RTSP URI extraction добавлены; Digest/Basic challenge handling реализован. Реальные камеры и NVR пока не проверены.
- [x] Начальная browser auth: master-password setup/login с PBKDF2-HMAC-SHA256 verifier, 12h HttpOnly/SameSite cookies, login rate limit и same-origin checks. Это не завершённая безопасность: Argon2id/аудит, CSRF/recovery и encrypted credential vault остаются отдельной работой.
- [x] Read-only NetworkManager inventory для всех обнаруженных устройств, включая USB/виртуальные адаптеры, и Wi-Fi scan на выбранном интерфейсе добавлены. Изменение сетевых профилей и безопасные write operations ещё не реализованы.
- [x] Matter Core adapter и controller-agnostic architecture/docs добавлены. Это не Matter protocol runtime: commissioning, clusters, mDNS, fabrics и Multi-Admin отсутствуют.
- [x] Monitor installer имеет preflight/backup/rollback/uninstall groundwork; shell/installer CI прошёл. Это не production-ready installer и не hardware validation.
- [x] HDMI-CEC source-control API и HA service groundwork находятся в отдельных Draft PR #63 и #48; аппаратное поведение не проверено.

## P0 — обязательное для завершения текущего проекта

### CI и текущая ветка
- [x] DONE — CI для HEAD `76ef991b67feff19c1231e725056bf38110fd6e1`: Rust tests, native pipeline, FFmpeg/DRM renderer, fmt, clippy и Debian package builds Bookworm armhf, Bookworm arm64, Trixie arm64 прошли в runs 47510582992 и 47510586905.
- [x] DONE — последний подтверждённый CI run 47520483545 прошёл на branch HEAD до пакетного обновления.
- [ ] TODO — повторить полный CI после объединённого пакета clean-install identity и сетевого блока.

### Web Manager
Связанные задачи: [#70 ONVIF](https://github.com/Shnyak/wallvision/issues/70), [#72 редакторы](https://github.com/Shnyak/wallvision/issues/72), [#73 безопасность](https://github.com/Shnyak/wallvision/issues/73).
- [x] DONE — базовый grid editor: назначение камер в ячейки, добавление строк/столбцов и сохранение через API присутствуют в PR #68.\n- [ ] TODO — довести редактор до полного acceptance: reorder, полная валидация ссылок/слотов, квадратный 16×16 preview, touch/keyboard UX и end-to-end тесты.
- [ ] TODO — проверить ONVIF discovery, Digest auth, получение профилей и RTSP URI на реальных камерах разных производителей.
- [ ] TODO — реализовать перечисление каналов NVR, включая нужные vendor-specific адаптеры.
- [ ] TODO — проверить ограничения WS-Security UsernameToken и нестандартной ONVIF-аутентификации.
- [x] DONE — начальный password bootstrap/login, PBKDF2-HMAC-SHA256 verifier, 12h HttpOnly/SameSite session cookies, login rate limit и same-origin checks присутствуют в PR #68.\n- [ ] TODO — усилить до production: оценить KDF (Argon2id), CSRF/revocation/logout, recovery/reset, security audit и тесты.
- [ ] TODO — перенести RTSP credentials из plaintext YAML в защищённое хранилище; миграция, backup, rollback, права и redaction.
- [ ] TODO — завершить системную страницу: диагностика, версии, логи без секретов, обновления и безопасный перезапуск.
- [ ] TODO — проверить мобильный и desktop интерфейс в браузерах.

### Clean-install identity — только WallVision
- [ ] IN PROGRESS — убрать старые имена пользователя/группы, unit/socket aliases, package Provides/Breaks/Replaces, старые env fallback, пути конфигурации и migration helper.
- [ ] TODO — проверить все файлы, тесты, scripts, docs и CI на отсутствие операционного наследия старого имени.
- [ ] TODO — проверить чистую установку на Raspberry Pi OS Trixie ARM64; миграция старой системы не предусмотрена.

### Сеть — встроенные и USB адаптеры
Связанная задача: [#71 NetworkManager](https://github.com/Shnyak/wallvision/issues/71).
- [x] DONE — read-only inventory перечисляет все NetworkManager устройства, включая дополнительные USB/виртуальные Ethernet и Wi-Fi; показывает MAC, driver, IPv4/IPv6, gateway и SSID активного Wi-Fi; сканирование привязано к явно выбранному Wi-Fi интерфейсу. Добавлены unit-тесты проверки имени интерфейса и точного выбора Wi-Fi адаптера. Проверено CI на commit `fcd93663`: Rust tests, native pipeline, FFmpeg/DRM renderer, fmt, clippy и все три package targets прошли в runs [47511709179](https://github.com/Shnyak/wallvision/actions/runs/47511709179) и [47511713907](https://github.com/Shnyak/wallvision/actions/runs/47511713907). Hardware validation не проводилась; сетевые профили не менялись.
- [ ] TODO — показывать для каждого адаптера стабильную идентификацию: имя интерфейса, MAC, тип/драйвер, link state, активное подключение, IPv4/IPv6, шлюз; для Wi-Fi — SSID, сигнал и безопасность.
- [ ] TODO — независимо настраивать каждый адаптер; операции должны быть привязаны к выбранному интерфейсу, а не к порядку обнаружения.
- [ ] TODO — сканировать Wi-Fi на выбранном адаптере, подключать и хранить несколько сетей с приоритетами.
- [ ] TODO — DHCP и статический IP для каждого интерфейса.
- [ ] TODO — отображать маршруты, default gateway и route metrics при нескольких активных подключениях.
- [ ] TODO — сканировать камеры по выбранному интерфейсу/подсети; поддержать дополнительные CIDR и несколько подсетей.
- [ ] TODO — создать узкий root-owned network broker: фиксированные операции, typed input, peer UID validation для пользователя `wallvision`, без shell и секретов в логах.
- [ ] TODO — реализовать транзакцию сетевого изменения с таймером rollback; подтверждать новую связь из Web Manager до commit.
- [ ] TODO — сохранить Ethernet recovery; не использовать непроверенный /usr/local/sbin/regmon02-wifi-connect и не выдавать Web Manager широкие sudo/polkit права.
- [ ] TODO — аппаратно проверить несколько USB адаптеров одновременно: scan/connect/reconnect, DHCP/static, route metrics, неверный пароль, rollback и восстановление доступа.

### Проброс камер / NAT / firewall
- [ ] TODO — добавить отдельный подраздел «Проброс камер» в сетевые настройки.
- [ ] TODO — включение/выключение только явно; по умолчанию выключено. Обнаружение/добавление камеры не включает проброс автоматически.
- [ ] TODO — выбор камеры, входного/целевого интерфейсов, протокола и портов; валидация диапазонов и конфликтов.
- [ ] TODO — отдельно показывать NAT port forwarding, маршрутизацию между интерфейсами и собственное RTSP-воспроизведение WallVision.
- [ ] TODO — применять firewall/NAT только через узкий privileged broker; не раскрывать credentials и RTSP URL с userinfo.
- [ ] TODO — таймер rollback, подтверждение применения и безопасное удаление правил.
- [ ] TODO — проверить отсутствие случайного открытия камер в интернет и побочных изменений других интерфейсов.
- [ ] TODO — документировать ограничения NAT, hairpin NAT, IPv4/IPv6, CGNAT и внешнего маршрутизатора.
- [ ] TODO — аппаратно проверить включение/выключение, привязку интерфейсов, конфликты портов и rollback.

### Matter Bridge — универсальный, не HA-only
Связанная задача: [#67](https://github.com/Shnyak/wallvision/issues/67). Архитектура: [docs/MATTER_BRIDGE.md](docs/MATTER_BRIDGE.md).
- [ ] TODO — пересмотреть endpoint layout: Aggregator endpoint, bridged endpoints панелей, отдельный endpoint экрана.
- [ ] TODO — постоянное хранение соответствия WallVision panel ID ↔ Matter endpoint ID; ID не должны сдвигаться при изменении набора панелей.
- [ ] TODO — проверить Descriptor и Bridged Device Basic Information clusters, UniqueID, reachability и уведомления об изменениях.
- [ ] TODO — зафиксировать точную версию rs-matter; runtime за отдельной opt-in Cargo feature, выключенной в default build. Пока rs-matter dependency/runtime не добавлялись.
- [ ] TODO — собрать Linux ARM64 Matter accessory PoC на Raspberry Pi OS Trixie 64-bit.
- [ ] TODO — реализовать On/Off handlers панелей и экрана через typed Core adapter.
- [ ] TODO — настроить реальный Linux mDNS (Avahi/resolve после проверки Bookworm/Trixie), multicast и работу при нескольких интерфейсах.
- [ ] TODO — реализовать QR/manual pairing и commissioning напрямую в WallVision.
- [ ] TODO — сохранять fabrics/operational credentials между перезапусками; права, backup/restore и явный factory reset.
- [ ] TODO — проверить discovery/commissioning независимым Matter controller/tool, не только HA.
- [ ] TODO — Multi-Admin: второй controller/fabric, синхронизация и управление с обоих.
- [ ] TODO — добавить Web Manager controls: enable/disable, pairing, QR/manual code, endpoints, fabrics, status и revoke.
- [ ] TODO — доказать, что Matter/mDNS failure не останавливает камеры, Core API и Web Manager.
- [ ] TODO — измерить CPU/RAM на Pi 3 B+ (1 GB) и влияние на 10 камер.
- [ ] TODO — составить фактическую compatibility matrix Apple Home, Google Home, SmartThings, HA и Alice/Yandex только для поддерживаемых clusters/device types.
- [ ] TODO — Matter Camera/video оставить отдельной будущей фазой; RTSP URL сам по себе не Matter Camera.

## P1 — интеграции и системные функции
- [ ] TODO — завершить Home Assistant integration поверх общего Core API, без дублирования бизнес-логики.
- [ ] TODO — завершить HDMI-CEC: ACTIVE_SOURCE/INACTIVE_SOURCE, проверить поведение с ТВ и приставкой.
- [ ] TODO — boot screen policy, display power, last state и взаимодействие с CEC; тест без Waveshare.
- [ ] TODO — необязательный Waveshare touchscreen UI; Web Manager должен работать без дисплея.
- [ ] TODO — проверить все сценарии headless режима.

## P1 — видеостена и производительность
- [ ] TODO — проверить fullscreen на main/first stream, возврат к панели и переключения.
- [ ] TODO — проверить RTSP 404/paused/errors и отсутствие декодирования неактивных камер.
- [ ] TODO — проверить hardware decoder slots и software fallback; не приравнивать число камер к HW decoder count.
- [ ] TODO — измерить 10 камер на RegMon01 и масштабирование выше 10: CPU/RAM/FPS/bitrate.
- [ ] TODO — проверить KMS atomic commit/presentation counters и случай decoded frames при 0 presented frames.
- [ ] TODO — завершить grid editor preview и квадратную раскладку 16×16, если остаётся в утверждённом UI scope.

## P1 — WallVision Monitor / RegMon02
Репозиторий: [wallvision-monitor](https://github.com/Shnyak/wallvision-monitor), [PR #9](https://github.com/Shnyak/wallvision-monitor/pull/9), [Issue #10](https://github.com/Shnyak/wallvision-monitor/issues/10).
- [ ] TODO — довести production installer: preflight/backup/rollback/uninstall groundwork уже есть в PR #9; остаются тесты повторной установки, проверка всех отказов и hardware validation.
- [ ] TODO — получить исходник legacy Wi-Fi helper, провести аудит и заменить безопасным решением.
- [ ] TODO — стабильное определение Waveshare touchscreen вместо предположения /dev/input/event0.
- [ ] TODO — проверить Bookworm armhf/arm64 и Trixie arm64; RegMon02 целевой образ — Trixie 64-bit Lite.
- [ ] TODO — пакет/release workflow без Docker и с checksum.
- [ ] TODO — чистая установка на запасную SD, update, rollback, uninstall, reboot и восстановление сети.
- [ ] TODO — отдельно проверить Waveshare touchscreen; headless установка не должна зависеть от дисплея.

## P2 — релиз и поддержка
- [x] DONE — CI package matrix Bookworm armhf/arm64 и Trixie arm64 проходит для WallVision HEAD 76ef991b.\n- [ ] TODO — release workflow, публикация воспроизводимых .deb и SHA256SUMS; проверка Cargo.lock/cargo test --locked.
- [ ] TODO — проверить Cargo.lock и cargo test --locked в release workflow.
- [ ] TODO — release notes, install/upgrade/rollback guide и checksums.
- [ ] TODO — обновить документацию API, Web Manager, сети, Matter, HA и CEC.
- [ ] TODO — финальный acceptance test на запасной SD RegMon02; только после него комплект считается готовым к пользовательской проверке.

## Журнал выполненных задач

Формат: YYYY-MM-DDTHH:MM:SSZ — DONE — задача — commit/PR — проверка и результат.

2026-12-05T10:40:15Z — DONE — создан единый TODO.md с правилами статусов, приоритетами, сетевым/USB/NAT backlog, Matter, Web Manager, Monitor и журналом — [commit 7477bc9](https://github.com/Shnyak/wallvision/commit/7477bc9c56f6e525d66547c32a5e0d08e92874ee) — файл создан в рабочей ветке; содержимое проверено чтением через GitHub API. CI файла документации отдельно не запускался.

2026-12-05T10:50:47Z — DONE — синхронизирован верхний статус TODO с фактическим PR/CI; зафиксированы частичные реализации Web Manager, ONVIF, auth, NetworkManager, Matter и Monitor без ложного закрытия незавершённых задач — проверены GitHub PR metadata, CI job conclusions и связанные Issues. Документационный commit: [e65b0072](https://github.com/Shnyak/wallvision/commit/e65b0072c5c708fda7ee1613b180a7849d4baf83); CI для него запущен. Аппаратная проверка не проводилась.

2026-12-05T11:11:59Z — IN PROGRESS — добавлены unit-тесты валидации имени сетевого интерфейса и выбора точного Wi-Fi адаптера; TODO синхронизирован с USB inventory — [commit aefa8aa8](https://github.com/Shnyak/wallvision/commit/aefa8aa831f63b303ccd3d90f53de32f25ab7b1b), последующая коррекция UTC/CI статуса — [commit 2e7e0c02](https://github.com/Shnyak/wallvision/commit/2e7e0c02103416842d3d99d4817c5f1007c0c55b) — CI новых commits отменён последующими push; fixture correction ниже.

2026-12-05T11:12:35Z — IN PROGRESS — исправлен тестовый fixture: literal `\\n` заменён на реальные переводы строк — [commit c212b98](https://github.com/Shnyak/wallvision/commit/c212b98f79b1bcf1ef6e9cfebd9ea3720a2a748d) — CI runs 47513292225 и 47513295008 завершились FAILURE на `cargo fmt --check`; исходный код форматирования исправляется следующим commit. Hardware validation не проводилась.


2026-12-05 — IN PROGRESS — начато устранение старой системной идентичности и переход на чистую установку WallVision; пакетные изменения пока staged и не включены в branch. CI для этих изменений ещё не запускался.
