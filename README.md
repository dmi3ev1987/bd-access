# Доступ к таблице MS Access через Django + React

Сервис читает таблицу из `Database_QM.accdb`, хранит её копию в SQLite (или PostgreSQL), показывает данные в React-таблице и позволяет искать по всем или только по выбранным столбцам. Отображаемые и поисковые столбцы настраиваются в Django-админке.

По умолчанию используется таблица Access **«СИ»** (4672 строки, 33 столбца). В файле также есть таблицы `Ответственные`, `Отделы`, `Поверители`, `Подробная информация о поверителе`, `Статусы`, `Тип СИ`, `Типы измерений`, `Типы учета`, `Уч_записи`, `Участки`.

## Что реализовано

- копирование данных из ACCDB в БД сайта командой `python manage.py sync_access`;
- ежедневное обновление в 00:00 через cron;
- админка Django: выбор таблицы, видимых столбцов, поисковых столбцов, режима поиска и размера страницы;
- REST API: `/api/config/` и `/api/records/`;
- React-страница: поиск, выбор области поиска, выбор конкретных столбцов, постраничная навигация;
- журнал синхронизации в админке;
- SQLite по умолчанию, PostgreSQL через переменные окружения.

## Установка

### 1. Backend

```bash
cd /home/andre/dev/bd-access
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Установите утилиты для чтения ACCDB:

```bash
sudo apt-get update
sudo apt-get install -y mdbtools
```

Если `mdbtools` установлен в нестандартном месте, задайте в `.env`:

```env
MDBTOOLS_BIN_DIR=/path/to/mdbtools/bin
MDBTOOLS_LIBRARY_DIR=/path/to/mdbtools/lib
```

Логин/пароль Access (`Admin` / `3333`) заданы в `.env`, но `mdbtools` читает незашифрованный ACCDB без авторизации. Если файл защищён паролем на уровне базы, откройте его в Access и сохраните незашифрованную копию.

Примените миграции, создайте администратора и выполните первую синхронизацию:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py sync_access
```

> В репозитории уже лежит `db.sqlite3` с копией данных на момент создания проекта, но ежедневный cron всё равно необходим для актуальности.

Запуск backend:

```bash
python manage.py runserver 0.0.0.0:8000
```

### 2. Frontend

Нужен Node.js **20.19+** или **22.12+**.

Для разработки:

```bash
cd frontend
npm install
npm run dev
```

Откройте <http://localhost:5173>. Vite проксирует `/api` на `http://localhost:8000`.

Для production-сборки:

```bash
cd frontend
npm install
npm run build
```

После сборки Django сам отдаёт React-приложение по адресу <http://localhost:8000/>.

## Админка

Откройте <http://localhost:8000/admin/> и войдите под пользователем, созданным через `createsuperuser`.

Разделы:

- **Настройки таблиц** — активная таблица, заголовок, режим поиска по умолчанию, размер страницы. Внутри таблицы через inline редактируются столбцы.
- **Столбцы** — `Отображать на странице` и `Использовать для поиска`, а также порядок и подпись.
- **Журнал синхронизации** — результат каждого копирования.
- **Строки данных** — только для просмотра.

Доступные режимы поиска:

| Значение | Описание |
| --- | --- |
| `all` | по всем столбцам таблицы |
| `searchable` | по столбцам, отмеченным в админке |
| `visible` | по отображаемым столбцам |
| `columns` | по столбцам, выбранным пользователем на странице |

В админке можно изменить исходную таблицу в поле **Таблица в Access** и нажать действие **Синхронизировать выбранные таблицы из Access**.

## Ежедневное обновление в 00:00

Установите cron:

```bash
chmod +x scripts/install_cron.sh
PROJECT_DIR=/home/andre/dev/bd-access \
PYTHON_BIN=/home/andre/dev/bd-access/.venv/bin/python \
./scripts/install_cron.sh
```

Скрипт добавит строку из `crontab.example`. Проверить можно так:

```bash
crontab -l
```

Обновление можно запускать и вручную:

```bash
python manage.py sync_access
python manage.py sync_access --table "СИ"
```

Команда блокируется от параллельного запуска через `.access_sync.lock`, пишет результат в `SyncLog` и заменяет строки таблицы в одной транзакции.

## PostgreSQL

По умолчанию используется `db.sqlite3`. Для PostgreSQL заполните блок в `.env`:

```env
POSTGRES_DB=bd_access
POSTGRES_USER=bd_access
POSTGRES_PASSWORD=secret
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

Затем:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py sync_access
```

Можно также использовать `DATABASE_URL=postgres://user:password@host:5432/dbname`.

## API

### `GET /api/config/`

Возвращает заголовок таблицы, список столбцов с флагами `visible` / `searchable`, режим поиска по умолчанию, размер страницы и время последней синхронизации.

### `GET /api/records/`

Параметры:

- `q` — поисковый запрос;
- `search_scope` — `all`, `searchable`, `visible` или `columns`;
- `columns` — список столбцов через запятую (используется при `search_scope=columns`);
- `page` — номер страницы;
- `page_size` — размер страницы (до 200).

Пример:

```bash
curl 'http://localhost:8000/api/records/?q=HOLEX&search_scope=columns&columns=%D0%9D%D0%B0%D0%B8%D0%BC%D0%B5%D0%BD%D0%BE%D0%B2%D0%B0%D0%BD%D0%B8%D0%B5'
```

Ответ содержит `count`, `next`, `previous`, `page_size`, `columns`, `search` и `results[].values`.

## Структура

```text
config/                 Django settings, URLs, WSGI/ASGI
access_data/
  api.py                REST API
  admin.py              настройки столбцов в админке
  models.py             TableConfig, ColumnConfig, AccessRow, SyncLog
  management/commands/sync_access.py
  services/access_reader.py   обёртка над mdbtools
frontend/               React + Vite
scripts/install_cron.sh
crontab.example
Database_QM.accdb       исходный файл MS Access
db.sqlite3              зеркало данных
```

## Возможные проблемы

- **`Не найдена утилита mdb-export`** — установите `mdbtools` или задайте `MDBTOOLS_BIN_DIR`.
- **Таблица не найдена** — проверьте точное имя в Access; команда `mdb-tables -1 Database_QM.accdb` показывает все таблицы.
- **После изменения флагов в админке ничего не поменялось** — перезагрузите страницу; API читает настройки на каждый запрос, кэш отсутствует.
- **Данные не обновились** — проверьте `crontab -l` и `logs/sync_access.log`.
- **`Cannot find module .../rolldown-binding...`** при сборке фронтенда — выполните `npm install --include=optional` в каталоге `frontend/`.
