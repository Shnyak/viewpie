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

## Текущий статус
- Рабочая ветка: feature/web-manager-matter.
- Основной PR: [#68](https://github.com/Shnyak/wallvision/pull/68), Draft, не слит.
- Последний commit: [2867078](https://github.com/Shnyak/wallvision/commit/2867078af64d25aaf4df336e5bdeb3d696e054bc).
- CI: [run 47510108288](https://github.com/Shnyak/wallvision/actions/runs/47510108288) — на последней проверке ещё выполнял установку системных зависимостей; результат не подтверждён.
- Проверка на RegMon02/запасной SD: не проводилась.
- Готовый установочный комплект: не готов.

## P0 — обязательное для завершения текущего проекта

### CI и текущая ветка
- [ ] IN PROGRESS — дождаться CI для commit 2867078; проверить unit tests, native pipeline, FFmpeg/DRM renderer, fmt и clippy.
- [ ] TODO — при ошибке CI изучить логи, исправить причину и повторить запуск.
- [ ] TODO — записать SHA и полный результат успешного CI в журнал.

### Web Manager
Связанные задачи: [#70 ONVIF](https://github.com/Shnyak/wallvision/issues/70), [#72 редакторы](https://github.com/Shnyak/wallvision/issues/72), [#73 безопасность](https://github.com/Shnyak/wallvision/issues/73).
- [ ] TODO — завершить визуальный редактор камер и панелей: grid, слоты, порядок, валидация, сохранение.
- [ ] TODO — проверить ONVIF discovery, Digest auth, получение профилей и RTSP URI на реальных камерах разных производителей.
- [ ] TODO — реализовать перечисление каналов NVR, включая нужные vendor-specific адаптеры.
- [ ] TODO — проверить ограничения WS-Security UsernameToken и нестандартной ONVIF-аутентификации.
- [ ] TODO — завершить мастер-пароль, bootstrap, сессии, rate limit и безопасное восстановление доступа.
- [ ] TODO — перенести RTSP credentials из plaintext YAML в защищённое хранилище; миграция, backup, rollback, права и redaction.
- [ ] TODO — завершить системную страницу: диагностика, версии, логи без секретов, обновления и безопасный перезапуск.
- [ ] TODO — проверить мобильный и desktop интерфейс в браузерах.

### Сеть — встроенные и USB адаптеры
Связанная задача: [#71 NetworkManager](https://github.com/Shnyak/wallvision/issues/71).
- [ ] TODO — обнаруживать все интерфейсы NetworkManager, включая несколько одновременных USB Ethernet и USB Wi-Fi адаптеров.
- [ ] TODO — показывать для каждого адаптера стабильную идентификацию: имя интерфейса, MAC, тип/драйвер, link state, активное подключение, IPv4/IPv6, шлюз; для Wi-Fi — SSID, сигнал и безопасность.
- [ ] TODO — независимо настраивать каждый адаптер; операции должны быть привязаны к выбранному интерфейсу, а не к порядку обнаружения.
- [ ] TODO — сканировать Wi-Fi на выбранном адаптере, подключать и хранить несколько сетей с приоритетами.
- [ ] TODO — DHCP и статический IP для каждого интерфейса.
- [ ] TODO — отображать маршруты, default gateway и route metrics при нескольких активных подключениях.
- [ ] TODO — сканировать камеры по выбранному интерфейсу/подсети; поддержать дополнительные CIDR и несколько подсетей.
- [ ] TODO — создать узкий root-owned network broker: фиксированные операции, typed input, peer UID validation, без shell и секретов в логах.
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
- [ ] TODO — зафиксировать точную версию rs-matter; runtime за отдельной opt-in Cargo feature, выключенной в default build.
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
- [ ] TODO — production installer: preflight, backup, rollback, uninstall и повторная установка.
- [ ] TODO — получить исходник legacy Wi-Fi helper, провести аудит и заменить безопасным решением.
- [ ] TODO — стабильное определение Waveshare touchscreen вместо предположения /dev/input/event0.
- [ ] TODO — проверить Bookworm armhf/arm64 и Trixie arm64; RegMon02 целевой образ — Trixie 64-bit Lite.
- [ ] TODO — пакет/release workflow без Docker и с checksum.
- [ ] TODO — чистая установка на запасную SD, update, rollback, uninstall, reboot и восстановление сети.
- [ ] TODO — отдельно проверить Waveshare touchscreen; headless установка не должна зависеть от дисплея.

## P2 — релиз и поддержка
- [ ] TODO — матрица сборки Debian Bookworm armhf/arm64 и Trixie arm64; воспроизводимые .deb.
- [ ] TODO — проверить Cargo.lock и cargo test --locked в release workflow.
- [ ] TODO — release notes, install/upgrade/rollback guide и checksums.
- [ ] TODO — обновить документацию API, Web Manager, сети, Matter, HA и CEC.
- [ ] TODO — финальный acceptance test на запасной SD RegMon02; только после него комплект считается готовым к пользовательской проверке.

## Журнал выполненных задач

Формат: YYYY-MM-DDTHH:MM:SSZ — DONE — задача — commit/PR — проверка и результат.

2026-12-05T10:40:15Z — DONE — создан единый TODO.md с правилами статусов, приоритетами, сетевым/USB/NAT backlog, Matter, Web Manager, Monitor и журналом — [commit 7477bc9](https://github.com/Shnyak/wallvision/commit/7477bc9c56f6e525d66547c32a5e0d08e92874ee) — файл создан в рабочей ветке; содержимое проверено чтением через GitHub API. CI файла документации отдельно не запускался.
