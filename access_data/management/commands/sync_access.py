"""Copy one table from Database_QM.accdb into the Django database.

Usage:
    python manage.py sync_access
    python manage.py sync_access --table "СИ"
"""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from ...models import AccessRow, ColumnConfig, SyncLog, TableConfig
from ...services.access_reader import export_table, list_tables
from ...services.configuration import get_active_config

try:  # Linux/macOS. On Windows the lock is simply skipped.
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None


class Command(BaseCommand):
    help = "Обновляет копию таблицы MS Access в БД сайта"

    def add_arguments(self, parser):
        parser.add_argument(
            "--table",
            help="Имя таблицы Access. По умолчанию активная таблица из админки или ACCESS_TABLE.",
        )

    def handle(self, *args, **options):
        table_name = options.get("table") or self._configured_table_name()
        source = Path(settings.ACCESS_DB_PATH)
        lock_file = None

        if fcntl:
            lock_file = Path(settings.BASE_DIR) / ".access_sync.lock"
            handle = lock_file.open("a+")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                handle.close()
                self.stdout.write("Синхронизация уже выполняется, пропуск запуска.")
                return
        else:  # pragma: no cover
            handle = None

        log = SyncLog.objects.create(
            table_name=table_name,
            status="running",
            source_path=str(source),
            source_size=source.stat().st_size if source.exists() else 0,
            source_mtime=(
                datetime.fromtimestamp(source.stat().st_mtime, tz=dt_timezone.utc)
                if source.exists()
                else None
            ),
        )

        rows_count = 0
        try:
            if not source.is_file():
                raise CommandError(f"Файл Access не найден: {source}")

            available_tables = list_tables(source)
            if table_name not in available_tables:
                raise CommandError(
                    f"Таблица «{table_name}» не найдена в Access. Доступные: "
                    + ", ".join(available_tables)
                )

            headers, rows = export_table(source, table_name)
            rows_count = self._replace_table(table_name, headers, rows)
            self._vacuum_if_sqlite()
        except Exception as exc:
            log.status = "error"
            log.error = str(exc)
            self.stderr.write(self.style.ERROR(f"Синхронизация не удалась: {exc}"))
            if isinstance(exc, CommandError):
                raise
            raise CommandError(str(exc)) from exc
        else:
            log.status = "success"
            log.rows_count = rows_count
            self.stdout.write(
                self.style.SUCCESS(
                    f"Таблица «{table_name}» обновлена: {rows_count} строк, {len(headers)} столбцов."
                )
            )
        finally:
            log.finished_at = timezone.now()
            log.save(update_fields=["status", "rows_count", "error", "finished_at"])
            if handle is not None:
                fcntl.flock(handle, fcntl.LOCK_UN)
                handle.close()

    @staticmethod
    def _vacuum_if_sqlite() -> None:
        """SQLite grows after delete+insert; VACUUM keeps the mirror compact."""
        if connection.vendor != "sqlite":
            return
        with connection.cursor() as cursor:
            cursor.execute("VACUUM")

    @staticmethod
    def _configured_table_name() -> str:
        config = get_active_config(create=False)
        if config:
            return config.source_table
        return settings.ACCESS_TABLE

    @staticmethod
    def _replace_table(table_name: str, headers: list[str], rows: list[dict[str, str]]) -> int:
        with transaction.atomic():
            config, created = TableConfig.objects.get_or_create(
                source_table=table_name,
                defaults={
                    "title": table_name,
                    "is_active": True,
                    "columns_json": headers,
                },
            )
            if not created and not config.title:
                config.title = table_name

            existing = {column.name: column for column in config.columns.all()}
            for position, name in enumerate(headers):
                column = existing.pop(name, None)
                if column is None:
                    column = ColumnConfig(table=config, name=name, title=name)
                column.position = position
                column.save()

            for stale_column in existing.values():
                stale_column.delete()

            config.columns_json = headers
            config.save()

            AccessRow.objects.filter(table=config).delete()
            access_rows = [
                AccessRow(
                    table=config,
                    data=row,
                    search_text=" ".join(str(value) for value in row.values() if str(value).strip()),
                )
                for row in rows
            ]
            AccessRow.objects.bulk_create(access_rows, batch_size=500)

        return len(rows)
