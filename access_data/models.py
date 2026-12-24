from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class TableConfig(models.Model):
    """Admin-managed settings for one mirrored Access table."""

    SEARCH_SCOPES = [
        ("all", "По всем столбцам таблицы"),
        ("searchable", "По столбцам, отмеченным как поисковые"),
        ("visible", "По отображаемым столбцам"),
        ("columns", "По выбранным на странице столбцам"),
    ]

    source_table = models.CharField("Таблица в Access", max_length=255, unique=True)
    title = models.CharField("Заголовок на сайте", max_length=255, blank=True)
    is_active = models.BooleanField("Активная таблица", default=True)
    default_search_scope = models.CharField(
        "Поиск по умолчанию",
        max_length=20,
        choices=SEARCH_SCOPES,
        default="all",
    )
    page_size = models.PositiveIntegerField(
        "Строк на странице",
        default=25,
        validators=[MinValueValidator(5), MaxValueValidator(200)],
    )
    columns_json = models.JSONField("Столбцы последней синхронизации", default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Настройка таблицы"
        verbose_name_plural = "Настройки таблиц"
        ordering = ["id"]

    def __str__(self):
        return self.title or self.source_table

    @property
    def display_title(self):
        return self.title or self.source_table


class ColumnConfig(models.Model):
    """Display/search flags for each column of a mirrored Access table."""

    table = models.ForeignKey(TableConfig, on_delete=models.CASCADE, related_name="columns")
    name = models.CharField("Имя столбца в Access", max_length=255)
    title = models.CharField("Подпись на сайте", max_length=255, blank=True)
    visible = models.BooleanField("Отображать на странице", default=True)
    searchable = models.BooleanField("Использовать для поиска", default=True)
    position = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Столбец"
        verbose_name_plural = "Столбцы"
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["table", "name"], name="unique_column_per_table"),
        ]

    def __str__(self):
        return self.title or self.name

    @property
    def display_title(self):
        return self.title or self.name


class AccessRow(models.Model):
    """One row copied from the Access table. Values are kept as text/JSON."""

    table = models.ForeignKey(TableConfig, on_delete=models.CASCADE, related_name="rows")
    data = models.JSONField("Значения столбцов", default=dict)
    search_text = models.TextField("Поисковый текст", blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Строка данных"
        verbose_name_plural = "Строки данных"
        ordering = ["id"]
        indexes = [
            models.Index(fields=["table", "id"], name="accessrow_table_id_idx"),
        ]

    def __str__(self):
        return f"{self.table.source_table}: row {self.pk}"


class SyncLog(models.Model):
    """History of copy operations from Access to the site database."""

    STATUS_CHOICES = [
        ("running", "Выполняется"),
        ("success", "Успешно"),
        ("error", "Ошибка"),
    ]

    table_name = models.CharField("Таблица Access", max_length=255)
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default="running")
    rows_count = models.PositiveIntegerField("Скопировано строк", default=0)
    source_path = models.CharField("Путь к файлу", max_length=1024, blank=True)
    source_size = models.BigIntegerField("Размер файла, байт", default=0)
    source_mtime = models.DateTimeField("Изменён файл", null=True, blank=True)
    error = models.TextField("Ошибка", blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Журнал синхронизации"
        verbose_name_plural = "Журнал синхронизации"
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.table_name}: {self.get_status_display()} ({self.started_at:%d.%m.%Y %H:%M})"
