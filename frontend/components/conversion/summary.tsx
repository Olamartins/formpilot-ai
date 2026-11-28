import { Clock, Gauge, Layers, ListChecks, ScanText } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Alert } from "@/components/ui/misc";
import { pct } from "@/lib/utils";
import type { Conversion } from "@/types";
import { TYPE_LABELS } from "./status-badge";

export function ConversionSummary({ c }: { c: Conversion }) {
  const items = [
    { icon: ListChecks, label: "Questions", value: c.question_count },
    { icon: Layers, label: "Sections", value: c.section_count },
    { icon: Gauge, label: "Avg. confidence", value: pct(c.overall_confidence) },
    { icon: Clock, label: "Processing time", value: c.processing_ms != null ? `${(c.processing_ms / 1000).toFixed(1)}s` : "—" },
  ];
  const warnings = c.warnings.filter((w) => w.severity !== "info" || w.code === "notice");
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {items.map((i) => (
          <Card key={i.label}>
            <CardContent className="flex items-center gap-3 p-4">
              <i.icon className="size-5 text-brand-600" aria-hidden />
              <div>
                <p className="text-xs text-ink-500">{i.label}</p>
                <p className="text-lg font-semibold text-ink-950">{i.value}</p>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
      <div className="flex flex-wrap gap-2 text-xs">
        <span className="rounded-full bg-ink-100 px-2.5 py-1 capitalize text-ink-700">Type: {c.document_type ?? "unknown"}</span>
        {Object.entries(c.type_breakdown).map(([t, n]) => (
          <span key={t} className="rounded-full bg-brand-50 px-2.5 py-1 text-brand-700">
            {TYPE_LABELS[t] ?? t}: {n}
          </span>
        ))}
        <span className="rounded-full bg-ink-100 px-2.5 py-1 text-ink-700">
          Engine: {c.engine === "anthropic" ? "AI-assisted" : "Built-in rules"}
          {c.used_ocr && " · OCR"}
        </span>
      </div>
      {warnings.length > 0 && (
        <Alert tone="warning" title={`${warnings.length} item${warnings.length > 1 ? "s" : ""} to review`}>
          <ul className="list-disc space-y-0.5 pl-4">
            {warnings.slice(0, 6).map((w, i) => (
              <li key={i}>{w.message}</li>
            ))}
          </ul>
        </Alert>
      )}
      {c.unsupported.length > 0 && (
        <Alert tone="info" title="Content that could not be converted">
          <ul className="list-disc space-y-0.5 pl-4">
            {c.unsupported.slice(0, 6).map((u, i) => (
              <li key={i} className="flex items-start gap-1">
                {u.includes("scanned") && <ScanText className="mt-0.5 size-3.5 shrink-0" />}
                {u}
              </li>
            ))}
          </ul>
        </Alert>
      )}
      <p className="text-xs text-ink-400">Confidence scores estimate extraction quality to help you review — they are not a guarantee of correctness.</p>
    </div>
  );
}
