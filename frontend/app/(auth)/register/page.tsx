"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import type { z } from "zod";
import { api, ApiError } from "@/lib/api";
import { registerSchema } from "@/lib/validation";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/misc";
import { GoogleSignInButton } from "@/components/google-button";

type Values = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<Values>({
    resolver: zodResolver(registerSchema),
    defaultValues: { accept_terms: false },
  });

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    try {
      await api("/auth/register", { method: "POST", body: values });
      await qc.invalidateQueries({ queryKey: ["me"] });
      router.replace("/dashboard?welcome=1");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Registration failed.");
    }
  });

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight text-ink-950">Create your account</h1>
      <p className="mt-1 text-sm text-ink-500">Free plan · 3 conversions every month · no card required.</p>
      {error && (
        <Alert tone="danger" className="mt-5">
          {error}
        </Alert>
      )}
      <form onSubmit={onSubmit} className="mt-6 flex flex-col gap-4" noValidate>
        <Field label="Full name" htmlFor="full_name" error={formState.errors.full_name?.message}>
          <Input id="full_name" autoComplete="name" aria-invalid={!!formState.errors.full_name} {...register("full_name")} />
        </Field>
        <Field label="Email" htmlFor="email" error={formState.errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!formState.errors.email} {...register("email")} />
        </Field>
        <Field label="Password" htmlFor="password" error={formState.errors.password?.message} hint="At least 8 characters with letters and numbers.">
          <Input id="password" type="password" autoComplete="new-password" aria-invalid={!!formState.errors.password} {...register("password")} />
        </Field>
        <div>
          <label className="flex items-start gap-2 text-sm text-ink-600">
            <input type="checkbox" className="mt-0.5 size-4 rounded border-ink-300 accent-brand-600" {...register("accept_terms")} />
            <span>
              I agree to the{" "}
              <Link href="/terms" className="text-brand-600 hover:underline">
                Terms
              </Link>{" "}
              and{" "}
              <Link href="/privacy" className="text-brand-600 hover:underline">
                Privacy Policy
              </Link>
              .
            </span>
          </label>
          {formState.errors.accept_terms && <p className="mt-1 text-xs text-red-600">{formState.errors.accept_terms.message}</p>}
        </div>
        <Button type="submit" loading={formState.isSubmitting} className="w-full">
          Create account
        </Button>
      </form>
      <div className="my-5 flex items-center gap-3 text-xs text-ink-400">
        <span className="h-px flex-1 bg-ink-200" /> or <span className="h-px flex-1 bg-ink-200" />
      </div>
      <GoogleSignInButton label="Sign up with Google" />
      <p className="mt-6 text-center text-sm text-ink-500">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-brand-600 hover:underline">
          Sign in
        </Link>
      </p>
    </>
  );
}
