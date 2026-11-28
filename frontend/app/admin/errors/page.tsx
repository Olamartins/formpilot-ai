"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";

interface Err {
  kind: string;
  id: string;
  user_id: string;
  source: string | null;
  message: string | null;
  at: string | null;
}

export default function AdminErrors() {
  const { data } = useQuery({ queryKey: ["admin-errors"], queryFn: () => api<{ items: Err[] }>("/admin/errors") });
  if (!data) return <Skeleton className="h-72" />;
  return (
    <div>
      <PageHeader title="System errors" description="Recent failed conversions, publishing attempts and integration errors." />
      {data.items.length === 0 ? (
        <EmptyState icon={CheckCircle2} title="No recent errors" description="Everything is running smoothly." />
      ) : (
        <Card className="divide-y divide-ink-100">
          {data.items.map((e) => (
            <div key={`${e.kind}-${e.id}`} className="flex flex-col gap-1 p-4 text-sm sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <Badge tone="danger">{e.kind}</Badge>
                  <span className="text-xs text-ink-500">{e.source}</span>
                </div>
                <p className="mt-1 text-ink-800">{e.message}</p>
                <p className="font-mono text-xs text-ink-400">user {e.user_id}</p>
              </div>
              <span className="shrink-0 text-xs text-ink-500">{formatDate(e.at, true)}</span>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
