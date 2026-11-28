"use client";

import { useRef, useState } from "react";
import { FileText, RefreshCw, UploadCloud, X } from "lucide-react";
import { cn, formatBytes } from "@/lib/utils";
import { validateFile } from "@/lib/validation";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/misc";

export interface DropzoneProps {
  file: File | null;
  onFile: (f: File | null) => void;
  maxMb: number;
  progress?: number | null;
  disabled?: boolean;
  error?: string | null;
}

export function UploadDropzone({ file, onFile, maxMb, progress, disabled, error }: DropzoneProps) {
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const pick = (f: File | undefined | null) => {
    if (!f) return;
    const err = validateFile(f, maxMb);
    setLocalError(err);
    onFile(err ? null : f);
  };
  const shownError = localError ?? error;

  return (
    <div>
      <input
        ref={input}
        type="file"
        accept=".docx,.pdf,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        className="sr-only"
        data-testid="file-input"
        onChange={(e) => {
          pick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      {!file ? (
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload a document"
          onClick={() => !disabled && input.current?.click()}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDrag(false);
            if (!disabled) pick(e.dataTransfer.files?.[0]);
          }}
          className={cn(
            "flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-14 text-center transition",
            drag ? "border-brand-500 bg-brand-50" : "border-ink-200 bg-white hover:border-brand-200 hover:bg-brand-50/40",
            disabled && "pointer-events-none opacity-60",
          )}
        >
          <div className="flex size-12 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
            <UploadCloud className="size-6" />
          </div>
          <div>
            <p className="font-medium text-ink-900">Drag and drop your document here</p>
            <p className="mt-1 text-sm text-ink-500">
              or <span className="font-medium text-brand-600">browse files</span> · Word (.docx) or PDF · up to {maxMb} MB
            </p>
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-ink-200 bg-white p-4">
          <div className="flex items-center gap-3">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
              <FileText className="size-5" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-ink-900">{file.name}</p>
              <p className="text-xs text-ink-500">
                {formatBytes(file.size)} · {file.name.toLowerCase().endsWith(".pdf") ? "PDF" : "Word document"}
              </p>
            </div>
            {!disabled && (
              <div className="flex gap-1">
                <Button variant="ghost" size="icon" onClick={() => input.current?.click()} aria-label="Replace file">
                  <RefreshCw />
                </Button>
                <Button variant="ghost" size="icon" onClick={() => onFile(null)} aria-label="Remove file">
                  <X />
                </Button>
              </div>
            )}
          </div>
          {progress != null && (
            <div className="mt-3 flex items-center gap-3">
              <Progress value={progress} />
              <span className="w-10 text-right text-xs text-ink-500">{progress}%</span>
            </div>
          )}
        </div>
      )}
      {shownError && (
        <p className="mt-2 text-sm text-red-600" role="alert">
          {shownError}
        </p>
      )}
    </div>
  );
}
