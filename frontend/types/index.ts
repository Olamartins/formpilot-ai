export type QuestionType =
  | "short_text"
  | "long_text"
  | "single_choice"
  | "multiple_choice"
  | "dropdown"
  | "rating"
  | "likert"
  | "date"
  | "number"
  | "true_false"
  | "section";

export interface ValidationWarning {
  code: string;
  message: string;
  severity: "info" | "warning" | "error";
}

export interface Option {
  label: string;
  value: string;
}

export interface ScaleConfig {
  min: number;
  max: number;
  min_label?: string | null;
  max_label?: string | null;
  labels: string[];
}

export interface Question {
  id: string;
  number?: string | null;
  text: string;
  description?: string | null;
  type: QuestionType;
  required: boolean;
  options: Option[];
  allow_other: boolean;
  scale?: ScaleConfig | null;
  statements: string[];
  answer_key?: { correct_values: string[]; points?: number | null; explanation?: string | null } | null;
  confidence: number;
  warnings: ValidationWarning[];
  source?: { page?: number | null; paragraph_index?: number | null; excerpt?: string | null } | null;
}

export interface Section {
  id: string;
  title: string;
  description: string;
  questions: Question[];
  sections: Section[];
}

export interface FormSchema {
  schema_version: "1.0";
  title: string;
  description: string;
  document_type: string;
  language: string;
  instructions: string;
  sections: Section[];
  scoring: { is_quiz: boolean; total_points?: number | null; pass_mark?: number | null };
  warnings: ValidationWarning[];
  unsupported: string[];
}

export interface User {
  id: string;
  email: string;
  role: "user" | "admin";
  email_verified: boolean;
  auth_provider: string;
  has_password: boolean;
  created_at: string;
  profile: {
    full_name: string;
    organisation: string;
    country: string;
    ai_processing_consent: boolean;
    retention_days: number;
    marketing_emails: boolean;
  };
}

export interface DocumentRec {
  id: string;
  original_filename: string;
  file_type: "docx" | "pdf";
  file_size: number;
  page_count: number | null;
  status: string;
  created_at: string;
  available: boolean;
}

export type ConversionStatus = "uploaded" | "processing" | "completed" | "completed_with_warnings" | "failed";

export interface Conversion {
  id: string;
  document_id: string;
  status: ConversionStatus;
  stage: string;
  progress: number;
  engine: string | null;
  model: string | null;
  used_ocr: boolean;
  document_type: string | null;
  title: string | null;
  section_count: number;
  question_count: number;
  type_breakdown: Record<string, number>;
  overall_confidence: number | null;
  warnings: ValidationWarning[];
  unsupported: string[];
  error_message: string | null;
  processing_ms: number | null;
  attempt: number;
  created_at: string;
  finished_at: string | null;
  form_id: string | null;
  document: DocumentRec | null;
}

export interface Publication {
  id: string;
  form_id: string;
  provider: "google_forms" | "microsoft_quick_import";
  status: string;
  external_id: string | null;
  edit_url: string | null;
  responder_url: string | null;
  is_published: boolean | null;
  skipped_items: { id: string; reason: string }[];
  error_message: string | null;
  created_at: string;
}

export interface FormRecord {
  id: string;
  conversion_id: string;
  version: number;
  is_current: boolean;
  title: string;
  schema: FormSchema;
  created_at: string;
  versions: { id: string; version: number; created_at: string }[];
  conversion: Conversion | null;
  publications: Publication[];
}

export interface Plan {
  code: string;
  name: string;
  price_minor: number;
  currency: string;
  interval: string;
  monthly_conversions: number;
  max_upload_mb: number;
  is_custom_pricing: boolean;
  features: {
    google_forms: boolean;
    microsoft_export: boolean;
    priority: boolean;
    highlights: string[];
    [k: string]: unknown;
  };
}

export interface Subscription {
  id: string;
  plan_code: string;
  status: string;
  provider: string | null;
  current_period_start: string;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
}

export interface Paged<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
