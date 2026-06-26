import { Download, Eye, FileText, Trash2 } from "lucide-react";
import { Job, jsonUrl, markdownUrl } from "../api";

type JobsGridProps = {
  jobs: Job[];
  selectedJobId: string | null;
  onOpenResult: (job: Job) => void;
  onDelete: (job: Job) => void;
};

const statusLabel: Record<Job["status"], string> = {
  pending: "Pendiente",
  queued: "En cola",
  processing: "Procesando",
  extracting: "Extrayendo",
  normalizing: "Normalizando",
  completed: "Completado",
  error: "Error"
};

const activeStatuses = new Set<Job["status"]>(["pending", "queued", "processing", "extracting", "normalizing"]);

export function JobsGrid({ jobs, selectedJobId, onOpenResult, onDelete }: JobsGridProps) {
  return (
    <section className="jobs-section">
      <div className="section-title">
        <h2>Documentos</h2>
        <span>{jobs.length}</span>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Archivo</th>
              <th>Tipo</th>
              <th>Estado</th>
              <th>Progreso</th>
              <th>Mensaje</th>
              <th>Tipo detectado</th>
              <th>Confianza</th>
              <th>Validacion</th>
              <th>Revision</th>
              <th>Fecha</th>
              <th>Tiempo</th>
              <th>Caracteres</th>
              <th>Paginas</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id} className={selectedJobId === job.id ? "is-selected" : ""}>
                <td>
                  <div className="file-cell">
                    <FileText size={18} />
                    <span title={job.original_filename}>{job.original_filename}</span>
                  </div>
                </td>
                <td>{job.extension.toUpperCase()}</td>
                <td>
                  <span className={`status status-${job.status}`}>{statusLabel[job.status]}</span>
                </td>
                <td>
                  <div className={`progress-bar ${job.status === "error" ? "is-error" : ""}`}>
                    <span style={{ width: `${Math.min(100, Math.max(0, job.progress_percent))}%` }} />
                  </div>
                  <small>{job.progress_percent}%</small>
                </td>
                <td className="message-cell" title={job.progress_message ?? ""}>
                  {job.progress_message ?? "-"}
                </td>
                <td>{job.is_receipt ? "Recibo sueldo" : "-"}</td>
                <td>{formatPercent(job.receipt_confidence)}</td>
                <td>
                  <span className={`validation-pill validation-${validationStatus(job)}`}>{validationStatus(job).toUpperCase()}</span>
                </td>
                <td>{job.needs_review ? "Si" : "No"}</td>
                <td>{formatDate(job.created_at)}</td>
                <td>{formatDuration(job.duration_seconds)}</td>
                <td>{job.text_length.toLocaleString()}</td>
                <td>{job.page_count ?? "-"}</td>
                <td>
                  <div className="actions">
                    <button
                      className="icon-button"
                      type="button"
                      title="Ver resultado"
                      onClick={() => onOpenResult(job)}
                      disabled={activeStatuses.has(job.status)}
                    >
                      <Eye size={17} />
                    </button>
                    <a
                      className={`icon-button ${job.status !== "completed" ? "is-disabled" : ""}`}
                      title="Descargar JSON"
                      href={job.status === "completed" ? jsonUrl(job.id) : undefined}
                    >
                      <Download size={17} />
                    </a>
                    <a
                      className={`icon-button ${job.status !== "completed" ? "is-disabled" : ""}`}
                      title="Descargar Markdown"
                      href={job.status === "completed" ? markdownUrl(job.id) : undefined}
                    >
                      <FileText size={17} />
                    </a>
                    <button className="icon-button danger" type="button" title="Eliminar" onClick={() => onDelete(job)}>
                      <Trash2 size={17} />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {!jobs.length && (
              <tr>
                <td className="empty-row" colSpan={14}>
                  Sin documentos procesados.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString() : "-";
}

export function formatDuration(seconds: number | null): string {
  if (seconds === null || seconds === undefined) return "-";
  const total = Math.max(0, Math.round(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;

  if (hours > 0) {
    return `${hours} h ${String(minutes).padStart(2, "0")} min ${String(secs).padStart(2, "0")} seg`;
  }
  if (minutes > 0) {
    return `${minutes} min ${secs} seg`;
  }
  return `${secs} seg`;
}

function formatPercent(value: number | null): string {
  if (value === null || value === undefined) return "-";
  return `${Math.round(value * 100)}%`;
}

function validationStatus(job: Job): string {
  if (!job.normalized_json_path) return "na";
  return job.needs_review ? "review" : "ok";
}
