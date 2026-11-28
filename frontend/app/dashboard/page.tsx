"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileText, Plug, Plus, Sparkles, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, Progress, Skeleton } from "@/components/ui/misc";
import { StatusBadge } from "@/components/conversion/status-badge";
import type { Conversion, DocumentRec, Plan, Subscription } from "@/types";

interface Summary {
  name: string;
  totals: { documents: number; successful: number; failed: number; processing: number };
  usage: { used: number; limit: number };
  plan: Plan;
  subscription: Subscription | null;
  recent_documents: DocumentRec[];
  recent_conversions: Conversion[];
  integrations: string[];
}

export default function DashboardHome() {
  const { data, isLoading } = useQuery({ queryKey: ["dashboard"], queryFn: () => api<Summary>("/dashboard/summary") });

  if (isLoading || !data)
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-64" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}
        </div>
        <Skeleton className="h-64" />
      </div>
    );

  const usagePct = data.usage.limit ? (data.usage.used / data.usage.limit) * 100 : 0;
  const isNew = data.totals.documents === 0;
  const stats = [
    { label: "Documents processed", value: data.totals.documents, icon: FileText, tone: "text-brand-600" },
    { label: "Successful conversions", value: data.totals.successful, icon: CheckCircle2, tone: "text-emerald-600" },
    { label: "Failed conversions", value: data.totals.failed, icon: XCircle, tone: "text-red-600" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink-950">Welcome, {data.name.split(" ")[0]}</h1>
          <p className="mt-1 text-sm text-ink-500">Turn your next questionnaire into a digital form.</p>
        </div>
        <Button asChild size="lg">
          <Link href="/dashboard/new">
            <Plus /> New conversion
          </Link>
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label}>
            <CardContent className="flex items-start justify-between p-5">
              <div>
                <p className="text-sm text-ink-500">{s.label}</p>
                <p className="mt-2 text-3xl font-semibold text-ink-950">{s.value}</p>
              </div>
              <s.icon className={`size-5 ${s.tone}`} aria-hidden />
            </CardContent>
          </Card>
        ))}
        <Card>
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm text-ink-500">This month</p>
              <Link href="/dashboard/billing" className="text-xs font-medium text-brand-600 hover:underline">
                {data.plan.name} plan
              </Link>
            </div>
            <p className="mt-2 text-3xl font-semibold text-ink-950">
              {data.usage.used}
              <span className="text-base font-normal text-ink-400"> / {data.usage.limit}</span>
            </p>
            <Progress value={usagePct} className="mt-3" />
            {usagePct >= 100 && (
              <p className="mt-2 flex items-center gap-1 text-xs text-amber-700">
                <AlertTriangle className="size-3" /> Limit reached — upgrade to continue.
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {isNew ? (
        <EmptyState
          icon={Sparkles}
          title="Convert your first document"
          description="Upload a Word document or PDF questionnaire. FormPilot will extract the questions and prepare a form you can publish."
          action={
            <Button asChild>
              <Link href="/dashboard/new">Upload a document</Link>
            </Button>
          }
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle>Recent conversions</CardTitle>
              <Link href="/dashboard/conversions" className="text-sm text-brand-600 hover:underline">
                View all
              </Link>
            </CardHeader>
            <CardContent className="p-0">
              <ul className="divide-y divide-ink-100">
                {data.recent_conversions.map((c) => (
                  <li key={c.id}>
                    <Link href={`/dashboard/conversions/${c.id}`} className="flex items-center justify-between gap-4 px-5 py-3.5 hover:bg-ink-50">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-ink-900">{c.title || c.document?.original_filename}</p>
                        <p className="text-xs text-ink-500">
                          {c.question_count} questions · {formatDate(c.created_at, true)}
                        </p>
                      </div>
                      <StatusBadge status={c.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Recent documents</CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2.5">
                  {data.recent_documents.map((d) => (
                    <li key={d.id} className="flex items-center gap-2 text-sm">
                      <FileText className="size-4 shrink-0 text-ink-400" />
                      <span className="truncate text-ink-700">{d.original_filename}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Integrations</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex items-center justify-between">
                  <span>Google Forms</span>
                  <span className={data.integrations.includes("google") ? "text-emerald-700" : "text-ink-400"}>
                    {data.integrations.includes("google") ? "Connected" : "Not connected"}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Microsoft Forms</span>
                  <span className="text-ink-500">Quick Import export</span>
                </div>
                <Button variant="secondary" size="sm" asChild className="w-full">
                  <Link href="/dashboard/integrations">
                    <Plug /> Manage integrations
                  </Link>
                </Button>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
