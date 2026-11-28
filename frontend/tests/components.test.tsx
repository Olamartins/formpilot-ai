import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { UploadDropzone } from "@/components/conversion/upload-dropzone";
import { FormEditor } from "@/components/conversion/form-editor";
import { StatusBadge } from "@/components/conversion/status-badge";
import type { FormSchema } from "@/types";

describe("UploadDropzone", () => {
  it("accepts a valid file via the input", () => {
    const onFile = vi.fn();
    render(<UploadDropzone file={null} onFile={onFile} maxMb={5} />);
    const input = screen.getByTestId("file-input") as HTMLInputElement;
    const file = new File(["x"], "survey.docx");
    fireEvent.change(input, { target: { files: [file] } });
    expect(onFile).toHaveBeenCalledWith(file);
  });

  it("rejects unsupported files with a message", () => {
    const onFile = vi.fn();
    render(<UploadDropzone file={null} onFile={onFile} maxMb={5} />);
    fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["x"], "notes.txt")] } });
    expect(onFile).toHaveBeenCalledWith(null);
    expect(screen.getByRole("alert")).toHaveTextContent("Only Word");
  });

  it("accepts dropped files", () => {
    const onFile = vi.fn();
    render(<UploadDropzone file={null} onFile={onFile} maxMb={5} />);
    const file = new File(["x"], "quiz.pdf");
    fireEvent.drop(screen.getByRole("button", { name: /upload a document/i }), { dataTransfer: { files: [file] } });
    expect(onFile).toHaveBeenCalledWith(file);
  });

  it("shows file details with remove and replace actions and progress", () => {
    const onFile = vi.fn();
    render(<UploadDropzone file={new File(["abc"], "form.pdf")} onFile={onFile} maxMb={5} progress={40} />);
    expect(screen.getByText("form.pdf")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");
    fireEvent.click(screen.getByLabelText("Remove file"));
    expect(onFile).toHaveBeenCalledWith(null);
    expect(screen.getByLabelText("Replace file")).toBeInTheDocument();
  });
});

const form: FormSchema = {
  schema_version: "1.0",
  title: "Survey",
  description: "",
  document_type: "survey",
  language: "en",
  instructions: "",
  scoring: { is_quiz: false },
  warnings: [],
  unsupported: [],
  sections: [
    {
      id: "s1",
      title: "Section A",
      description: "",
      sections: [],
      questions: [
        {
          id: "q1",
          number: "1",
          text: "Which colour?",
          type: "single_choice",
          required: true,
          options: [
            { label: "Red", value: "red" },
            { label: "Blue", value: "blue" },
          ],
          allow_other: false,
          statements: [],
          confidence: 0.5,
          warnings: [{ code: "low_confidence", message: "Low extraction confidence (50%). Please review.", severity: "info" }],
        },
      ],
    },
  ],
};

describe("FormEditor", () => {
  it("renders sections, questions, options and warnings", () => {
    render(<FormEditor form={form} onChange={() => {}} onDelete={() => {}} />);
    expect(screen.getByText("Section A")).toBeInTheDocument();
    expect(screen.getByText("Which colour?")).toBeInTheDocument();
    expect(screen.getByText("Blue")).toBeInTheDocument();
    expect(screen.getByText("50% confidence")).toBeInTheDocument();
    expect(screen.getByText(/Please review/)).toBeInTheDocument();
  });

  it("edits question text and type", () => {
    const onChange = vi.fn();
    render(<FormEditor form={form} onChange={onChange} onDelete={() => {}} />);
    fireEvent.click(screen.getByLabelText("Edit question"));
    fireEvent.change(screen.getByLabelText("Question text"), { target: { value: "Favourite colour?" } });
    expect(onChange).toHaveBeenLastCalledWith("q1", expect.objectContaining({ text: "Favourite colour?" }));
    fireEvent.change(screen.getByLabelText("Question type"), { target: { value: "multiple_choice" } });
    expect(onChange).toHaveBeenLastCalledWith("q1", expect.objectContaining({ type: "multiple_choice" }));
  });

  it("deletes a question", () => {
    const onDelete = vi.fn();
    render(<FormEditor form={form} onChange={() => {}} onDelete={onDelete} />);
    fireEvent.click(screen.getByLabelText("Delete question"));
    expect(onDelete).toHaveBeenCalledWith("q1");
  });
});

describe("StatusBadge", () => {
  it("labels statuses", () => {
    render(<StatusBadge status="completed_with_warnings" />);
    expect(screen.getByText("Completed with warnings")).toBeInTheDocument();
  });
});
