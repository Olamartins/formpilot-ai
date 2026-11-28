"use client";

import { useState } from "react";
import { AlertTriangle, Check, Info, Pencil, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label, Select, Textarea } from "@/components/ui/input";
import { CHOICE_TYPES, changeType, optionsFromLines } from "@/lib/form-edit";
import { cn, pct } from "@/lib/utils";
import type { FormSchema, Question, QuestionType, Section } from "@/types";
import { TYPE_LABELS } from "./status-badge";

const EDITABLE_TYPES = Object.keys(TYPE_LABELS).filter((t) => t !== "section") as QuestionType[];

function ConfidenceBadge({ v, threshold = 0.7 }: { v: number; threshold?: number }) {
  return <Badge tone={v >= 0.9 ? "success" : v >= threshold ? "neutral" : "warning"}>{pct(v)} confidence</Badge>;
}

function QuestionPreview({ q }: { q: Question }) {
  const correct = new Set(q.answer_key?.correct_values ?? []);
  if (CHOICE_TYPES.includes(q.type))
    return (
      <ul className="mt-3 space-y-1.5">
        {q.options.map((o) => (
          <li key={o.value} className="flex items-center gap-2 text-sm text-ink-700">
            <span className={cn("size-3.5 shrink-0 border border-ink-300", q.type === "multiple_choice" ? "rounded" : "rounded-full")} />
            {o.label}
            {correct.has(o.value) && <Check className="size-3.5 text-emerald-600" aria-label="Correct answer" />}
          </li>
        ))}
        {q.allow_other && <li className="text-sm text-ink-500 italic">Other…</li>}
      </ul>
    );
  if (q.type === "likert" && q.scale)
    return (
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[420px] text-xs">
          <thead>
            <tr>
              <th />
              {q.scale.labels.map((l) => (
                <th key={l} className="px-1 py-1 text-center font-medium text-ink-500">
                  {l}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(q.statements.length ? q.statements : [""]).map((s, i) => (
              <tr key={i} className="border-t border-ink-100">
                <td className="py-1.5 pr-2 text-ink-700">{s}</td>
                {q.scale!.labels.map((l) => (
                  <td key={l} className="text-center">
                    <span className="inline-block size-3 rounded-full border border-ink-300" />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  if (q.type === "rating" && q.scale)
    return (
      <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs text-ink-500">
        {q.scale.min_label && <span>{q.scale.min_label}</span>}
        {Array.from({ length: q.scale.max - q.scale.min + 1 }, (_, i) => q.scale!.min + i).map((n) => (
          <span key={n} className="flex size-7 items-center justify-center rounded-md border border-ink-200 text-ink-700">
            {n}
          </span>
        ))}
        {q.scale.max_label && <span>{q.scale.max_label}</span>}
      </div>
    );
  const placeholder = { long_text: "Long answer text", date: "dd / mm / yyyy", number: "Number" }[q.type as string] ?? "Short answer text";
  return <div className={cn("mt-3 rounded-md border-b border-dashed border-ink-300 pb-1 text-sm text-ink-400", q.type === "long_text" && "pb-6")}>{placeholder}</div>;
}

function QuestionEditor({ q, onChange, onDone }: { q: Question; onChange: (q: Question) => void; onDone: () => void }) {
  return (
    <div className="mt-3 space-y-3 rounded-xl bg-ink-50 p-4">
      <div className="space-y-1.5">
        <Label htmlFor={`t-${q.id}`}>Question text</Label>
        <Textarea id={`t-${q.id}`} value={q.text} onChange={(e) => onChange({ ...q, text: e.target.value })} className="min-h-16" />
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor={`ty-${q.id}`}>Question type</Label>
          <Select id={`ty-${q.id}`} value={q.type} onChange={(e) => onChange(changeType(q, e.target.value as QuestionType))}>
            {EDITABLE_TYPES.map((t) => (
              <option key={t} value={t}>
                {TYPE_LABELS[t]}
              </option>
            ))}
          </Select>
        </div>
        <label className="flex items-center gap-2 self-end pb-2 text-sm text-ink-700">
          <input type="checkbox" className="size-4 accent-brand-600" checked={q.required} onChange={(e) => onChange({ ...q, required: e.target.checked })} />
          Required
        </label>
      </div>
      {CHOICE_TYPES.includes(q.type) && q.type !== "true_false" && (
        <div className="space-y-1.5">
          <Label htmlFor={`o-${q.id}`}>Options (one per line)</Label>
          <Textarea
            id={`o-${q.id}`}
            defaultValue={q.options.map((o) => o.label).join("\n")}
            onBlur={(e) => onChange({ ...q, options: optionsFromLines(e.target.value), answer_key: null })}
            className="min-h-24"
          />
        </div>
      )}
      {q.type === "likert" && q.scale && (
        <>
          <div className="space-y-1.5">
            <Label htmlFor={`sl-${q.id}`}>Scale labels (one per line, 2–11)</Label>
            <Textarea
              id={`sl-${q.id}`}
              defaultValue={q.scale.labels.join("\n")}
              onBlur={(e) => {
                const labels = e.target.value.split("\n").map((s) => s.trim()).filter(Boolean).slice(0, 11);
                if (labels.length >= 2) onChange({ ...q, scale: { min: 1, max: labels.length, labels, min_label: labels[0], max_label: labels[labels.length - 1] } });
              }}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`st-${q.id}`}>Statements (one per line; leave empty for a single question)</Label>
            <Textarea id={`st-${q.id}`} defaultValue={q.statements.join("\n")} onBlur={(e) => onChange({ ...q, statements: e.target.value.split("\n").map((s) => s.trim()).filter(Boolean) })} />
          </div>
        </>
      )}
      {q.type === "rating" && q.scale && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="space-y-1.5">
            <Label htmlFor={`mn-${q.id}`}>From</Label>
            <Select id={`mn-${q.id}`} value={q.scale.min} onChange={(e) => onChange({ ...q, scale: { ...q.scale!, min: Number(e.target.value) } })}>
              <option value={0}>0</option>
              <option value={1}>1</option>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`mx-${q.id}`}>To</Label>
            <Select id={`mx-${q.id}`} value={q.scale.max} onChange={(e) => onChange({ ...q, scale: { ...q.scale!, max: Number(e.target.value) } })}>
              {[2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`ml-${q.id}`}>Low label</Label>
            <Input id={`ml-${q.id}`} value={q.scale.min_label ?? ""} onChange={(e) => onChange({ ...q, scale: { ...q.scale!, min_label: e.target.value || null } })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`hl-${q.id}`}>High label</Label>
            <Input id={`hl-${q.id}`} value={q.scale.max_label ?? ""} onChange={(e) => onChange({ ...q, scale: { ...q.scale!, max_label: e.target.value || null } })} />
          </div>
        </div>
      )}
      <div className="flex justify-end">
        <Button size="sm" variant="secondary" onClick={onDone}>
          Done
        </Button>
      </div>
    </div>
  );
}

export function FormEditor({
  form,
  onChange,
  onDelete,
}: {
  form: FormSchema;
  onChange: (id: string, q: Question) => void;
  onDelete: (id: string) => void;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const renderSection = (s: Section, depth = 0) => (
    <div key={s.id} className={cn("space-y-3", depth > 0 && "ml-4 border-l border-ink-200 pl-4")}>
      {(s.title || s.description) && (
        <div className="pt-2">
          {s.title && <h3 className="text-base font-semibold text-ink-950">{s.title}</h3>}
          {s.description && <p className="text-sm text-ink-500">{s.description}</p>}
        </div>
      )}
      {s.questions.map((q) => {
        const issues = q.warnings.filter((w) => w.severity !== "info");
        const notes = q.warnings.filter((w) => w.severity === "info");
        return (
          <div key={q.id} className={cn("rounded-xl border bg-white p-4", issues.length ? "border-amber-300" : "border-ink-200")} data-testid="question-card">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="brand">{TYPE_LABELS[q.type]}</Badge>
                  <ConfidenceBadge v={q.confidence} />
                  {q.required && <Badge tone="danger">Required</Badge>}
                </div>
                <p className="mt-2 font-medium text-ink-900">
                  {q.number && <span className="mr-1 text-ink-400">{q.number}.</span>}
                  {q.text || <span className="text-red-600 italic">Missing question text</span>}
                </p>
                {q.description && <p className="mt-0.5 text-sm text-ink-500">{q.description}</p>}
              </div>
              <div className="flex shrink-0 gap-1">
                <Button variant="ghost" size="icon" aria-label="Edit question" onClick={() => setEditing(editing === q.id ? null : q.id)}>
                  <Pencil />
                </Button>
                <Button variant="ghost" size="icon" aria-label="Delete question" onClick={() => onDelete(q.id)}>
                  <Trash2 />
                </Button>
              </div>
            </div>
            {editing === q.id ? <QuestionEditor q={q} onChange={(nq) => onChange(q.id, nq)} onDone={() => setEditing(null)} /> : <QuestionPreview q={q} />}
            {(issues.length > 0 || notes.length > 0) && (
              <ul className="mt-3 space-y-1">
                {issues.map((w, i) => (
                  <li key={`w${i}`} className="flex items-start gap-1.5 text-xs text-amber-800">
                    <AlertTriangle className="mt-0.5 size-3.5 shrink-0" /> {w.message}
                  </li>
                ))}
                {notes.map((w, i) => (
                  <li key={`n${i}`} className="flex items-start gap-1.5 text-xs text-ink-500">
                    <Info className="mt-0.5 size-3.5 shrink-0" /> {w.message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
      {(s.sections ?? []).map((sub) => renderSection(sub, depth + 1))}
    </div>
  );
  return <div className="space-y-6">{form.sections.map((s) => renderSection(s))}</div>;
}
