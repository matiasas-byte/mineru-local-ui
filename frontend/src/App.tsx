import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, RefreshCw } from "lucide-react";
import { deleteJob, Job, listJobs, uploadFiles } from "./api";
import { DocumentResult } from "./components/DocumentResult";
import { JobsGrid } from "./components/JobsGrid";
import { UploadBox } from "./components/UploadBox";

export default function App() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeJobs = useMemo(
    () => jobs.some((job) => ["pending", "queued", "processing", "extracting", "normalizing"].includes(job.status)),
    [jobs]
  );

  const refresh = useCallback(async () => {
    try {
      setJobs(await listJobs());
      setError(null);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "No se pudo cargar la lista");
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    if (!activeJobs) return;
    const timer = window.setInterval(refresh, 2000);
    return () => window.clearInterval(timer);
  }, [activeJobs, refresh]);

  async function handleUpload(files: File[]) {
    setBusy(true);
    setError(null);
    try {
      await uploadFiles(files);
      await refresh();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "No se pudo subir el archivo");
    } finally {
      setBusy(false);
    }
  }

  function handleOpenResult(job: Job) {
    setSelectedJob(job);
  }

  async function handleDelete(job: Job) {
    setError(null);
    try {
      await deleteJob(job.id);
      if (selectedJob?.id === job.id) {
        setSelectedJob(null);
      }
      await refresh();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "No se pudo eliminar el documento");
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <h1>MinerU Local UI</h1>
          <span>Procesamiento local con backend pipeline</span>
        </div>
        <button className="icon-button" type="button" title="Actualizar" onClick={refresh}>
          <RefreshCw size={18} />
        </button>
      </header>

      {error && (
        <div className="notice">
          <AlertCircle size={18} />
          {error}
        </div>
      )}

      <UploadBox onUpload={handleUpload} busy={busy} />

      <div className="workspace">
        <JobsGrid
          jobs={jobs}
          selectedJobId={selectedJob?.id ?? null}
          onOpenResult={handleOpenResult}
          onDelete={handleDelete}
        />
      </div>
      {selectedJob && <DocumentResult job={selectedJob} onClose={() => setSelectedJob(null)} />}
    </main>
  );
}
