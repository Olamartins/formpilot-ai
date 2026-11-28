"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, PageHeader, Progress, Skeleton } from "@/components/ui/misc";
import { Badge } from "@/components/ui/badge";
import { PricingGrid, usePlans } from "@/components/marketing/pricing";
import type { Plan, Subscription } from "@/types";

interface Sub {
  plan: Plan;
  subscription: Subscription | null;
  usage: { used: number; limit: number };
}
interface PaymentRow {
  id: string;
  plan_code: string;
  reference: string;
  amount_minor: number;
  currency: string;
  status: string;
  created_at: string;
}

export default function BillingPage() {
  const qc = useQueryClient();
  const sub = useQuery({ queryKey: ["subscription"], queryFn: () => api<Sub>("/subscriptions") });
  const history = useQuery({ queryKey: ["payments"], queryFn: () => api<{ items: PaymentRow[] }>("/payments/history") });
  const plans = usePlans();
  const [busy, setBusy] = useState<string | null>(null);

  const checkout = async (p: Plan) => {
    setBusy(p.code);
    try {
      const r = await api<{ authorization_url: string }>("/subscriptions/checkout", { method: "POST", body: { plan_code: p.code } });
      window.location.href = r.authorization_url;
    } catch (e) {
      setBusy(null);
      toast.error(e instanceof ApiError ? e.message : "Could not start checkout.");
    }
  };
  const cancel = async (resume = false) => {
    if (!resume && !confirm("Cancel renewal? You keep your plan until the end of the current period.")) return;
    try {
      await api(resume ? "/subscriptions/resume" : "/subscriptions/cancel", { method: "POST" });
      qc.invalidateQueries({ queryKey: ["subscription"] });
      toast.success(resume ? "Subscription resumed." : "Renewal cancelled.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Request failed.");
    }
  };

  if (!sub.data) return <Skeleton className="h-96" />;
  const { plan, subscription, usage } = sub.data;

  return (
    <div className="space-y-8">
      <PageHeader title="Subscription & billing" description="Manage your plan, usage and payments." />
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Current plan</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="flex items-center gap-2">
              <p className="text-2xl font-semibold text-ink-950">{plan.name}</p>
              {subscription?.cancel_at_period_end && <Badge tone="warning">Ends {formatDate(subscription.current_period_end)}</Badge>}
            </div>
            {subscription ? (
              <p className="text-sm text-ink-500">
                {subscription.cancel_at_period_end ? "Access until" : "Renews / expires"} {formatDate(subscription.current_period_end)}
              </p>
            ) : (
              <p className="text-sm text-ink-500">Free forever. Upgrade any time.</p>
            )}
            {subscription && (
              <Button variant="secondary" size="sm" onClick={() => cancel(subscription.cancel_at_period_end)}>
                {subscription.cancel_at_period_end ? "Resume subscription" : "Cancel renewal"}
              </Button>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Usage this month</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-2xl font-semibold text-ink-950">
              {usage.used} <span className="text-base font-normal text-ink-400">of {usage.limit} conversions</span>
            </p>
            <Progress value={(usage.used / Math.max(1, usage.limit)) * 100} />
            <p className="text-xs text-ink-500">Allowance resets on the 1st of each month. Failed conversions are not counted.</p>
          </CardContent>
        </Card>
      </div>

      <section>
        <h2 className="mb-4 text-lg font-semibold text-ink-950">Plans</h2>
        {plans.data && !plans.data.payments_enabled && (
          <Alert tone="info" className="mb-4">
            Online payments are not configured on this server yet (PAYSTACK_SECRET_KEY). Contact support to upgrade.
          </Alert>
        )}
        {plans.data?.payments_test_mode && (
          <Alert tone="warning" className="mb-4">
            Payments are in Paystack <strong>test mode</strong>. No real money will be charged.
          </Alert>
        )}
        <PricingGrid
          cta={(p) =>
            p.code === plan.code ? (
              <Button variant="secondary" disabled>
                Current plan
              </Button>
            ) : p.is_custom_pricing ? (
              <Button variant="secondary" asChild>
                <a href="mailto:sales@formpilot.ai?subject=Enterprise%20plan">Contact sales</a>
              </Button>
            ) : p.price_minor === 0 ? (
              <Button variant="ghost" disabled={!subscription} onClick={() => cancel()}>
                {subscription ? "Downgrade at period end" : "Included"}
              </Button>
            ) : (
              <Button onClick={() => checkout(p)} loading={busy === p.code} disabled={!plans.data?.payments_enabled}>
                {plan.price_minor > p.price_minor ? "Switch" : "Upgrade"} to {p.name}
              </Button>
            )
          }
        />
        <p className="mt-3 text-xs text-ink-500">Payments are processed securely by Paystack. Access is granted only after the payment is verified by our server.</p>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Payment history</CardTitle>
        </CardHeader>
        <CardContent>
          {!history.data?.items.length ? (
            <p className="text-sm text-ink-500">No payments yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[480px] text-sm">
                <thead className="text-left text-xs text-ink-500">
                  <tr>
                    <th className="py-2">Date</th>
                    <th>Plan</th>
                    <th>Amount</th>
                    <th>Status</th>
                    <th>Reference</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-100">
                  {history.data.items.map((p) => (
                    <tr key={p.id}>
                      <td className="py-2.5">{formatDate(p.created_at)}</td>
                      <td className="capitalize">{p.plan_code}</td>
                      <td>{formatMoney(p.amount_minor, p.currency)}</td>
                      <td>
                        <Badge tone={p.status === "success" ? "success" : p.status === "pending" ? "neutral" : "danger"}>{p.status}</Badge>
                      </td>
                      <td className="font-mono text-xs text-ink-500">{p.reference}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
