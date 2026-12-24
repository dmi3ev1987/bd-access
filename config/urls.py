from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path, re_path
from django.views.static import serve

from access_data.api import ConfigView, RecordsView


def spa_index(request):
    index_file = settings.FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file.open("rb"))
    return HttpResponse(
        "Frontend is not built yet. Run `npm install && npm run build` inside "
        "`frontend/`, or start the Vite dev server on http://localhost:5173.",
        content_type="text/plain; charset=utf-8",
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/config/", ConfigView.as_view(), name="api-config"),
    path("api/records/", RecordsView.as_view(), name="api-records"),
    re_path(
        r"^assets/(?P<path>.+)$",
        serve,
        {"document_root": settings.FRONTEND_DIST_DIR / "assets", "show_indexes": False},
    ),
    # Everything that is not an API/admin/static route is handled by React Router.
    re_path(r"^(?!api/|admin/|static/).*$", spa_index),
]
