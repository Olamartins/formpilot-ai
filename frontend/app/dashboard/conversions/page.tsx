"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { History, Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, pct } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { DOC_TYPES, StatusBadge } from "@/components/conversion/status-badge";
import type { Conversion, Paged } from "@/types";

export default function ConversionsPage() {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [status, setStatus] = useState("");
  const [docType, setDocType] = useState("");
  const [page, setPage] = useState(1);
  useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(q);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [q]);

  const params = new URLSearchParams({ page: String(page), page_size: "15" });
  if (debounced) params.set("q", debounced);
  if (status) params.set("status", status);
  if (docType) params.set("document_type", docType);
  const { data, isLoading } = useQuery({
    queryKey: ["conversions", params.toString()],
    queryFn: () => api<Paged<Conversion>>(`/conversions?${params}`),
    placeholderData: keepPreviousData,
  });
  const filtered = !!(debounced || status || docType);

  return (
    <div>
      <PageHeader
        title="Conversion history"
        description="Every document you have converted, with its results and generated forms."
        actions={
          <Button asChild>
            <Link href="/dashboard/new">
              <Plus /> New conversion
            </Link>
          </Button>
        }
      />
      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_200px_180px]">
        <div className="relative">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-400" aria-hidden />
          <Input placeholder="Search by title or file name" value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" aria-label="Search conversions" />
        </div>
        <Select value={status} onChange={(e) => (setStatus(e.target.value), setPage(1))} aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="completed">Completed</option>
          <option value="completed_with_warnings">Completed with warnings</option>
          <option value="processing">Processing</option>
          <option value="failed">Failed</option>
        </Select>
        <Select value={docType} onChange={(e) => (setDocType(e.target.value), setPage(1))} aria-label="Filter by document type">
          <option value="">All document types</option>
          {DOC_TYPES.map((t) => (
            <option key={t} value={t} className="capitalize">
              {t[0].toUpperCase() + t.slice(1)}
            </option>
          ))}
        </Select>
      </div>
      {isLoading ? (
        <Skeleton className="h-72" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={History}
          title={filtered ? "No matching conversions" : "No conversions yet"}
          description={filtered ? "Try a different search or filter." : "Your converted documents will appear here."}
          action={
            !filtered && (
              <Button asChild>
                <Link href="/dashboard/new">Convert a document</Link>
              </Button>
            )
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="bg-ink-50 text-left text-xs text-ink-500">
                <tr>
                  <th className="px-4 py-3 font-medium">Document</th>
                  <th className="px-4 py-3 font-medium">Type</th>
                  <th className="px-4 py-3 font-medium">Questions</th>
                  <th className="px-4 py-3 font-medium">Confidence</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-100">
                {data.items.map((c) => (
                  <tr key={c.id} className="hover:bg-ink-50">
                    <td className="max-w-[260px] px-4 py-3">
                      <Link href={`/dashboard/conversions/${c.id}`} className="block truncate font-medium text-ink-900 hover:text-brand-700">
                        {c.title || c.document?.original_filename}
                      </Link>
                      <span className="block truncate text-xs text-ink-500">{c.document?.original_filename}</span>
                    </td>
                    <td className="px-4 py-3 capitalize text-ink-600">{c.document_type ?? "—"}</td>
                    <td className="px-4 py-3 text-ink-600">{c.question_count}</td>
                    <td className="px-4 py-3 text-ink-600">{pct(c.overall_confidence)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-ink-500">{formatDate(c.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {data && <Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />}
    </div>
  );
}
