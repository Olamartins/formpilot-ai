"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, RotateCcw, Save, Trash2, Undo2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { countQuestions, removeQuestion, updateQuestion } from "@/lib/form-edit";
import { Button } from "@/components/ui/button";
import { Alert, Skeleton } from "@/components/ui/misc";
import { StatusBadge } from "@/components/conversion/status-badge";
import { ProcessingView } from "@/components/conversion/processing";
import { ConversionSummary } from "@/components/conversion/summary";
import { FormEditor } from "@/components/conversion/form-editor";
import { PublishPanel } from "@/components/conversion/publish-panel";
import type { Conversion, FormRecord, FormSchema } from "@/types";

export default function ConversionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const qc = useQueryClient();
  const conv = useQuery({
    queryKey: ["conversion", id],
    queryFn: () => api<{ conversion: Conversion }>(`/conversions/${id}`).then((r) => r.conversion),
    refetchInterval: (q) => (q.state.data && ["uploaded", "processing"].includes(q.state.data.status) ? 1500 : false),
  });
  const formId = conv.data?.form_id;
  const form = useQuery({
    queryKey: ["form", formId],
    queryFn: () => api<{ form: FormRecord }>(`/forms/${formId}`).then((r) => r.form),
    enabled: !!formId,
  });
  const [draft, setDraft] = useState<FormSchema | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (form.data) setDraft(null);
  }, [form.data?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (conv.isError)
    return (
      <Alert tone="danger" title="Conversion not found">
        It may have been deleted. <Link href="/dashboard/conversions" className="underline">Back to history</Link>
      </Alert>
    );
  if (!conv.data) return <Skeleton className="h-96" />;
  const c = conv.data;

  if (c.status === "uploaded" || c.status === "processing")
    return <ProcessingView stage={c.stage} progress={c.progress} filename={c.document?.original_filename} />;

  const schema = draft ?? form.data?.schema ?? null;
  const dirty = draft !== null;

  const save = async () => {
    if (!draft || !formId) return;
    setSaving(true);
    setSaveError(null);
    try {
      const r = await api<{ form: FormRecord }>(`/forms/${formId}`, { method: "PUT", body: draft });
      toast.success(`Saved as version ${r.form.version}`);
      setDraft(null);
      qc.setQueryData(["form", r.form.id], r.form);
      qc.invalidateQueries({ queryKey: ["conversion", id] });
    } catch (e) {
      setSaveError(e instanceof ApiError ? e.message : "Could not save changes.");
    } finally {
      setSaving(false);
    }
  };

  const retry = async () => {
    try {
      await api(`/conversions/${id}/retry`, { method: "POST" });
      qc.invalidateQueries({ queryKey: ["conversion", id] });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Retry failed.");
    }
  };

  const remove = async () => {
    if (!confirm("Delete this conversion and its generated forms? This cannot be undone.")) return;
    try {
      await api(`/conversions/${id}`, { method: "DELETE" });
      toast.success("Conversion deleted.");
      router.replace("/dashboard/conversions");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Delete failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3">
        <Link href="/dashboard/conversions" className="inline-flex w-fit items-center gap-1 text-sm text-ink-500 hover:text-ink-900">
          <ArrowLeft className="size-4" /> Conversion history
        </Link>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="truncate text-2xl font-semibold tracking-tight text-ink-950">{schema?.title ?? c.title ?? c.document?.original_filename}</h1>
              <StatusBadge status={c.status} />
            </div>
            <p className="mt-1 text-sm text-ink-500">
              {c.document?.original_filename} · {formatDate(c.created_at, true)}
              {form.data && ` · version ${form.data.version}`}
            </p>
          </div>
          <div className="flex gap-2">
            {c.status === "failed" && (
              <Button onClick={retry}>
                <RotateCcw /> Retry
              </Button>
            )}
            <Button variant="ghost" onClick={remove} aria-label="Delete conversion">
              <Trash2 />
            </Button>
          </div>
        </div>
      </div>

      {c.status === "failed" ? (
        <Alert tone="danger" title="This conversion failed">
          {c.error_message ?? "An unknown error occurred."} Failed conversions do not count towards your monthly allowance.
        </Alert>
      ) : (
        <>
          <ConversionSummary c={c} />
          <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
            <section aria-label="Extracted questions" className="min-w-0">
              <div className="mb-3 flex items-center justify-between gap-3">
                <h2 className="font-semibold text-ink-950">Extracted questions {schema && <span className="text-ink-400">({countQuestions(schema)})</span>}</h2>
                {dirty && (
                  <div className="flex gap-2">
                    <Button variant="ghost" size="sm" onClick={() => setDraft(null)}>
                      <Undo2 /> Discard
                    </Button>
                    <Button size="sm" onClick={save} loading={saving}>
                      <Save /> Save changes
                    </Button>
                  </div>
                )}
              </div>
              {saveError && <Alert tone="danger" className="mb-3">{saveError}</Alert>}
              {!schema ? (
                <Skeleton className="h-64" />
              ) : (
                <FormEditor
                  form={schema}
                  onChange={(qid, q) => setDraft(updateQuestion(schema, qid, () => q))}
                  onDelete={(qid) => setDraft(removeQuestion(schema, qid))}
                />
              )}
            </section>
            <aside className="space-y-4">
              {formId && <PublishPanel formId={formId} dirty={dirty} publications={form.data?.publications ?? []} />}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
