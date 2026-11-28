"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { api } from "@/lib/api";
import { cn, formatMoney } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/misc";
import type { Plan } from "@/types";

export function usePlans() {
  return useQuery({ queryKey: ["plans"], queryFn: () => api<{ items: Plan[]; payments_enabled: boolean; payments_test_mode: boolean }>("/plans") });
}

export function PlanPrice({ plan }: { plan: Plan }) {
  if (plan.is_custom_pricing) return <span className="text-3xl font-semibold text-ink-950">Custom</span>;
  if (plan.price_minor === 0) return <span className="text-3xl font-semibold text-ink-950">Free</span>;
  return (
    <span className="flex items-baseline gap-1">
      <span className="text-3xl font-semibold text-ink-950">{formatMoney(plan.price_minor, plan.currency)}</span>
      <span className="text-sm text-ink-500">/ month</span>
    </span>
  );
}

/** Pricing is loaded from the API (single source of truth, editable by admins). */
export function PricingGrid({ cta }: { cta?: (plan: Plan) => React.ReactNode }) {
  const { data, isLoading, isError } = usePlans();
  if (isLoading)
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-96" />
        ))}
      </div>
    );
  if (isError || !data) return <p className="text-center text-sm text-ink-500">Pricing is temporarily unavailable. Please refresh shortly.</p>;
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {data.items.map((p) => {
        const featured = p.code === "pro";
        return (
          <div
            key={p.code}
            className={cn(
              "relative flex flex-col rounded-2xl border bg-white p-6 shadow-soft",
              featured ? "border-brand-500 ring-2 ring-brand-500/20" : "border-ink-200",
            )}
          >
            {featured && (
              <span className="bg-brand-gradient absolute -top-3 left-6 rounded-full px-3 py-0.5 text-xs font-medium text-white">Most popular</span>
            )}
            <h3 className="text-lg font-semibold text-ink-950">{p.name}</h3>
            <div className="mt-3 mb-5">
              <PlanPrice plan={p} />
            </div>
            <ul className="mb-6 flex flex-1 flex-col gap-2.5">
              {p.features.highlights.map((h) => (
                <li key={h} className="flex gap-2 text-sm text-ink-700">
                  <Check className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden />
                  {h}
                </li>
              ))}
            </ul>
            {cta ? (
              cta(p)
            ) : (
              <Button variant={featured ? "primary" : "secondary"} asChild>
                <Link href={p.is_custom_pricing ? "mailto:sales@formpilot.ai?subject=Enterprise%20plan" : `/register?plan=${p.code}`}>
                  {p.is_custom_pricing ? "Contact sales" : p.price_minor === 0 ? "Start free" : `Choose ${p.name}`}
                </Link>
              </Button>
            )}
          </div>
        );
      })}
    </div>
  );
}
