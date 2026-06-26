export type JobStatus = "pending" | "queued" | "processing" | "extracting" | "normalizing" | "completed" | "error";

export type Job = {
  id: string;
  filename: string;
  original_filename: string;
  content_type: string | null;
  extension: string;
  status: JobStatus;
  progress_percent: number;
  progress_message: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  duration_seconds: number | null;
  text_length: number;
  page_count: number | null;
  is_receipt: boolean;
  receipt_confidence: number | null;
  normalized_json_path: string | null;
  validation_report_path: string | null;
  review_json_path: string | null;
  needs_review: boolean;
  normalized_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
  raw_outputs: string[];
};

export type ResultJson = {
  job_id: string;
  filename: string;
  file_type: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  duration_seconds: number | null;
  text: string;
  markdown: string;
  pages: unknown[];
  tables: StructuredTable[];
  content_list: unknown[];
  raw_outputs: string[];
};

export type StructuredTable = {
  headers: string[];
  rows: string[][];
};

export type ReceiptConcept = {
  line_number: number;
  code: string;
  description: string;
  unit: number | null;
  with_discount: number | null;
  without_discount: number | null;
  deduction: number | null;
  raw_line: string;
  confidence: number;
};

export type NormalizedReceipt = {
  job_id: string;
  filename: string;
  document_type: string;
  is_receipt: boolean;
  receipt_confidence: number;
  detected_keywords?: string[];
  company: Record<string, string | number | null>;
  employee: Record<string, string | number | null>;
  payroll: Record<string, string | number | null>;
  concepts: ReceiptConcept[];
  employer_contributions: {
    total: number | null;
    items: { name: string; amount: number | null }[];
  };
  validation: ValidationReport;
  raw_sources: Record<string, boolean>;
};

export type ValidationReport = {
  math_check: {
    expected_net: number | null;
    detected_net: number | null;
    difference: number | null;
    status: string;
  };
  concept_totals?: {
    with_discount: number;
    without_discount: number;
    deductions: number;
  };
  field_confidence_avg: number;
  concepts_confidence_avg: number;
  warnings: string[];
};

export type AccuracySummary = {
  job_id: string;
  is_receipt: boolean;
  receipt_confidence: number;
  field_confidence_avg: number;
  concepts_confidence_avg: number;
  validation_status: string;
  needs_review: boolean;
  warnings: string[];
};

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    const message = await readError(response);
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    return body.detail ?? response.statusText;
  } catch {
    return response.statusText;
  }
}

export async function listJobs(): Promise<Job[]> {
  return request<Job[]>("/jobs");
}

export async function uploadFiles(files: File[]): Promise<Job[]> {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  const response = await request<{ jobs: Job[] }>("/upload", {
    method: "POST",
    body: formData
  });
  return response.jobs;
}

export async function deleteJob(jobId: string): Promise<void> {
  await request(`/jobs/${jobId}`, { method: "DELETE" });
}

export async function fetchPreview(jobId: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/jobs/${jobId}/preview`);
  if (!response.ok) {
    const message = await readError(response);
    throw new Error(message);
  }
  return response.text();
}

export async function fetchMarkdown(jobId: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/jobs/${jobId}/markdown`);
  if (!response.ok) {
    const message = await readError(response);
    throw new Error(message);
  }
  return response.text();
}

export async function fetchResultJson(jobId: string): Promise<ResultJson> {
  const response = await fetch(jsonUrl(jobId));
  if (!response.ok) {
    const message = await readError(response);
    throw new Error(message);
  }
  return response.json() as Promise<ResultJson>;
}

export async function fetchContentList(jobId: string): Promise<unknown[]> {
  const response = await request<{ content_list: unknown[] }>(`/jobs/${jobId}/content-list`);
  return response.content_list;
}

export async function fetchNormalizedReceipt(jobId: string): Promise<NormalizedReceipt> {
  return request<NormalizedReceipt>(`/jobs/${jobId}/normalized`);
}

export async function fetchValidationReport(jobId: string): Promise<ValidationReport> {
  return request<ValidationReport>(`/jobs/${jobId}/validation`);
}

export async function fetchAccuracy(jobId: string): Promise<AccuracySummary> {
  return request<AccuracySummary>(`/jobs/${jobId}/accuracy`);
}

export async function rerunNormalization(jobId: string): Promise<NormalizedReceipt> {
  return request<NormalizedReceipt>(`/jobs/${jobId}/normalize`, { method: "POST" });
}

export async function saveNormalizedReview(jobId: string, receipt: NormalizedReceipt): Promise<NormalizedReceipt> {
  return request<NormalizedReceipt>(`/jobs/${jobId}/normalized`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(receipt)
  });
}

export function originalUrl(jobId: string): string {
  return `${API_BASE_URL}/jobs/${jobId}/original`;
}

export function jsonUrl(jobId: string): string {
  return `${API_BASE_URL}/jobs/${jobId}/json`;
}

export function markdownUrl(jobId: string): string {
  return `${API_BASE_URL}/jobs/${jobId}/markdown`;
}

export function normalizedUrl(jobId: string): string {
  return `${API_BASE_URL}/jobs/${jobId}/normalized`;
}
