from django.conf import settings

from ..models import SyncLog, TableConfig


def get_active_config(create: bool = True) -> TableConfig | None:
    """Return the table shown on the site, creating a default one if needed."""
    config = TableConfig.objects.filter(is_active=True).order_by("id").first()
    if config:
        return config

    config = TableConfig.objects.order_by("id").first()
    if config:
        return config

    if not create:
        return None

    return TableConfig.objects.create(
        source_table=settings.ACCESS_TABLE,
        title=settings.ACCESS_TABLE,
        is_active=True,
    )


def get_last_successful_sync(table_name: str) -> SyncLog | None:
    return (
        SyncLog.objects.filter(table_name=table_name, status="success")
        .order_by("-finished_at")
        .first()
    )
