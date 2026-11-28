"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/misc";

function Verify() {
  const token = useSearchParams().get("token");
  const qc = useQueryClient();
  const [state, setState] = useState<"pending" | "ok" | "error">("pending");
  const [message, setMessage] = useState("");
  const ran = useRef(false);
  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    if (!token) {
      setState("error");
      setMessage("This verification link is missing its token.");
      return;
    }
    api("/auth/verify-email", { method: "POST", body: { token } })
      .then(() => {
        setState("ok");
        qc.invalidateQueries({ queryKey: ["me"] });
      })
      .catch((e) => {
        setState("error");
        setMessage(e instanceof ApiError ? e.message : "Verification failed.");
      });
  }, [token, qc]);
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink-950">Email verification</h1>
      <div className="mt-6">
        {state === "pending" && (
          <p className="flex items-center gap-2 text-sm text-ink-500">
            <Loader2 className="size-4 animate-spin" /> Verifying your email…
          </p>
        )}
        {state === "ok" && <Alert tone="success" title="Your email is verified">Thank you — your account is fully activated.</Alert>}
        {state === "error" && <Alert tone="danger" title="We could not verify your email">{message}</Alert>}
      </div>
      <Button asChild className="mt-6 w-full">
        <Link href="/dashboard">Go to dashboard</Link>
      </Button>
    </>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense>
      <Verify />
    </Suspense>
  );
}
