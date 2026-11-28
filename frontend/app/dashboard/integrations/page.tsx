"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, ExternalLink } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, PageHeader, Skeleton } from "@/components/ui/misc";
import { Badge } from "@/components/ui/badge";

interface Integrations {
  items: { id: string; provider: string; account_email: string | null; status: string; scopes: string[]; last_error: string | null; connected_at: string }[];
  available: { google: { configured: boolean; scopes: string[] }; microsoft: { note: string } };
}

const MESSAGES: Record<string, [string, "success" | "danger" | "warning"]> = {
  connected: ["Google account connected.", "success"],
  denied: ["Google connection was cancelled.", "warning"],
  invalid_state: ["The Google connection link expired or was invalid. Please try again.", "danger"],
  exchange_failed: ["Google did not complete the connection. Please try again.", "danger"],
  missing_scope: ["Permission to manage Google Forms was not granted, so publishing will not work. Please reconnect and allow access.", "warning"],
};

function IntegrationsInner() {
  const qc = useQueryClient();
  const params = useSearchParams();
  const { data, isLoading } = useQuery({ queryKey: ["integrations"], queryFn: () => api<Integrations>("/integrations") });
  const [busy, setBusy] = useState(false);
  const flag = params.get("google");

  useEffect(() => {
    if (flag && MESSAGES[flag]) qc.invalidateQueries({ queryKey: ["integrations"] });
  }, [flag, qc]);

  const google = data?.items.find((i) => i.provider === "google");

  const connect = async () => {
    setBusy(true);
    try {
      const r = await api<{ authorization_url: string }>("/integrations/google/connect", { method: "POST" });
      window.location.href = r.authorization_url;
    } catch (e) {
      setBusy(false);
      toast.error(e instanceof ApiError ? e.message : "Could not connect.");
    }
  };
  const disconnect = async () => {
    if (!google || !confirm("Disconnect Google? FormPilot will lose access to create forms in your account.")) return;
    try {
      await api(`/integrations/${google.id}`, { method: "DELETE" });
      toast.success("Google disconnected and access revoked.");
      qc.invalidateQueries({ queryKey: ["integrations"] });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not disconnect.");
    }
  };

  return (
    <div className="max-w-3xl">
      <PageHeader title="Integrations" description="Connect publishing destinations." />
      {flag && MESSAGES[flag] && (
        <Alert tone={MESSAGES[flag][1]} className="mb-4">
          {MESSAGES[flag][0]}
        </Alert>
      )}
      {isLoading || !data ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="space-y-4">
          <Card>
            <CardHeader className="flex-row items-start justify-between gap-4">
              <div>
                <CardTitle>Google Forms</CardTitle>
                <CardDescription>Publish converted forms directly to your Google account via the official Google Forms API.</CardDescription>
              </div>
              {google?.status === "connected" ? <Badge tone="success">Connected</Badge> : google ? <Badge tone="warning">Reconnect needed</Badge> : <Badge>Not connected</Badge>}
            </CardHeader>
            <CardContent className="space-y-3">
              {!data.available.google.configured ? (
                <Alert tone="info">Google integration is not configured on this server. An administrator must set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.</Alert>
              ) : google ? (
                <>
                  <div className="text-sm text-ink-600">
                    <p className="flex items-center gap-2">
                      <CheckCircle2 className="size-4 text-emerald-600" /> {google.account_email ?? "Google account"} · since {formatDate(google.connected_at)}
                    </p>
                    {google.last_error && <p className="mt-1 text-xs text-red-600">Last error: {google.last_error}</p>}
                  </div>
                  <div className="flex gap-2">
                    {google.status !== "connected" && (
                      <Button onClick={connect} loading={busy}>
                        Reconnect
                      </Button>
                    )}
                    <Button variant="secondary" onClick={disconnect}>
                      Disconnect
                    </Button>
                  </div>
                </>
              ) : (
                <>
                  <p className="text-sm text-ink-600">FormPilot will request permission to create and edit Google Forms you own. Nothing else in your Google account is accessed.</p>
                  <Button onClick={connect} loading={busy}>
                    Connect Google account
                  </Button>
                </>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex-row items-start justify-between gap-4">
              <div>
                <CardTitle>Microsoft Forms</CardTitle>
                <CardDescription>{data.available.microsoft.note}</CardDescription>
              </div>
              <Badge tone="info">Export</Badge>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-ink-600">
                No connection is needed. Open any conversion and choose <strong>Download Microsoft Forms-compatible document</strong>, then upload it with Quick Import in Microsoft Forms.
              </p>
              <a
                href="https://support.microsoft.com/en-us/office/convert-a-word-or-pdf-form-or-quiz-to-microsoft-forms"
                target="_blank"
                rel="noreferrer"
                className="mt-2 inline-flex items-center gap-1 text-sm text-brand-600 hover:underline"
              >
                How Quick Import works <ExternalLink className="size-3.5" />
              </a>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function IntegrationsPage() {
  return (
    <Suspense>
      <IntegrationsInner />
    </Suspense>
  );
}
