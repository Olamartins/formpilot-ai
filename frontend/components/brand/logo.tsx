import Link from "next/link";
import { useId } from "react";
import { cn } from "@/lib/utils";

/** FormPilot AI mark: document lines turning into form checkboxes, with a "pilot" spark. */
export function LogoMark({ className }: { className?: string }) {
  // Unique gradient id per instance: a shared id breaks when the first copy is hidden (e.g. a collapsed sidebar).
  const gid = `fp-g-${useId().replace(/:/g, "")}`;
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8 shrink-0", className)} aria-hidden>
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#3b55f0" />
          <stop offset="1" stopColor="#6a45f5" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="28" height="28" rx="8" fill={`url(#${gid})`} />
      <rect x="8" y="9" width="4" height="4" rx="1.2" fill="#fff" />
      <rect x="14" y="10" width="10" height="2" rx="1" fill="#fff" opacity=".9" />
      <rect x="8" y="16" width="4" height="4" rx="1.2" fill="#fff" />
      <path d="M9 18l1 1 1.8-2" stroke="#3b55f0" strokeWidth="1.2" fill="none" strokeLinecap="round" />
      <rect x="14" y="17" width="7" height="2" rx="1" fill="#fff" opacity=".9" />
      <path d="M22.5 20.5l1.1 2.4 2.4 1.1-2.4 1.1-1.1 2.4-1.1-2.4-2.4-1.1 2.4-1.1z" fill="#fff" />
    </svg>
  );
}

export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("flex items-center gap-2 font-semibold tracking-tight text-ink-950", className)} aria-label="FormPilot AI home">
      <LogoMark />
      <span className="text-lg">
        FormPilot<span className="text-gradient"> AI</span>
      </span>
    </Link>
  );
}
