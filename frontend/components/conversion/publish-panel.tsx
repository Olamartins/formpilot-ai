"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Braces, Download, ExternalLink, FileSpreadsheet, FileText, FileType2 } from "lucide-react";
import { api, ApiError, download } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert } from "@/components/ui/misc";
import type { Plan, Publication } from "@/types";

interface Integrations {
  items: { id: string; provider: string; account_email: string | null; status: string }[];
  available: { google: { configured: boolean } };
}

export function PublishPanel({ formId, dirty, publications }: { formId: string; dirty: boolean; publications: Publication[] }) {
  const qc = useQueryClient();
  const integrations = useQuery({ queryKey: ["integrations"], queryFn: () => api<Integrations>("/integrations") });
  const sub = useQuery({ queryKey: ["subscription"], queryFn: () => api<{ plan: Plan }>("/subscriptions") });
  const [publishing, setPublishing] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [result, setResult] = useState<{ pub: Publication; accepting: boolean | null } | null>(null);
  const [googleError, setGoogleError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState<string | null>(null);

  const google = integrations.data?.items.find((i) => i.provider === "google");
  const googleConfigured = integrations.data?.available.google.configured;
  const planAllowsGoogle = sub.data?.plan.features.google_forms;

  const connect = async () => {
    setConnecting(true);
    try {
      const r = await api<{ authorization_url: string }>("/integrations/google/connect", { method: "POST" });
      window.location.href = r.authorization_url;
    } catch (e) {
      setConnecting(false);
      toast.error(e instanceof ApiError ? e.message : "Could not start Google connection.");
    }
  };

  const publish = async () => {
    setPublishing(true);
    setGoogleError(null);
    try {
      const r = await api<{ publication: Publication; accepting_responses: boolean | null }>("/integrations/google/publish", {
        method: "POST",
        body: { form_id: formId, publish: true },
      });
      setResult({ pub: r.publication, accepting: r.accepting_responses });
      qc.invalidateQueries({ queryKey: ["form", formId] });
      toast.success("Google Form created.");
    } catch (e) {
      setGoogleError(e instanceof ApiError ? e.message : "Publishing failed.");
      qc.invalidateQueries({ queryKey: ["integrations"] });
    } finally {
      setPublishing(false);
    }
  };

  const dl = async (format: string, label: string) => {
    setDownloading(format);
    try {
      await download(`/forms/${formId}/export?format=${format}`);
      if (format === "microsoft") qc.invalidateQueries({ queryKey: ["form", formId] });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : `Could not download ${label}.`);
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="space-y-4">
      {dirty && <Alert tone="warning">You have unsaved edits. Save your changes before publishing or exporting.</Alert>}

      <Card>
        <CardHeader>
          <CardTitle>Google Forms</CardTitle>
          <CardDescription>Create this form directly in your Google account.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {integrations.isLoading ? null : !googleConfigured ? (
            <Alert tone="info">Google Forms publishing has not been configured on this server yet. Use the Microsoft or file exports below.</Alert>
          ) : !planAllowsGoogle ? (
            <>
              <p className="text-sm text-ink-600">Google Forms publishing is included in Pro and Business plans.</p>
              <Button asChild variant="secondary" className="w-full">
                <Link href="/dashboard/billing">Upgrade to publish</Link>
              </Button>
            </>
          ) : !google || google.status !== "connected" ? (
            <>
              {google?.status === "reauth_required" && <Alert tone="warning">Your Google connection expired. Reconnect to continue.</Alert>}
              <Button onClick={connect} loading={connecting} className="w-full">
                Connect Google account
              </Button>
              <p className="text-xs text-ink-500">We only request permission to create and edit forms you own.</p>
            </>
          ) : (
            <>
              <p className="text-xs text-ink-500">Connected as {google.account_email ?? "your Google account"}</p>
              <Button onClick={publish} loading={publishing} disabled={dirty} className="w-full">
                Publish to Google Forms
              </Button>
            </>
          )}
          {googleError && <Alert tone="danger">{googleError}</Alert>}
          {result && (
            <Alert tone={result.pub.is_published ? "success" : "warning"} title={result.pub.is_published ? "Form created and published" : "Form created (not yet published)"}>
              <div className="space-y-2">
                <p>
                  {result.pub.is_published
                    ? result.accepting
                      ? "Google reports the form is published and accepting responses. Who can respond depends on your Google account's sharing settings."
                      : "Google reports the form is published but not accepting responses yet."
                    : "Open the form in Google Forms and click Publish to start collecting responses."}
                </p>
                <div className="flex flex-wrap gap-3">
                  {result.pub.edit_url && (
                    <a href={result.pub.edit_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium underline">
                      Edit in Google Forms <ExternalLink className="size-3" />
                    </a>
                  )}
                  {result.pub.responder_url && (
                    <a href={result.pub.responder_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium underline">
                      Responder link <ExternalLink className="size-3" />
                    </a>
                  )}
                </div>
                {result.pub.skipped_items.length > 0 && (
                  <ul className="list-disc pl-4 text-xs">
                    {result.pub.skipped_items.map((s, i) => (
                      <li key={i}>{s.reason}</li>
                    ))}
                  </ul>
                )}
              </div>
            </Alert>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Microsoft Forms</CardTitle>
          <CardDescription>Microsoft Forms has no public API for creating forms, so FormPilot prepares a Quick Import document.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Button variant="secondary" className="w-full" onClick={() => dl("microsoft", "Microsoft document")} loading={downloading === "microsoft"} disabled={dirty}>
            <Download /> Download Microsoft Forms-compatible document
          </Button>
          <ol className="list-decimal space-y-1 pl-5 text-xs text-ink-600">
            <li>
              Open{" "}
              <a href="https://forms.office.com" target="_blank" rel="noreferrer" className="text-brand-600 underline">
                forms.office.com
              </a>{" "}
              and sign in.
            </li>
            <li>Select <strong>Quick import</strong> and choose the downloaded .docx file.</li>
            <li>Choose <strong>Form</strong> (or <strong>Quiz</strong> for tests) when asked.</li>
            <li>Review the imported questions, then click <strong>Collect responses</strong>.</li>
          </ol>
          <a
            href="https://support.microsoft.com/en-us/office/convert-a-word-or-pdf-form-or-quiz-to-microsoft-forms"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-xs text-brand-600 hover:underline"
          >
            Microsoft&apos;s Quick Import guide <ExternalLink className="size-3" />
          </a>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Other exports</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-2">
          {[
            ["json", "JSON", Braces],
            ["docx", "Word", FileText],
            ["pdf", "PDF", FileType2],
            ["csv", "CSV", FileSpreadsheet],
          ].map(([fmt, label, Icon]) => {
            const I = Icon as typeof Braces;
            return (
              <Button key={fmt as string} variant="secondary" size="sm" onClick={() => dl(fmt as string, label as string)} loading={downloading === fmt} disabled={dirty}>
                <I /> {label as string}
              </Button>
            );
          })}
        </CardContent>
      </Card>

      {publications.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Publishing history</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm">
              {publications.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-2">
                  <span className="text-ink-700">
                    {p.provider === "google_forms" ? "Google Forms" : "Microsoft export"} ·{" "}
                    <span className={p.status === "failed" ? "text-red-600" : "text-ink-500"}>{p.status}</span>
                  </span>
                  <span className="flex items-center gap-2 text-xs text-ink-400">
                    {formatDate(p.created_at, true)}
                    {p.edit_url && (
                      <a href={p.edit_url} target="_blank" rel="noreferrer" aria-label="Open in Google Forms">
                        <ExternalLink className="size-3.5 text-brand-600" />
                      </a>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
