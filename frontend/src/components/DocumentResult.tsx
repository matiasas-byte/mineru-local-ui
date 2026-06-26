import { useEffect, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Clipboard, Download, ExternalLink, X } from "lucide-react";
import {
  fetchContentList,
  fetchMarkdown,
  fetchPreview,
  fetchResultJson,
  Job,
  jsonUrl,
  markdownUrl,
  originalUrl,
  ResultJson,
  StructuredTable
} from "../api";
import { formatDuration } from "./JobsGrid";
import { ReceiptNormalized } from "./ReceiptNormalized";

type DocumentResultProps = {
  job: Job;
  onClose: () => void;
};

type TabKey = "render" | "markdown" | "plain" | "json" | "tables" | "receipt";

const tabs: { key: TabKey; label: string }[] = [
  { key: "render", label: "Markdown rendering" },
  { key: "markdown", label: "Markdown text" },
  { key: "plain", label: "Plain text" },
  { key: "json", label: "JSON Content List" },
  { key: "tables", label: "Tabla estructurada" },
  { key: "receipt", label: "Recibo normalizado" }
];

export function DocumentResult({ job, onClose }: DocumentResultProps) {
  const [activeTab, setActiveTab] = useState<TabKey>("render");
  const [zoom, setZoom] = useState(100);
  const [markdown, setMarkdown] = useState("");
  const [plainText, setPlainText] = useState("");
  const [resultJson, setResultJson] = useState<ResultJson | null>(null);
  const [contentList, setContentList] = useState<unknown[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const original = originalUrl(job.id);
  const isImage = ["jpg", "jpeg", "png"].includes(job.extension.toLowerCase());
  const isPdf = job.extension.toLowerCase() === "pdf";
  const jsonText = useMemo(
    () => JSON.stringify(resultJson ?? { content_list: contentList }, null, 2),
    [contentList, resultJson]
  );
  const tables = resultJson?.tables ?? [];

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [loadedJson, loadedMarkdown, loadedText, loadedContentList] = await Promise.all([
          fetchResultJson(job.id),
          fetchMarkdown(job.id).catch(() => ""),
          fetchPreview(job.id).catch(() => ""),
          fetchContentList(job.id).catch(() => [])
        ]);
        if (cancelled) return;
        setResultJson(loadedJson);
        setMarkdown(loadedMarkdown || loadedJson.markdown || "");
        setPlainText(loadedJson.text || loadedText);
        setContentList(loadedContentList);
      } catch (exc) {
        if (!cancelled) {
          setError(exc instanceof Error ? exc.message : "No se pudo cargar el resultado");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [job.id]);

  async function copy(value: string) {
    if (value) {
      await navigator.clipboard.writeText(value);
    }
  }

  return (
    <div className="result-modal" role="dialog" aria-modal="true">
      <div className="result-window">
        <header className="result-topbar">
          <div>
            <h2>{job.original_filename}</h2>
            <span>
              Estado final: {job.status} · Duracion: {formatDuration(job.duration_seconds)}
            </span>
          </div>
          <button className="icon-button dark" type="button" title="Cerrar" onClick={onClose}>
            <X size={18} />
          </button>
        </header>

        <div className="result-meta">
          <span>Tiempo de proceso: {formatDuration(job.duration_seconds)}</span>
          <span>Estado final: {job.status}</span>
          <span>Caracteres: {job.text_length.toLocaleString()}</span>
          <span>Paginas: {job.page_count ?? "-"}</span>
        </div>

        <div className="result-layout">
          <section className="document-panel">
            <div className="panel-heading">
              <h3>Document preview</h3>
              <a className="icon-button dark" title="Abrir original" href={original} target="_blank" rel="noreferrer">
                <ExternalLink size={17} />
              </a>
            </div>
            <label className="zoom-control">
              Zoom
              <input
                type="range"
                min="60"
                max="160"
                step="10"
                value={zoom}
                onChange={(event) => setZoom(Number(event.target.value))}
              />
              <span>{zoom}%</span>
            </label>
            <div className="document-preview">
              {isImage && (
                <img
                  src={original}
                  alt={job.original_filename}
                  style={{ transform: `scale(${zoom / 100})` }}
                />
              )}
              {isPdf && (
                <iframe
                  title={job.original_filename}
                  src={original}
                  style={{ transform: `scale(${zoom / 100})`, width: `${10000 / zoom}%`, height: `${10000 / zoom}%` }}
                />
              )}
              {!isImage && !isPdf && <div className="empty-result">Preview no disponible para este tipo.</div>}
            </div>
          </section>

          <section className="result-panel">
            <div className="tabs">
              {tabs.map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  className={activeTab === tab.key ? "is-active" : ""}
                  onClick={() => setActiveTab(tab.key)}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="tab-content">
              {loading && <div className="empty-result">Cargando resultado...</div>}
              {error && <div className="empty-result error-text">{error}</div>}
              {!loading && !error && activeTab === "render" && (
                <div className="markdown-render">
                  {markdown ? <ReactMarkdown remarkPlugins={[remarkGfm]}>{markdown}</ReactMarkdown> : <EmptyMarkdown />}
                </div>
              )}
              {!loading && !error && activeTab === "markdown" && (
                <TextBlock value={markdown} onCopy={() => copy(markdown)} />
              )}
              {!loading && !error && activeTab === "plain" && (
                <TextBlock value={plainText} onCopy={() => copy(plainText)} />
              )}
              {!loading && !error && activeTab === "json" && (
                <TextBlock value={jsonText} onCopy={() => copy(jsonText)} downloadHref={jsonUrl(job.id)} />
              )}
              {!loading && !error && activeTab === "tables" && <TablesView tables={tables} />}
              {!loading && !error && activeTab === "receipt" && <ReceiptNormalized jobId={job.id} />}
            </div>

            <div className="result-downloads">
              <a className="secondary-button" href={jsonUrl(job.id)}>
                <Download size={16} />
                JSON
              </a>
              <a className="secondary-button" href={markdownUrl(job.id)}>
                <Download size={16} />
                Markdown
              </a>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}

function TextBlock({ value, onCopy, downloadHref }: { value: string; onCopy: () => void; downloadHref?: string }) {
  return (
    <div className="text-tab">
      <div className="tab-tools">
        <button className="secondary-button" type="button" onClick={onCopy} disabled={!value}>
          <Clipboard size={16} />
          Copiar
        </button>
        {downloadHref && (
          <a className="secondary-button" href={downloadHref}>
            <Download size={16} />
            Descargar JSON
          </a>
        )}
      </div>
      <pre>{value || "Sin contenido disponible."}</pre>
    </div>
  );
}

function TablesView({ tables }: { tables: StructuredTable[] }) {
  if (!tables.length) {
    return <div className="empty-result">No se detectaron tablas estructuradas en este documento.</div>;
  }

  return (
    <div className="tables-view">
      {tables.map((table, tableIndex) => (
        <div className="structured-table-wrap" key={`${tableIndex}-${table.headers.join("-")}`}>
          <table className="structured-table">
            <thead>
              <tr>
                {table.headers.map((header, index) => (
                  <th key={`${index}-${header}`}>{header}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {table.headers.map((_, cellIndex) => (
                    <td key={cellIndex}>{row[cellIndex] ?? ""}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

function EmptyMarkdown() {
  return <div className="empty-result">No hay Markdown disponible para renderizar.</div>;
}
