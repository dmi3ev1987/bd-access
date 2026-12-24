from django.contrib import admin, messages
from django.core.management import call_command

from .models import AccessRow, ColumnConfig, SyncLog, TableConfig


class ColumnConfigInline(admin.TabularInline):
    model = ColumnConfig
    extra = 0
    fields = ("position", "name", "title", "visible", "searchable")
    ordering = ("position", "id")


@admin.register(TableConfig)
class TableConfigAdmin(admin.ModelAdmin):
    list_display = ("__str__", "source_table", "is_active", "default_search_scope", "page_size", "last_sync")
    list_editable = ("is_active", "default_search_scope", "page_size")
    search_fields = ("source_table", "title")
    inlines = [ColumnConfigInline]
    actions = ["sync_selected_tables"]

    fieldsets = (
        (None, {"fields": ("source_table", "title", "is_active")}),
        ("Отображение и поиск", {"fields": ("default_search_scope", "page_size")}),
    )

    @admin.display(description="Последняя синхронизация")
    def last_sync(self, obj):
        log = SyncLog.objects.filter(table_name=obj.source_table, status="success").order_by("-finished_at").first()
        if not log:
            return "—"
        return f"{log.finished_at:%d.%m.%Y %H:%M}, строк: {log.rows_count}"

    @admin.action(description="Синхронизировать выбранные таблицы из Access")
    def sync_selected_tables(self, request, queryset):
        for config in queryset:
            try:
                call_command("sync_access", table=config.source_table)
                self.message_user(request, f"Таблица «{config}» обновлена.", level=messages.SUCCESS)
            except Exception as exc:  # surfaced to admin as an error message
                self.message_user(request, f"Ошибка «{config}»: {exc}", level=messages.ERROR)


@admin.register(ColumnConfig)
class ColumnConfigAdmin(admin.ModelAdmin):
    list_display = ("__str__", "table", "name", "visible", "searchable", "position")
    list_editable = ("visible", "searchable", "position")
    list_filter = ("table", "visible", "searchable")
    search_fields = ("name", "title", "table__source_table")


@admin.register(SyncLog)
class SyncLogAdmin(admin.ModelAdmin):
    list_display = ("table_name", "status", "rows_count", "started_at", "finished_at")
    list_filter = ("status", "table_name")
    readonly_fields = ("table_name", "status", "rows_count", "source_path", "source_size", "source_mtime", "error", "started_at", "finished_at")

    def has_add_permission(self, request):
        return False


@admin.register(AccessRow)
class AccessRowAdmin(admin.ModelAdmin):
    list_display = ("id", "table", "created_at")
    list_filter = ("table",)
    search_fields = ("search_text",)
    readonly_fields = ("table", "data", "search_text", "created_at")

    def has_add_permission(self, request):
        return False
