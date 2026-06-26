import { useEffect, useMemo, useState } from "react";
import { Clipboard, Download, Plus, RefreshCw, Save, Trash2 } from "lucide-react";
import {
  fetchNormalizedReceipt,
  NormalizedReceipt,
  normalizedUrl,
  ReceiptConcept,
  rerunNormalization,
  saveNormalizedReview
} from "../api";

type ReceiptNormalizedProps = {
  jobId: string;
};

const emptyConcept: ReceiptConcept = {
  line_number: 0,
  code: "",
  description: "",
  unit: null,
  with_discount: null,
  without_discount: null,
  deduction: null,
  raw_line: "",
  confidence: 0.4
};

export function ReceiptNormalized({ jobId }: ReceiptNormalizedProps) {
  const [receipt, setReceipt] = useState<NormalizedReceipt | null>(null);
  const [draft, setDraft] = useState<NormalizedReceipt | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  const jsonText = useMemo(() => JSON.stringify(draft ?? receipt ?? {}, null, 2), [draft, receipt]);
  const current = draft ?? receipt;

  useEffect(() => {
    load();
  }, [jobId]);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const loaded = await fetchNormalizedReceipt(jobId);
      setReceipt(loaded);
      setDraft(loaded);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "No se pudo cargar el recibo normalizado");
    } finally {
      setLoading(false);
    }
  }

  async function normalizeAgain() {
    setLoading(true);
    setError(null);
    try {
      const loaded = await rerunNormalization(jobId);
      setReceipt(loaded);
      setDraft(loaded);
      setEditing(false);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "No se pudo reprocesar la normalizacion");
    } finally {
      setLoading(false);
    }
  }

  async function saveReview() {
    if (!draft) return;
    const saved = await saveNormalizedReview(jobId, draft);
    setReceipt(saved);
    setDraft(saved);
    setEditing(false);
  }

  async function copyJson() {
    await navigator.clipboard.writeText(jsonText);
  }

  function update(path: string, value: string) {
    if (!draft) return;
    const next = structuredClone(draft);
    const [group, key] = path.split(".");
    const target = next[group as "company" | "employee" | "payroll"] as Record<string, string | number | null>;
    target[key] = numericField(key) ? parseNullableNumber(value) : value;
    setDraft(next);
  }

  function updateConcept(index: number, key: keyof ReceiptConcept, value: string) {
    if (!draft) return;
    const next = structuredClone(draft);
    const concept = next.concepts[index];
    if (["unit", "with_discount", "without_discount", "deduction", "confidence"].includes(key)) {
      concept[key] = parseNullableNumber(value) as never;
    } else if (key === "line_number") {
      concept[key] = Number(value) || index + 1;
    } else {
      concept[key] = value as never;
    }
    setDraft(next);
  }

  function addConcept() {
    if (!draft) return;
    const next = structuredClone(draft);
    next.concepts.push({ ...emptyConcept, line_number: next.concepts.length + 1 });
    setDraft(next);
  }

  function removeConcept(index: number) {
    if (!draft) return;
    const next = structuredClone(draft);
    next.concepts.splice(index, 1);
    next.concepts = next.concepts.map((concept, idx) => ({ ...concept, line_number: idx + 1 }));
    setDraft(next);
  }

  if (loading) {
    return <div className="empty-result">Cargando recibo normalizado...</div>;
  }

  if (error || !current) {
    return (
      <div className="receipt-empty">
        <p>{error ?? "No hay recibo normalizado para este documento."}</p>
        <button className="secondary-button" type="button" onClick={normalizeAgain}>
          <RefreshCw size={16} />
          Reprocesar normalizacion
        </button>
      </div>
    );
  }

  const validation = current.validation;
  return (
    <div className="receipt-tab">
      <div className="receipt-summary">
        <Metric label="Es recibo" value={current.is_receipt ? "Si" : "No"} />
        <Metric label="Confianza general" value={formatPercent(current.receipt_confidence)} />
        <Metric label="Validacion" value={validation.math_check.status.toUpperCase()} />
        <Metric label="Requiere revision" value={validation.warnings.length ? "Si" : "No"} />
      </div>

      <div className="receipt-actions">
        <button className="secondary-button" type="button" onClick={normalizeAgain}>
          <RefreshCw size={16} />
          Reprocesar normalizacion
        </button>
        <a className="secondary-button" href={normalizedUrl(jobId)}>
          <Download size={16} />
          Descargar JSON normalizado
        </a>
        <button className="secondary-button" type="button" onClick={copyJson}>
          <Clipboard size={16} />
          Copiar JSON normalizado
        </button>
        <button className="secondary-button" type="button" onClick={() => setEditing((value) => !value)}>
          Editar datos
        </button>
        <button className="secondary-button" type="button" onClick={saveReview} disabled={!editing}>
          <Save size={16} />
          Guardar correccion
        </button>
      </div>

      <div className="receipt-cards">
        <Field label="Empresa" value={current.company.name} editing={editing} onChange={(value) => update("company.name", value)} />
        <Field label="CUIT" value={current.company.cuit} editing={editing} onChange={(value) => update("company.cuit", value)} />
        <Field label="Empleado" value={current.employee.full_name} editing={editing} onChange={(value) => update("employee.full_name", value)} />
        <Field label="CUIL" value={current.employee.cuil} editing={editing} onChange={(value) => update("employee.cuil", value)} />
        <Field label="Legajo" value={current.employee.legajo} editing={editing} onChange={(value) => update("employee.legajo", value)} />
        <Field label="Categoria" value={current.employee.category} editing={editing} onChange={(value) => update("employee.category", value)} />
        <Field label="Seccion" value={current.employee.section} editing={editing} onChange={(value) => update("employee.section", value)} />
        <Field label="Periodo" value={current.payroll.period} editing={editing} onChange={(value) => update("payroll.period", value)} />
        <Field label="Neto" value={current.payroll.net_amount} editing={editing} onChange={(value) => update("payroll.net_amount", value)} />
      </div>

      <div className="receipt-section-title">
        <h3>Conceptos</h3>
        {editing && (
          <button className="secondary-button" type="button" onClick={addConcept}>
            <Plus size={16} />
            Agregar concepto
          </button>
        )}
      </div>
      <div className="receipt-table-wrap">
        <table className="receipt-table">
          <thead>
            <tr>
              <th>Codigo</th>
              <th>Concepto</th>
              <th>Unidad</th>
              <th>Con descuento</th>
              <th>Sin descuento</th>
              <th>Deduccion</th>
              <th>Confianza</th>
              <th>Linea original</th>
              {editing && <th />}
            </tr>
          </thead>
          <tbody>
            {current.concepts.map((concept, index) => (
              <tr key={`${concept.line_number}-${index}`}>
                <EditableCell value={concept.code} editing={editing} onChange={(value) => updateConcept(index, "code", value)} />
                <EditableCell value={concept.description} editing={editing} onChange={(value) => updateConcept(index, "description", value)} />
                <EditableCell value={concept.unit} editing={editing} onChange={(value) => updateConcept(index, "unit", value)} />
                <EditableCell value={concept.with_discount} editing={editing} onChange={(value) => updateConcept(index, "with_discount", value)} />
                <EditableCell value={concept.without_discount} editing={editing} onChange={(value) => updateConcept(index, "without_discount", value)} />
                <EditableCell value={concept.deduction} editing={editing} onChange={(value) => updateConcept(index, "deduction", value)} />
                <td>{formatPercent(concept.confidence)}</td>
                <EditableCell value={concept.raw_line} editing={editing} onChange={(value) => updateConcept(index, "raw_line", value)} wide />
                {editing && (
                  <td>
                    <button className="icon-button dark" type="button" title="Eliminar concepto" onClick={() => removeConcept(index)}>
                      <Trash2 size={16} />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="receipt-totals">
        <Metric label="Total con descuento" value={formatMoney(current.payroll.total_with_discount)} />
        <Metric label="Total sin descuento" value={formatMoney(current.payroll.total_without_discount)} />
        <Metric label="Total deducciones" value={formatMoney(current.payroll.total_deductions)} />
        <Metric label="Neto" value={formatMoney(current.payroll.net_amount)} />
        <Metric label="Neto calculado" value={formatMoney(validation.math_check.expected_net)} />
        <Metric label="Diferencia" value={formatMoney(validation.math_check.difference)} />
      </div>

      <div className="warnings-box">
        <h3>Advertencias</h3>
        {validation.warnings.length ? (
          <ul>
            {validation.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        ) : (
          <p>Sin advertencias.</p>
        )}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="receipt-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function Field({ label, value, editing, onChange }: { label: string; value: unknown; editing: boolean; onChange: (value: string) => void }) {
  return (
    <label className="receipt-field">
      <span>{label}</span>
      {editing ? <input value={displayValue(value)} onChange={(event) => onChange(event.target.value)} /> : <strong>{displayValue(value) || "-"}</strong>}
    </label>
  );
}

function EditableCell({ value, editing, onChange, wide }: { value: unknown; editing: boolean; onChange: (value: string) => void; wide?: boolean }) {
  if (!editing) {
    return <td className={wide ? "wide-cell" : ""}>{displayValue(value) || "-"}</td>;
  }
  return (
    <td className={wide ? "wide-cell" : ""}>
      <input value={displayValue(value)} onChange={(event) => onChange(event.target.value)} />
    </td>
  );
}

function displayValue(value: unknown): string {
  return value === null || value === undefined ? "" : String(value);
}

function numericField(key: string): boolean {
  return ["gross_reference_salary", "total_with_discount", "total_without_discount", "total_deductions", "net_amount"].includes(key);
}

function parseNullableNumber(value: string): number | null {
  if (!value.trim()) return null;
  const normalized = value.replace(/\./g, "").replace(",", ".");
  const parsed = Number(normalized);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatPercent(value: number | null): string {
  if (value === null || value === undefined) return "-";
  return `${Math.round(value * 100)}%`;
}

function formatMoney(value: unknown): string {
  if (typeof value !== "number") return "-";
  return value.toLocaleString("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
