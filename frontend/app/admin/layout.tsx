import type { Metadata } from "next";
import { AppShell } from "@/components/dashboard/app-shell";

export const metadata: Metadata = { title: "Administration", robots: { index: false } };

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AppShell admin>{children}</AppShell>;
}
