"use client";

import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { passwordSchema } from "@/lib/validation";
import { useMe } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/input";
import { PageHeader, Skeleton } from "@/components/ui/misc";
import type { User } from "@/types";

const profileSchema = z.object({
  full_name: z.string().trim().max(200),
  organisation: z.string().trim().max(200),
  country: z.string().trim().max(80),
});
const pwSchema = z
  .object({ current_password: z.string(), new_password: passwordSchema, confirm: z.string() })
  .refine((d) => d.new_password === d.confirm, { message: "Passwords do not match.", path: ["confirm"] });

export default function SettingsPage() {
  const { data: me } = useMe();
  const qc = useQueryClient();
  const setMe = (u: User) => qc.setQueryData(["me"], u);
  const profile = useForm<z.infer<typeof profileSchema>>({ resolver: zodResolver(profileSchema) });
  const pw = useForm<z.infer<typeof pwSchema>>({ resolver: zodResolver(pwSchema) });
  const [savingPrivacy, setSavingPrivacy] = useState(false);
  const [deletePw, setDeletePw] = useState("");
  const [deleteConfirm, setDeleteConfirm] = useState("");

  useEffect(() => {
    if (me) profile.reset({ full_name: me.profile.full_name, organisation: me.profile.organisation, country: me.profile.country });
  }, [me]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!me) return <Skeleton className="h-96" />;

  const update = async (body: Record<string, unknown>) => {
    const r = await api<{ user: User }>("/users/me", { method: "PUT", body });
    setMe(r.user);
  };

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Profile & settings" />
      <Card>
        <CardHeader>
          <CardTitle>Profile</CardTitle>
          <CardDescription>{me.email}</CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="grid gap-4 sm:grid-cols-2"
            onSubmit={profile.handleSubmit(async (v) => {
              try {
                await update(v);
                toast.success("Profile saved.");
              } catch (e) {
                toast.error(e instanceof ApiError ? e.message : "Could not save.");
              }
            })}
          >
            <Field label="Full name" htmlFor="full_name">
              <Input id="full_name" {...profile.register("full_name")} />
            </Field>
            <Field label="Organisation" htmlFor="organisation">
              <Input id="organisation" {...profile.register("organisation")} />
            </Field>
            <Field label="Country" htmlFor="country">
              <Input id="country" {...profile.register("country")} />
            </Field>
            <div className="flex items-end">
              <Button type="submit" loading={profile.formState.isSubmitting}>
                Save profile
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Privacy & data</CardTitle>
          <CardDescription>Control how your documents are processed and stored.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              className="mt-1 size-4 accent-brand-600"
              checked={me.profile.ai_processing_consent}
              disabled={savingPrivacy}
              onChange={async (e) => {
                setSavingPrivacy(true);
                try {
                  await update({ ai_processing_consent: e.target.checked });
                  toast.success(e.target.checked ? "AI-assisted extraction enabled." : "AI-assisted extraction disabled.");
                } catch {
                  toast.error("Could not update.");
                } finally {
                  setSavingPrivacy(false);
                }
              }}
            />
            <span className="text-sm">
              <span className="font-medium text-ink-900">Enable AI-assisted extraction</span>
              <span className="mt-0.5 block text-ink-500">
                Document text will be sent to our AI provider (Anthropic) solely to extract your form. It is not used for model training. When off, FormPilot&apos;s
                built-in engine processes documents on our servers only.
              </span>
            </span>
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Keep original uploads for" htmlFor="retention" hint="Generated forms are kept until you delete them.">
              <Select
                id="retention"
                value={me.profile.retention_days}
                onChange={async (e) => {
                  await update({ retention_days: Number(e.target.value) });
                  toast.success("Retention updated.");
                }}
              >
                <option value={7}>7 days</option>
                <option value={30}>30 days</option>
                <option value={90}>90 days</option>
                <option value={365}>1 year</option>
                <option value={0}>Until I delete them</option>
              </Select>
            </Field>
          </div>
        </CardContent>
      </Card>

      {me.has_password && (
        <Card>
          <CardHeader>
            <CardTitle>Password</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              className="grid gap-4 sm:grid-cols-3"
              onSubmit={pw.handleSubmit(async (v) => {
                try {
                  await api("/users/me/password", { method: "POST", body: { current_password: v.current_password, new_password: v.new_password } });
                  toast.success("Password changed. Other sessions were signed out.");
                  pw.reset();
                } catch (e) {
                  toast.error(e instanceof ApiError ? e.message : "Could not change password.");
                }
              })}
            >
              <Field label="Current password" htmlFor="cur" error={pw.formState.errors.current_password?.message}>
                <Input id="cur" type="password" autoComplete="current-password" {...pw.register("current_password")} />
              </Field>
              <Field label="New password" htmlFor="new" error={pw.formState.errors.new_password?.message}>
                <Input id="new" type="password" autoComplete="new-password" {...pw.register("new_password")} />
              </Field>
              <Field label="Confirm" htmlFor="conf" error={pw.formState.errors.confirm?.message}>
                <Input id="conf" type="password" autoComplete="new-password" {...pw.register("confirm")} />
              </Field>
              <div>
                <Button type="submit" loading={pw.formState.isSubmitting}>
                  Change password
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card className="border-red-200">
        <CardHeader>
          <CardTitle className="text-red-700">Delete account</CardTitle>
          <CardDescription>Permanently deletes your account, documents, conversions and connected integrations. This cannot be undone.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3">
          {me.has_password && (
            <Field label="Password" htmlFor="delpw">
              <Input id="delpw" type="password" value={deletePw} onChange={(e) => setDeletePw(e.target.value)} />
            </Field>
          )}
          <Field label='Type "DELETE" to confirm' htmlFor="delc">
            <Input id="delc" value={deleteConfirm} onChange={(e) => setDeleteConfirm(e.target.value)} />
          </Field>
          <div className="flex items-end">
            <Button
              variant="danger"
              disabled={deleteConfirm !== "DELETE"}
              onClick={async () => {
                try {
                  await api("/users/me", { method: "DELETE", body: { password: deletePw || null, confirm: deleteConfirm } });
                  qc.clear();
                  window.location.href = "/";
                } catch (e) {
                  toast.error(e instanceof ApiError ? e.message : "Could not delete account.");
                }
              }}
            >
              Delete my account
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
