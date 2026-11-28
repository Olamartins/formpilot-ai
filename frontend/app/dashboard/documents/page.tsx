"use client";

import Link from "next/link";
import { useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Download, FileText, Sparkles, Trash2 } from "lucide-react";
import { api, ApiError, download } from "@/lib/api";
import { formatBytes, formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Badge } from "@/components/ui/badge";
import type { DocumentRec, Paged } from "@/types";
import { useRouter } from "next/navigation";

export default function DocumentsPage() {
  const [page, setPage] = useState(1);
  const qc = useQueryClient();
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["documents", page],
    queryFn: () => api<Paged<DocumentRec>>(`/documents?page=${page}&page_size=15`),
    placeholderData: keepPreviousData,
  });

  const reconvert = async (d: DocumentRec) => {
    setBusy(d.id);
    try {
      const r = await api<{ conversion: { id: string } }>("/conversions", { method: "POST", body: { document_id: d.id } });
      router.push(`/dashboard/conversions/${r.conversion.id}`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not start conversion.");
      setBusy(null);
    }
  };

  const remove = async (d: DocumentRec) => {
    if (!confirm(`Delete "${d.original_filename}" and all of its conversions? This cannot be undone.`)) return;
    try {
      await api(`/documents/${d.id}`, { method: "DELETE" });
      toast.success("Document deleted.");
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Delete failed.");
    }
  };

  return (
    <div>
      <PageHeader title="My documents" description="Original files you have uploaded. Files are removed automatically after your retention period." />
      {isLoading ? (
        <Skeleton className="h-72" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents yet"
          description="Upload a Word or PDF questionnaire to get started."
          action={
            <Button asChild>
              <Link href="/dashboard/new">Upload a document</Link>
            </Button>
          }
        />
      ) : (
        <Card className="divide-y divide-ink-100">
          {data.items.map((d) => (
            <div key={d.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex min-w-0 items-center gap-3">
                <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                  <FileText className="size-5" />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-ink-900">{d.original_filename}</p>
                  <p className="text-xs text-ink-500">
                    {d.file_type.toUpperCase()} · {formatBytes(d.file_size)}
                    {d.page_count ? ` · ${d.page_count} pages` : ""} · {formatDate(d.created_at)}
                  </p>
                </div>
                {!d.available && <Badge>File removed</Badge>}
              </div>
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" disabled={!d.available} loading={busy === d.id} onClick={() => reconvert(d)}>
                  <Sparkles /> Convert again
                </Button>
                <Button variant="ghost" size="icon" disabled={!d.available} aria-label="Download original" onClick={() => download(`/documents/${d.id}/download`).catch(() => toast.error("Download failed."))}>
                  <Download />
                </Button>
                <Button variant="ghost" size="icon" aria-label="Delete document" onClick={() => remove(d)}>
                  <Trash2 />
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}
      {data && <Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />}
    </div>
  );
}
