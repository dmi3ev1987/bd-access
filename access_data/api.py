"""Read-only JSON API used by the React frontend."""

from django.db.models import Q
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AccessRow, TableConfig
from .services.configuration import get_active_config, get_last_successful_sync


def _serialize_column(column) -> dict:
    return {
        "key": column.name,
        "title": column.display_title,
        "visible": column.visible,
        "searchable": column.searchable,
        "position": column.position,
    }


class ConfigView(APIView):
    """Columns and defaults configured in Django admin."""

    def get(self, request):
        config = get_active_config(create=True)
        if config is None:
            return Response({"detail": "Не настроена таблица для отображения."}, status=503)

        columns = list(config.columns.all())
        last_sync = get_last_successful_sync(config.source_table)
        return Response(
            {
                "table": {
                    "key": config.source_table,
                    "title": config.display_title,
                },
                "columns": [_serialize_column(column) for column in columns],
                "default_search_scope": config.default_search_scope,
                "search_scopes": [
                    {"value": value, "label": label} for value, label in TableConfig.SEARCH_SCOPES
                ],
                "page_size": config.page_size,
                "last_sync": {
                    "finished_at": last_sync.finished_at.isoformat() if last_sync else None,
                    "rows_count": last_sync.rows_count if last_sync else 0,
                },
            }
        )


class RecordsPagination(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 200


class RecordsView(APIView):
    """Paginated rows with full-text or column-restricted search."""

    def get(self, request):
        config = get_active_config(create=True)
        if config is None:
            return Response({"detail": "Не настроена таблица для отображения."}, status=503)

        columns = list(config.columns.all())
        allowed_columns = {column.name for column in columns}
        visible_columns = [column for column in columns if column.visible]
        searchable_columns = [column.name for column in columns if column.searchable]

        query = request.query_params.get("q", "").strip()
        scope = request.query_params.get("search_scope") or config.default_search_scope
        valid_scopes = {value for value, _label in TableConfig.SEARCH_SCOPES}
        if scope not in valid_scopes:
            scope = config.default_search_scope

        requested_columns = [
            name.strip()
            for name in request.query_params.get("columns", "").split(",")
            if name.strip() in allowed_columns
        ]

        queryset = AccessRow.objects.filter(table=config)
        search_columns: list[str] = []

        if query:
            if scope == "all":
                queryset = queryset.filter(search_text__icontains=query)
            else:
                if scope == "searchable":
                    search_columns = searchable_columns
                elif scope == "visible":
                    search_columns = [column.name for column in visible_columns]
                else:  # scope == "columns"
                    search_columns = requested_columns or searchable_columns

                if search_columns:
                    column_query = Q()
                    for name in search_columns:
                        column_query |= Q(**{f"data__{name}__icontains": query})
                    queryset = queryset.filter(column_query)

        paginator = RecordsPagination()
        paginator.page_size = config.page_size
        page = paginator.paginate_queryset(queryset, request, view=self)

        visible_keys = [column.name for column in visible_columns]
        if page is None:
            results = []
        else:
            results = [
                {
                    "id": row.id,
                    "values": {key: row.data.get(key, "") for key in visible_keys},
                }
                for row in page
            ]

        response = paginator.get_paginated_response(results)
        response.data["page_size"] = paginator.page_size
        response.data["search"] = {
            "query": query,
            "scope": scope,
            "columns": search_columns if scope != "all" else [],
        }
        response.data["columns"] = [_serialize_column(column) for column in visible_columns]
        return response
