import { Clipboard, X } from "lucide-react";
import { Job } from "../api";

type TextPreviewProps = {
  job: Job | null;
  text: string;
  loading: boolean;
  error: string | null;
  onClose: () => void;
};

export function TextPreview({ job, text, loading, error, onClose }: TextPreviewProps) {
  async function copy() {
    if (text) {
      await navigator.clipboard.writeText(text);
    }
  }

  return (
    <aside className="preview-panel">
      <div className="preview-header">
        <div>
          <h2>Preview</h2>
          <span>{job?.original_filename ?? "Sin seleccion"}</span>
        </div>
        <div className="actions">
          <button className="icon-button" type="button" title="Copiar texto" onClick={copy} disabled={!text}>
            <Clipboard size={17} />
          </button>
          <button className="icon-button" type="button" title="Cerrar preview" onClick={onClose}>
            <X size={17} />
          </button>
        </div>
      </div>
      <pre className={`preview-body${error ? " has-error" : ""}`}>
        {loading ? "Cargando..." : error ?? text ?? ""}
      </pre>
    </aside>
  );
}
