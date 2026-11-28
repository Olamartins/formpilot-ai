import { Badge } from "@/components/ui/badge";
import type { ConversionStatus } from "@/types";

const map: Record<ConversionStatus, { label: string; tone: "neutral" | "brand" | "success" | "warning" | "danger" }> = {
  uploaded: { label: "Uploaded", tone: "neutral" },
  processing: { label: "Processing", tone: "brand" },
  completed: { label: "Completed", tone: "success" },
  completed_with_warnings: { label: "Completed with warnings", tone: "warning" },
  failed: { label: "Failed", tone: "danger" },
};

export function StatusBadge({ status }: { status: ConversionStatus }) {
  const s = map[status] ?? map.uploaded;
  return <Badge tone={s.tone}>{s.label}</Badge>;
}

export const TYPE_LABELS: Record<string, string> = {
  short_text: "Short answer",
  long_text: "Paragraph",
  single_choice: "Single choice",
  multiple_choice: "Multiple choice",
  dropdown: "Dropdown",
  rating: "Rating",
  likert: "Likert scale",
  date: "Date",
  number: "Number",
  true_false: "True / False",
  section: "Section",
};

export const DOC_TYPES = ["survey", "questionnaire", "quiz", "exam", "assessment", "evaluation", "feedback", "form", "other"];
