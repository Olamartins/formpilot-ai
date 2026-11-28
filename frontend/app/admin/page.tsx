"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatMoney } from "@/lib/utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader, Skeleton } from "@/components/ui/misc";

interface Overview {
  users: { total: number; active_30d: number; new_7d: number };
  documents: number;
  conversions: { total: number; successful: number; failed: number; processing: number };
  ai: { input_tokens: number; output_tokens: number; cost_usd: number; provider: string };
  subscriptions: Record<string, number>;
  revenue: { currency: string; amount_minor: number }[];
  revenue_this_month: { currency: string; amount_minor: number }[];
  integration_errors: number;
  performance: { engine: string | null; count: number; avg_ms: number; avg_confidence: number }[];
}

export default function AdminOverview() {
  const { data } = useQuery({ queryKey: ["admin-overview"], queryFn: () => api<Overview>("/admin/overview") });
  const health = useQuery({ queryKey: ["health"], queryFn: () => fetch("/api/health/ready").then((r) => r.json() as Promise<{ status: string; checks: Record<string, unknown> }>) });
  if (!data) return <Skeleton className="h-96" />;
  const rev = (rows: Overview["revenue"]) => (rows.length ? rows.map((r) => formatMoney(r.amount_minor, r.currency)).join(" · ") : formatMoney(0));
  const stats = [
    ["Registered users", data.users.total, `${data.users.new_7d} new this week`],
    ["Active users (30d)", data.users.active_30d, ""],
    ["Documents processed", data.documents, ""],
    ["Successful conversions", data.conversions.successful, `${data.conversions.failed} failed · ${data.conversions.processing} in progress`],
    ["Revenue (all time)", rev(data.revenue), `This month: ${rev(data.revenue_this_month)}`],
    ["Integration errors", data.integration_errors, "Failed publishing attempts"],
  ] as const;
  return (
    <div className="space-y-6">
      <PageHeader title="Administration" description="Platform health, usage and revenue." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {stats.map(([l, v, s]) => (
          <Card key={l}>
            <CardContent className="p-5">
              <p className="text-sm text-ink-500">{l}</p>
              <p className="mt-2 text-2xl font-semibold text-ink-950">{v}</p>
              {s && <p className="mt-1 text-xs text-ink-500">{s}</p>}
            </CardContent>
          </Card>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Subscriptions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {Object.entries(data.subscriptions).map(([k, v]) => (
              <div key={k} className="flex justify-between capitalize">
                <span>{k}</span>
                <span className="font-medium">{v}</span>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>AI consumption</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between"><span>Provider</span><span className="font-medium">{data.ai.provider}</span></div>
            <div className="flex justify-between"><span>Input tokens</span><span className="font-medium">{data.ai.input_tokens.toLocaleString()}</span></div>
            <div className="flex justify-between"><span>Output tokens</span><span className="font-medium">{data.ai.output_tokens.toLocaleString()}</span></div>
            <div className="flex justify-between"><span>Estimated cost</span><span className="font-medium">${data.ai.cost_usd.toFixed(2)}</span></div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>System health</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {health.data ? (
              Object.entries(health.data.checks).map(([k, v]) => (
                <div key={k} className="flex justify-between">
                  <span>{k.replace(/_/g, " ")}</span>
                  <span className={v === false ? "text-red-600" : "text-emerald-700"}>{String(v)}</span>
                </div>
              ))
            ) : (
              <Skeleton className="h-24" />
            )}
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Processing performance</CardTitle>
        </CardHeader>
        <CardContent>
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-ink-500">
              <tr><th className="py-2">Engine</th><th>Conversions</th><th>Avg. time</th><th>Avg. confidence</th></tr>
            </thead>
            <tbody>
              {data.performance.map((p) => (
                <tr key={p.engine ?? "none"} className="border-t border-ink-100">
                  <td className="py-2">{p.engine ?? "—"}</td>
                  <td>{p.count}</td>
                  <td>{(p.avg_ms / 1000).toFixed(1)}s</td>
                  <td>{Math.round(p.avg_confidence * 100)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
