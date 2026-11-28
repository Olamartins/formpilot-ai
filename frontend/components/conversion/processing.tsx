import { Check, Loader2 } from "lucide-react";
import { Progress } from "@/components/ui/misc";
import { cn } from "@/lib/utils";

const STAGES = [
  { key: "queued", label: "Queued" },
  { key: "parsing", label: "Reading document" },
  { key: "ocr", label: "Checking for scanned pages" },
  { key: "interpreting", label: "Identifying questions" },
  { key: "validating", label: "Validating structure" },
  { key: "saving", label: "Saving form" },
];

export function ProcessingView({ stage, progress, filename }: { stage: string; progress: number; filename?: string }) {
  const idx = Math.max(0, STAGES.findIndex((s) => s.key === stage));
  return (
    <div className="mx-auto max-w-lg rounded-2xl border border-ink-200 bg-white p-8 text-center shadow-soft">
      <Loader2 className="mx-auto size-8 animate-spin text-brand-600" aria-hidden />
      <h2 className="mt-4 text-lg font-semibold text-ink-950">Converting your document</h2>
      {filename && <p className="mt-1 truncate text-sm text-ink-500">{filename}</p>}
      <Progress value={Math.max(5, progress)} className="mt-6" />
      <ol className="mt-6 space-y-2 text-left" aria-live="polite">
        {STAGES.map((s, i) => (
          <li key={s.key} className={cn("flex items-center gap-2 text-sm", i < idx ? "text-ink-500" : i === idx ? "font-medium text-ink-900" : "text-ink-400")}>
            {i < idx ? <Check className="size-4 text-emerald-600" /> : i === idx ? <Loader2 className="size-4 animate-spin text-brand-600" /> : <span className="size-4" />}
            {s.label}
          </li>
        ))}
      </ol>
      <p className="mt-6 text-xs text-ink-400">Most documents finish in under a minute. You can leave this page — the result will be saved in your history.</p>
    </div>
  );
}
