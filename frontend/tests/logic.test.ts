import { describe, expect, it } from "vitest";
import { changeType, countQuestions, optionsFromLines, removeQuestion, updateQuestion } from "@/lib/form-edit";
import { loginSchema, registerSchema, resetSchema, validateFile } from "@/lib/validation";
import type { FormSchema, Question } from "@/types";

const q = (over: Partial<Question> = {}): Question => ({
  id: "q1",
  text: "Pick",
  type: "single_choice",
  required: false,
  options: [
    { label: "Yes", value: "yes" },
    { label: "No", value: "no" },
  ],
  allow_other: false,
  statements: [],
  confidence: 0.9,
  warnings: [],
  ...over,
});

const form: FormSchema = {
  schema_version: "1.0",
  title: "T",
  description: "",
  document_type: "survey",
  language: "en",
  instructions: "",
  sections: [{ id: "s1", title: "", description: "", questions: [q(), q({ id: "q2" })], sections: [] }],
  scoring: { is_quiz: false },
  warnings: [],
  unsupported: [],
};

describe("form editing", () => {
  it("builds unique option values from lines", () => {
    expect(optionsFromLines("Red\n\nBlue\nRed ")).toEqual([
      { label: "Red", value: "red" },
      { label: "Blue", value: "blue" },
      { label: "Red", value: "red_2" },
    ]);
  });
  it("converts choice options into likert labels", () => {
    const n = changeType(q({ options: optionsFromLines("Agree\nNeutral\nDisagree") }), "likert");
    expect(n.scale?.labels).toEqual(["Agree", "Neutral", "Disagree"]);
    expect(n.options).toEqual([]);
  });
  it("clears options and answer key for text types", () => {
    const n = changeType(q({ answer_key: { correct_values: ["yes"] } }), "short_text");
    expect(n.options).toEqual([]);
    expect(n.answer_key).toBeNull();
  });
  it("sets True/False options", () => {
    expect(changeType(q(), "true_false").options.map((o) => o.label)).toEqual(["True", "False"]);
  });
  it("updates and removes questions immutably", () => {
    const u = updateQuestion(form, "q2", (x) => ({ ...x, text: "Changed" }));
    expect(u.sections[0].questions[1].text).toBe("Changed");
    expect(form.sections[0].questions[1].text).toBe("Pick");
    expect(countQuestions(removeQuestion(form, "q1"))).toBe(1);
  });
});

describe("validation", () => {
  it("validates files by extension and size", () => {
    const f = (name: string, size: number) => new File([new Uint8Array(size)], name);
    expect(validateFile(f("a.docx", 10), 5)).toBeNull();
    expect(validateFile(f("a.pdf", 10), 5)).toBeNull();
    expect(validateFile(f("a.doc", 10), 5)).toMatch(/Legacy/);
    expect(validateFile(f("a.txt", 10), 5)).toMatch(/Only Word/);
    expect(validateFile(f("a.pdf", 0), 5)).toMatch(/empty/);
    expect(validateFile(f("a.pdf", 6 * 1024 * 1024), 5)).toMatch(/larger/);
  });
  it("enforces password rules and terms", () => {
    expect(registerSchema.safeParse({ full_name: "Ada", email: "a@b.co", password: "short", accept_terms: true }).success).toBe(false);
    expect(registerSchema.safeParse({ full_name: "Ada", email: "a@b.co", password: "abcdefgh", accept_terms: true }).success).toBe(false);
    expect(registerSchema.safeParse({ full_name: "Ada", email: "a@b.co", password: "abcdefg1", accept_terms: false }).success).toBe(false);
    expect(registerSchema.safeParse({ full_name: "Ada", email: "a@b.co", password: "abcdefg1", accept_terms: true }).success).toBe(true);
    expect(loginSchema.safeParse({ email: "bad", password: "x" }).success).toBe(false);
    expect(resetSchema.safeParse({ password: "abcdefg1", confirm: "abcdefg2" }).success).toBe(false);
  });
});
