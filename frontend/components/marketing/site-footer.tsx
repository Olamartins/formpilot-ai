import Link from "next/link";
import { Logo } from "@/components/brand/logo";

export function SiteFooter() {
  return (
    <footer className="border-t border-ink-200 bg-ink-50">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-4">
        <div className="md:col-span-2">
          <Logo />
          <p className="mt-3 max-w-sm text-sm text-ink-500">From document to digital form in minutes. Built for researchers, educators, HR teams and businesses everywhere.</p>
        </div>
        <div>
          <p className="text-sm font-semibold text-ink-900">Product</p>
          <ul className="mt-3 space-y-2 text-sm text-ink-600">
            <li><Link href="/#how-it-works" className="hover:text-ink-950">How it works</Link></li>
            <li><Link href="/#pricing" className="hover:text-ink-950">Pricing</Link></li>
            <li><Link href="/#faq" className="hover:text-ink-950">FAQ</Link></li>
            <li><Link href="/register" className="hover:text-ink-950">Create account</Link></li>
          </ul>
        </div>
        <div>
          <p className="text-sm font-semibold text-ink-900">Legal</p>
          <ul className="mt-3 space-y-2 text-sm text-ink-600">
            <li><Link href="/privacy" className="hover:text-ink-950">Privacy policy</Link></li>
            <li><Link href="/terms" className="hover:text-ink-950">Terms of service</Link></li>
            <li><a href="mailto:support@formpilot.ai" className="hover:text-ink-950">Contact support</a></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-ink-200 py-5 text-center text-xs text-ink-500">
        © {new Date().getFullYear()} FormPilot AI. Google Forms is a trademark of Google LLC. Microsoft Forms is a trademark of Microsoft Corporation. FormPilot AI is not affiliated with either.
      </div>
    </footer>
  );
}
