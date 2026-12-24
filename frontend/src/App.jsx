import { useEffect, useMemo, useState } from "react";

const numberFormatter = new Intl.NumberFormat("ru-RU");

function formatDate(value) {
  if (!value) return "нет данных";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getDefaultSelectedColumns(config) {
  return config.columns.filter((column) => column.searchable).map((column) => column.key);
}

export default function App() {
  const [config, setConfig] = useState(null);
  const [configError, setConfigError] = useState("");
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState("all");
  const [selectedColumns, setSelectedColumns] = useState([]);
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [dataError, setDataError] = useState("");
  const [loadingConfig, setLoadingConfig] = useState(true);
  const [loadingData, setLoadingData] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    async function loadConfig() {
      try {
        const response = await fetch("/api/config/", { signal: controller.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        setConfig(payload);
        setScope(payload.default_search_scope);
        setSelectedColumns(getDefaultSelectedColumns(payload));
      } catch (error) {
        if (error.name !== "AbortError") {
          setConfigError("Не удалось загрузить настройки. Запущен ли Django-сервер?");
        }
      } finally {
        if (!controller.signal.aborted) setLoadingConfig(false);
      }
    }
    loadConfig();
    return () => controller.abort();
  }, []);

  const selectedColumnsKey = selectedColumns.join("|");

  useEffect(() => {
    if (!config) return undefined;
    const controller = new AbortController();

    async function loadRows() {
      setLoadingData(true);
      setDataError("");
      try {
        const params = new URLSearchParams({
          q: query,
          search_scope: scope,
          page: String(page),
        });
        if (scope === "columns" && selectedColumnsKey) {
          params.set("columns", selectedColumnsKey.split("|").join(","));
        }
        const response = await fetch(`/api/records/?${params}`, { signal: controller.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        setData(await response.json());
      } catch (error) {
        if (error.name !== "AbortError") setDataError("Не удалось загрузить строки таблицы.");
      } finally {
        if (!controller.signal.aborted) setLoadingData(false);
      }
    }

    loadRows();
    return () => controller.abort();
  }, [config, query, scope, page, selectedColumnsKey]);

  const searchableColumns = useMemo(
    () => (config?.columns ?? []).filter((column) => column.searchable),
    [config],
  );
  const visibleColumns = data?.columns ?? [];
  const pageSize = data?.page_size ?? config?.page_size ?? 25;
  const totalPages = Math.max(1, Math.ceil((data?.count ?? 0) / pageSize));
  const firstRow = data?.count ? (page - 1) * pageSize + 1 : 0;
  const lastRow = Math.min(page * pageSize, data?.count ?? 0);

  function submitSearch(event) {
    event.preventDefault();
    setQuery(input.trim());
    setPage(1);
  }

  function resetSearch() {
    setInput("");
    setQuery("");
    setPage(1);
    setScope(config?.default_search_scope ?? "all");
    setSelectedColumns(config ? getDefaultSelectedColumns(config) : []);
  }

  function toggleColumn(key) {
    setSelectedColumns((current) =>
      current.includes(key) ? current.filter((item) => item !== key) : [...current, key],
    );
    setPage(1);
  }

  if (loadingConfig) {
    return <main className="state-screen">Загрузка настроек…</main>;
  }

  if (configError) {
    return <main className="state-screen error">{configError}</main>;
  }

  const tableTitle = config?.table.title ?? "База данных";

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">Копия данных из MS Access</p>
          <h1>{tableTitle}</h1>
          <p className="subtitle">
            Последнее обновление: {formatDate(config?.last_sync?.finished_at)} ·{" "}
            {numberFormatter.format(config?.last_sync?.rows_count ?? 0)} строк
          </p>
        </div>
        <a className="admin-link" href="/admin/" target="_blank" rel="noreferrer">
          Настройки столбцов →
        </a>
      </header>

      <section className="panel">
        <form className="search-form" onSubmit={submitSearch}>
          <label className="search-field">
            <span>Поиск</span>
            <input
              type="search"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Введите значение для поиска"
              aria-label="Поисковый запрос"
            />
          </label>

          <label className="scope-field">
            <span>Область поиска</span>
            <select
              value={scope}
              onChange={(event) => {
                setScope(event.target.value);
                setPage(1);
              }}
            >
              {(config?.search_scopes ?? []).map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>

          <div className="search-actions">
            <button type="submit" className="primary-button">
              Найти
            </button>
            <button type="button" className="secondary-button" onClick={resetSearch}>
              Сбросить
            </button>
          </div>
        </form>

        {scope === "columns" && (
          <div className="column-picker">
            <p className="picker-title">Столбцы для поиска</p>
            {searchableColumns.length ? (
              <div className="picker-grid">
                {searchableColumns.map((column) => (
                  <label key={column.key} className="picker-item">
                    <input
                      type="checkbox"
                      checked={selectedColumns.includes(column.key)}
                      onChange={() => toggleColumn(column.key)}
                    />
                    <span>{column.title}</span>
                  </label>
                ))}
              </div>
            ) : (
              <p className="hint">В админке не отмечены столбцы для поиска.</p>
            )}
            {selectedColumns.length === 0 && (
              <p className="hint">Если не выбрать столбцы, поиск пойдёт по всем поисковым столбцам.</p>
            )}
          </div>
        )}
      </section>

      <section className="panel table-panel">
        {dataError && <p className="error-banner">{dataError}</p>}
        {!dataError && data?.count === 0 && (
          <p className="empty-banner">По запросу «{data.search.query || "—"}» ничего не найдено.</p>
        )}

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th className="row-number">№</th>
                {visibleColumns.map((column) => (
                  <th key={column.key}>{column.title}</th>
                ))}
              </tr>
            </thead>
            <tbody className={loadingData ? "is-loading" : ""}>
              {(data?.results ?? []).map((row, index) => (
                <tr key={row.id}>
                  <td className="row-number">{(page - 1) * pageSize + index + 1}</td>
                  {visibleColumns.map((column) => (
                    <td key={column.key} title={row.values[column.key]}>
                      {row.values[column.key] || <span className="empty-value">—</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {loadingData && <div className="loading-overlay">Загрузка…</div>}
        </div>

        <footer className="table-footer">
          <span>
            {firstRow}–{lastRow} из {numberFormatter.format(data?.count ?? 0)}
          </span>
          <div className="pager">
            <button
              type="button"
              className="secondary-button"
              disabled={page <= 1 || loadingData}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              ← Назад
            </button>
            <span>
              {page} / {totalPages}
            </span>
            <button
              type="button"
              className="secondary-button"
              disabled={page >= totalPages || loadingData}
              onClick={() => setPage((current) => current + 1)}
            >
              Вперёд →
            </button>
          </div>
        </footer>
      </section>
    </main>
  );
}
