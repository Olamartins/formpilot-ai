"use client";

import { useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Badge } from "@/components/ui/badge";
import type { Paged } from "@/types";

interface AdminUser {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  email_verified: boolean;
  created_at: string;
  last_login_at: string | null;
  plan: string;
  usage: number;
  conversions: number;
}

export default function AdminUsers() {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({
    queryKey: ["admin-users", q, page],
    queryFn: () => api<Paged<AdminUser>>(`/admin/users?page=${page}&q=${encodeURIComponent(q)}`),
    placeholderData: keepPreviousData,
  });
  const patch = async (id: string, body: Record<string, unknown>) => {
    try {
      await api(`/admin/users/${id}`, { method: "PATCH", body });
      toast.success("User updated.");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Update failed.");
    }
  };
  return (
    <div>
      <PageHeader title="Users" description="Accounts, plans and usage. Document contents are never shown here." />
      <Input placeholder="Search by email" value={q} onChange={(e) => (setQ(e.target.value), setPage(1))} className="mb-4 max-w-sm" aria-label="Search users" />
      {isLoading || !data ? (
        <Skeleton className="h-72" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="bg-ink-50 text-left text-xs text-ink-500">
              <tr>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Plan</th>
                <th className="px-4 py-3">Usage (month)</th>
                <th className="px-4 py-3">Conversions</th>
                <th className="px-4 py-3">Joined</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-100">
              {data.items.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-2.5">
                    {u.email} {!u.email_verified && <Badge tone="warning">unverified</Badge>}
                  </td>
                  <td className="px-4 py-2.5">
                    <Select value={u.plan} onChange={(e) => patch(u.id, { plan_code: e.target.value })} className="h-8 w-32" aria-label="Plan">
                      {["free", "pro", "business", "enterprise"].map((p) => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </Select>
                  </td>
                  <td className="px-4 py-2.5">{u.usage}</td>
                  <td className="px-4 py-2.5">{u.conversions}</td>
                  <td className="px-4 py-2.5 text-ink-500">{formatDate(u.created_at)}</td>
                  <td className="px-4 py-2.5">
                    <Select value={u.role} onChange={(e) => patch(u.id, { role: e.target.value })} className="h-8 w-24" aria-label="Role">
                      <option value="user">user</option>
                      <option value="admin">admin</option>
                    </Select>
                  </td>
                  <td className="px-4 py-2.5">
                    <button className="text-xs font-medium text-brand-600 hover:underline" onClick={() => patch(u.id, { is_active: !u.is_active })}>
                      {u.is_active ? "Active · disable" : "Disabled · enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {data && <Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />}
    </div>
  );
}
