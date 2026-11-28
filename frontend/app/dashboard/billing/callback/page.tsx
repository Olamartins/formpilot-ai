"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/misc";

/** Paystack redirects here. We never trust the redirect itself: the server
 *  verifies the transaction with Paystack before activating the plan. */
function Callback() {
  const params = useSearchParams();
  const reference = params.get("reference") ?? params.get("trxref");
  const qc = useQueryClient();
  const [state, setState] = useState<"verifying" | "success" | "pending" | "failed">("verifying");
  const [message, setMessage] = useState("");
  const ran = useRef(false);

  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    if (!reference) {
      setState("failed");
      setMessage("No payment reference was provided.");
      return;
    }
    api<{ payment: { status: string } }>("/subscriptions/verify", { method: "POST", body: { reference } })
      .then((r) => {
        qc.invalidateQueries({ queryKey: ["subscription"] });
        qc.invalidateQueries({ queryKey: ["dashboard"] });
        setState(r.payment.status === "success" ? "success" : r.payment.status === "pending" ? "pending" : "failed");
        if (r.payment.status !== "success") setMessage(`Payment status: ${r.payment.status}.`);
      })
      .catch((e) => {
        setState("failed");
        setMessage(e instanceof ApiError ? e.message : "Verification failed.");
      });
  }, [reference, qc]);

  return (
    <div className="mx-auto max-w-lg py-10">
      {state === "verifying" && (
        <p className="flex items-center justify-center gap-2 text-ink-600">
          <Loader2 className="size-5 animate-spin" /> Verifying your payment with Paystack…
        </p>
      )}
      {state === "success" && <Alert tone="success" title="Payment confirmed">Your plan has been upgraded. Thank you!</Alert>}
      {state === "pending" && <Alert tone="warning" title="Payment pending">{message} We will activate your plan as soon as Paystack confirms the payment.</Alert>}
      {state === "failed" && <Alert tone="danger" title="Payment not completed">{message} You have not been charged for an upgrade that did not complete.</Alert>}
      {state !== "verifying" && (
        <Button asChild className="mt-6 w-full">
          <Link href="/dashboard/billing">Back to billing</Link>
        </Button>
      )}
    </div>
  );
}

export default function BillingCallbackPage() {
  return (
    <Suspense>
      <Callback />
    </Suspense>
  );
}
