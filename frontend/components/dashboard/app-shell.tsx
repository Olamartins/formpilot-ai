"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import {
  CreditCard,
  FileText,
  History,
  LayoutDashboard,
  LifeBuoy,
  Loader2,
  LogOut,
  Menu,
  Plug,
  Plus,
  Settings,
  Shield,
  X,
} from "lucide-react";
import { Logo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { useLogout, useMe } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

const nav = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, exact: true },
  { href: "/dashboard/new", label: "New conversion", icon: Plus },
  { href: "/dashboard/documents", label: "My documents", icon: FileText },
  { href: "/dashboard/conversions", label: "Conversion history", icon: History },
  { href: "/dashboard/integrations", label: "Integrations", icon: Plug },
  { href: "/dashboard/billing", label: "Subscription & billing", icon: CreditCard },
  { href: "/dashboard/settings", label: "Profile & settings", icon: Settings },
  { href: "/dashboard/help", label: "Help & support", icon: LifeBuoy },
];

export function AppShell({ children, admin = false }: { children: React.ReactNode; admin?: boolean }) {
  const { data: me, isLoading } = useMe();
  const router = useRouter();
  const path = usePathname();
  const logout = useLogout();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!isLoading && me === null) router.replace(`/login?next=${encodeURIComponent(path)}`);
    if (!isLoading && me && admin && me.role !== "admin") router.replace("/dashboard");
  }, [isLoading, me, router, path, admin]);
  useEffect(() => setOpen(false), [path]);

  if (isLoading || !me || (admin && me.role !== "admin")) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Loader2 className="size-6 animate-spin text-brand-600" aria-label="Loading" />
      </div>
    );
  }

  const items = admin
    ? [
        { href: "/admin", label: "Admin overview", icon: Shield, exact: true },
        { href: "/admin/users", label: "Users", icon: LayoutDashboard },
        { href: "/admin/plans", label: "Plans", icon: CreditCard },
        { href: "/admin/errors", label: "System errors", icon: LifeBuoy },
        { href: "/dashboard", label: "Back to app", icon: History, exact: true },
      ]
    : nav;

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center px-5">
        <Logo href="/dashboard" />
      </div>
      <nav className="flex-1 space-y-1 px-3 py-2" aria-label="Dashboard">
        {items.map((n) => {
          const active = n.exact ? path === n.href : path.startsWith(n.href);
          return (
            <Link
              key={n.href}
              href={n.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition",
                active ? "bg-brand-50 font-medium text-brand-700" : "text-ink-700 hover:bg-ink-100",
              )}
              aria-current={active ? "page" : undefined}
            >
              <n.icon className="size-4" aria-hidden />
              {n.label}
            </Link>
          );
        })}
        {!admin && me.role === "admin" && (
          <Link href="/admin" className="mt-4 flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-ink-700 hover:bg-ink-100">
            <Shield className="size-4" aria-hidden /> Administration
          </Link>
        )}
      </nav>
      <div className="border-t border-ink-200 p-4">
        <p className="truncate text-sm font-medium text-ink-900">{me.profile.full_name || me.email}</p>
        <p className="truncate text-xs text-ink-500">{me.email}</p>
        <Button variant="ghost" size="sm" className="mt-2 w-full justify-start" onClick={logout}>
          <LogOut /> Sign out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-ink-50">
      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-ink-200 bg-white lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-ink-950/40" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-white shadow-lift">
            <button className="absolute top-4 right-4 rounded-lg p-1.5" onClick={() => setOpen(false)} aria-label="Close menu">
              <X className="size-5" />
            </button>
            {sidebar}
          </aside>
        </div>
      )}
      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-ink-200 bg-white/90 px-4 backdrop-blur lg:hidden">
          <button onClick={() => setOpen(true)} className="rounded-lg p-1.5" aria-label="Open menu">
            <Menu className="size-5" />
          </button>
          <Logo href="/dashboard" />
          <span className="w-8" />
        </header>
        {!me.email_verified && !admin && <VerifyBanner />}
        <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:py-8">{children}</main>
      </div>
    </div>
  );
}

function VerifyBanner() {
  const [sent, setSent] = useState(false);
  return (
    <div className="border-b border-amber-200 bg-amber-50 px-4 py-2.5 text-center text-sm text-amber-900">
      Please verify your email address to secure your account.{" "}
      <button
        className="font-medium underline disabled:opacity-60"
        disabled={sent}
        onClick={async () => {
          try {
            await api("/auth/resend-verification", { method: "POST" });
            setSent(true);
            toast.success("Verification email sent.");
          } catch (e) {
            toast.error(e instanceof ApiError ? e.message : "Could not send email.");
          }
        }}
      >
        {sent ? "Email sent" : "Resend email"}
      </button>
    </div>
  );
}
