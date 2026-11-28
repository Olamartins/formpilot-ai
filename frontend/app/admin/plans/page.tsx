"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/input";
import { PageHeader, Skeleton } from "@/components/ui/misc";
import type { Plan } from "@/types";

export default function AdminPlans() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["admin-plans"], queryFn: () => api<{ items: Plan[] }>("/admin/plans") });
  if (!data) return <Skeleton className="h-96" />;
  return (
    <div>
      <PageHeader title="Subscription plans" description="Prices and limits here are used everywhere — landing page, billing and server-side enforcement." />
      <div className="grid gap-4 md:grid-cols-2">
        {data.items.map((p) => (
          <Card key={p.code}>
            <CardHeader>
              <CardTitle>{p.name} <span className="text-xs font-normal text-ink-400">({p.code})</span></CardTitle>
            </CardHeader>
            <CardContent>
              <form
                className="grid grid-cols-2 gap-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const fd = new FormData(e.currentTarget);
                  try {
                    await api(`/admin/plans/${p.code}`, {
                      method: "PATCH",
                      body: {
                        price_minor: Math.round(Number(fd.get("price")) * 100),
                        monthly_conversions: Number(fd.get("conversions")),
                        max_upload_mb: Number(fd.get("mb")),
                      },
                    });
                    toast.success(`${p.name} updated.`);
                    qc.invalidateQueries({ queryKey: ["admin-plans"] });
                    qc.invalidateQueries({ queryKey: ["plans"] });
                  } catch (err) {
                    toast.error(err instanceof ApiError ? err.message : "Update failed.");
                  }
                }}
              >
                <Field label={`Price (${p.currency}/month)`} htmlFor={`price-${p.code}`}>
                  <Input id={`price-${p.code}`} name="price" type="number" min={0} step="1" defaultValue={p.price_minor / 100} disabled={p.is_custom_pricing} />
                </Field>
                <Field label="Conversions / month" htmlFor={`c-${p.code}`}>
                  <Input id={`c-${p.code}`} name="conversions" type="number" min={0} defaultValue={p.monthly_conversions} />
                </Field>
                <Field label="Max upload (MB)" htmlFor={`mb-${p.code}`}>
                  <Input id={`mb-${p.code}`} name="mb" type="number" min={1} max={100} defaultValue={p.max_upload_mb} />
                </Field>
                <div className="flex items-end">
                  <Button type="submit" size="sm">Save</Button>
                </div>
              </form>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
