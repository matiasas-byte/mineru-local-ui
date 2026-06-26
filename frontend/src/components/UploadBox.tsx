import { ChangeEvent, DragEvent, useRef, useState } from "react";
import { FileUp, Play, X } from "lucide-react";

type UploadBoxProps = {
  onUpload: (files: File[]) => Promise<void>;
  busy: boolean;
};

export function UploadBox({ onUpload, busy }: UploadBoxProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [isDragging, setIsDragging] = useState(false);

  function addFiles(fileList: FileList | null) {
    if (!fileList) return;
    const incoming = Array.from(fileList);
    setFiles((current) => [...current, ...incoming]);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    addFiles(event.dataTransfer.files);
  }

  function handleInput(event: ChangeEvent<HTMLInputElement>) {
    addFiles(event.target.files);
    event.target.value = "";
  }

  async function submit() {
    if (!files.length) return;
    await onUpload(files);
    setFiles([]);
  }

  return (
    <section
      className={`upload-box${isDragging ? " is-dragging" : ""}`}
      onDragOver={(event) => {
        event.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={handleDrop}
    >
      <input
        ref={inputRef}
        className="visually-hidden"
        type="file"
        multiple
        accept=".pdf,.jpg,.jpeg,.png"
        onChange={handleInput}
      />
      <button
        className="icon-button upload-pick"
        type="button"
        title="Seleccionar archivos"
        onClick={() => inputRef.current?.click()}
      >
        <FileUp size={24} />
      </button>
      <div className="upload-copy">
        <strong>PDF, JPG, JPEG o PNG</strong>
        <span>{files.length ? `${files.length} archivo(s) listo(s)` : "Arrastrar archivos aca"}</span>
      </div>
      <button className="primary-button" type="button" onClick={submit} disabled={!files.length || busy}>
        <Play size={18} />
        Procesar
      </button>
      {files.length > 0 && (
        <button className="icon-button" type="button" title="Limpiar seleccion" onClick={() => setFiles([])}>
          <X size={18} />
        </button>
      )}
    </section>
  );
}
