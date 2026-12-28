
<img width="1672" height="941" alt="VPS Bill" src="https://github.com/user-attachments/assets/c000b706-798a-45d3-84d7-013b9779453d" />

# VPS Bill

**Self-hosted Telegram-бот для управления VPS, учёта расходов, контроля сроков оплаты и мониторинга доступности серверов.**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://github.com/flu-ghsh/vps-bill/blob/main/LICENSE)
[![GitHub Release](https://img.shields.io/github/v/release/flu-ghsh/vps-bill)](https://github.com/flu-ghsh/vps-bill/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-supported-blue?logo=docker&logoColor=white)](https://www.docker.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

## 🚀 Возможности

### 🖥 Управление VPS

- учёт серверов, хостеров, стран, назначений, тегов и заметок;
- поддержка IPv4, IPv6 и DNS-имён;
- основной и дополнительный IP-адрес;
- ссылки на личные кабинеты хостеров;
- архив, корзина и редактируемые справочники.

### 💳 Финансы

- стоимость аренды, различные валюты и периоды оплаты;
- история платежей и аналитика расходов;
- общие балансы хостеров и прогноз исчерпания средств;
- учёт стоимости смены IP-адресов;
- напоминания об оплате и ежемесячные отчёты.

### 📡 Мониторинг

- проверка доступности через ICMP, TCP и Auto;
- независимый мониторинг двух адресов сервера;
- поддержка адресов NetBird, Tailscale и других VPN-сетей;
- отслеживание изменений IP у DNS-имён;
- уведомления о недоступности и восстановлении серверов.

### ⚙️ Интерфейс и администрирование

- интерактивные меню, Rich Messages и Premium Emoji;
- поддержка SOCKS5-прокси;
- локальное хранение данных в SQLite;
- резервное копирование и восстановление;
- обновления через GitHub Releases и прямо из Telegram;
- опциональные демо-серверы при первой установке.

## 📦 Установка

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/flu-ghsh/vps-bill/main/install.sh)
```

Установщик запросит Bot Token, Telegram ID, SOCKS5 при необходимости, часовой пояс и предложит добавить демо-серверы.

После установки отправьте боту команду `/start`.

Рабочая директория: `/opt/vps-bill`

## 🛠 Команды

Просмотр логов:

```bash
docker logs -f vps-bill
```

Обновление, резервное копирование и восстановление:

```bash
vps-bill-update
vps-bill-backup
vps-bill-restore
```

Текущая версия:

```bash
cat /opt/vps-bill/current/VERSION
```

## 💾 Данные

```text
База:     /opt/vps-bill/data/billing.db
Backups:  /opt/vps-bill/backups/
Config:   /opt/vps-bill/.env
```

Все данные хранятся на вашем сервере и сохраняются при обновлении приложения.

## 🔗 GitHub

- [Репозиторий](https://github.com/flu-ghsh/vps-bill)
- [Последняя версия](https://github.com/flu-ghsh/vps-bill/releases/latest)
- [Все релизы](https://github.com/flu-ghsh/vps-bill/releases)
- [Ошибки и предложения](https://github.com/flu-ghsh/vps-bill/issues)

## 📄 Лицензия

MIT

Если проект оказался полезным, поставьте ⭐ на GitHub!

---

<p align="center">
  <b>VPS Bill</b><br>
  Ваши серверы. Ваши расходы. Ваш контроль.
</p>
