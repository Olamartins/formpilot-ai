import type { FormSchema, Option, Question, QuestionType } from "@/types";

export const CHOICE_TYPES: QuestionType[] = ["single_choice", "multiple_choice", "dropdown", "true_false"];

export function slug(label: string, i: number) {
  const s = label
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 60);
  return s || `option_${i + 1}`;
}

export function optionsFromLines(text: string): Option[] {
  const seen = new Set<string>();
  return text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
    .map((label, i) => {
      let value = slug(label, i);
      let n = 2;
      const base = value;
      while (seen.has(value)) value = `${base}_${n++}`;
      seen.add(value);
      return { label, value };
    });
}

/** Change a question's type while keeping the schema valid. */
export function changeType(q: Question, type: QuestionType): Question {
  const next: Question = { ...q, type };
  if (type === "true_false") next.options = [{ label: "True", value: "true" }, { label: "False", value: "false" }];
  if (type === "likert") {
    const labels = q.scale?.labels?.length ? q.scale.labels : q.options.length >= 2 ? q.options.map((o) => o.label) : ["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"];
    next.scale = { min: 1, max: labels.length, labels, min_label: labels[0], max_label: labels[labels.length - 1] };
    next.options = [];
  } else if (type === "rating") {
    next.scale = { min: q.scale?.min ?? 1, max: q.scale?.max && q.scale.max <= 10 ? q.scale.max : 5, labels: [], min_label: q.scale?.min_label ?? null, max_label: q.scale?.max_label ?? null };
    next.options = [];
  } else {
    next.scale = null;
    next.statements = [];
  }
  if (!CHOICE_TYPES.includes(type)) {
    next.options = type === "likert" || type === "rating" ? next.options : [];
    next.allow_other = false;
  }
  if (next.answer_key && !CHOICE_TYPES.includes(type)) next.answer_key = null;
  return next;
}

export function updateQuestion(form: FormSchema, id: string, fn: (q: Question) => Question): FormSchema {
  const walk = (sections: FormSchema["sections"]): FormSchema["sections"] =>
    sections.map((s) => ({ ...s, questions: s.questions.map((q) => (q.id === id ? fn(q) : q)), sections: walk(s.sections ?? []) }));
  return { ...form, sections: walk(form.sections) };
}

export function removeQuestion(form: FormSchema, id: string): FormSchema {
  const walk = (sections: FormSchema["sections"]): FormSchema["sections"] =>
    sections.map((s) => ({ ...s, questions: s.questions.filter((q) => q.id !== id), sections: walk(s.sections ?? []) }));
  return { ...form, sections: walk(form.sections) };
}

export function countQuestions(form: FormSchema): number {
  const walk = (sections: FormSchema["sections"]): number => sections.reduce((n, s) => n + s.questions.length + walk(s.sections ?? []), 0);
  return walk(form.sections);
}
