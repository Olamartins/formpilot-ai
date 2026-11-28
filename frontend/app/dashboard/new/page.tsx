"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, Sparkles } from "lucide-react";
import { api, ApiError, uploadWithProgress } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Alert, PageHeader } from "@/components/ui/misc";
import { UploadDropzone } from "@/components/conversion/upload-dropzone";
import { useMe } from "@/hooks/use-auth";
import type { Conversion, DocumentRec, Plan } from "@/types";

export default function NewConversionPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { data: me } = useMe();
  const { data: sub } = useQuery({
    queryKey: ["subscription"],
    queryFn: () => api<{ plan: Plan; usage: { used: number; limit: number } }>("/subscriptions"),
  });
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);

  const maxMb = sub?.plan.max_upload_mb ?? 5;
  const atLimit = sub ? sub.usage.used >= sub.usage.limit : false;

  const start = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      setProgress(0);
      const { document } = await uploadWithProgress<{ document: DocumentRec }>("/documents/upload", file, setProgress);
      const { conversion } = await api<{ conversion: Conversion }>("/conversions", { method: "POST", body: { document_id: document.id } });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      router.push(`/dashboard/conversions/${conversion.id}`);
    } catch (e) {
      setBusy(false);
      setProgress(null);
      setError(e instanceof ApiError ? { message: e.message, code: e.code } : { message: "Something went wrong." });
    }
  };

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="New conversion" description="Upload a questionnaire, survey, quiz or assessment to convert it into a digital form." />
      {atLimit && (
        <Alert tone="warning" title="Monthly limit reached" className="mb-5">
          You have used all {sub?.usage.limit} conversions on the {sub?.plan.name} plan this month.{" "}
          <Link href="/dashboard/billing" className="font-medium underline">
            Upgrade your plan
          </Link>{" "}
          to continue.
        </Alert>
      )}
      <Card>
        <CardContent className="space-y-5 p-6">
          <UploadDropzone file={file} onFile={setFile} maxMb={maxMb} progress={progress} disabled={busy} />
          {error && (
            <Alert tone="danger" title="Could not start the conversion">
              {error.message}{" "}
              {(error.code === "conversion_limit_reached" || error.code === "file_too_large") && (
                <Link href="/dashboard/billing" className="font-medium underline">
                  View plans
                </Link>
              )}
            </Alert>
          )}
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="flex items-center gap-2 text-xs text-ink-500">
              <ShieldCheck className="size-4 text-emerald-600" />
              {me?.profile.ai_processing_consent
                ? "AI-assisted extraction is enabled for your account."
                : "Processed by FormPilot's built-in engine. Enable AI-assisted extraction in Settings for complex documents."}
            </p>
            <Button size="lg" onClick={start} disabled={!file || atLimit} loading={busy}>
              <Sparkles /> {busy ? (progress !== null && progress < 100 ? "Uploading…" : "Starting…") : "Convert document"}
            </Button>
          </div>
        </CardContent>
      </Card>
      <div className="mt-6 grid gap-4 text-sm text-ink-600 sm:grid-cols-3">
        {[
          ["Best results", "Numbered questions with options on separate lines or in tables."],
          ["Scanned PDFs", "Supported when OCR is available; clearer scans give better results."],
          ["Limits", `Up to ${maxMb} MB and 100 pages per document on your plan.`],
        ].map(([t, d]) => (
          <div key={t} className="rounded-xl border border-ink-200 bg-white p-4">
            <p className="font-medium text-ink-900">{t}</p>
            <p className="mt-1 text-ink-500">{d}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
