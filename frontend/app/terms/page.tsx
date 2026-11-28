import type { Metadata } from "next";
import { SiteNav } from "@/components/marketing/site-nav";
import { SiteFooter } from "@/components/marketing/site-footer";

export const metadata: Metadata = { title: "Terms of service", description: "The terms that govern use of FormPilot AI." };

export default function TermsPage() {
  return (
    <>
      <SiteNav />
      <main className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-ink-950">Terms of service</h1>
        <p className="mt-2 text-sm text-ink-500">This is a template for review by your legal counsel before launch.</p>
        <div className="mt-8 space-y-6 text-sm leading-6 text-ink-700 [&_h2]:text-base [&_h2]:font-semibold [&_h2]:text-ink-950">
          <section>
            <h2>The service</h2>
            <p>FormPilot AI converts documents you upload into structured digital forms. Automated extraction can make mistakes; you are responsible for reviewing generated forms before publishing them.</p>
          </section>
          <section>
            <h2>Your content</h2>
            <p>You keep all rights to the documents you upload and must have the right to upload them. You grant us a limited licence to process them only to provide the service.</p>
          </section>
          <section>
            <h2>Plans and billing</h2>
            <p>Paid plans are billed monthly in advance through our payment processor. Conversion allowances reset each calendar month and do not roll over. Cancelling stops renewal; access continues until the end of the paid period.</p>
          </section>
          <section>
            <h2>Acceptable use</h2>
            <p>Do not upload malicious files, attempt to access other users&apos; data, or use the service to collect data unlawfully.</p>
          </section>
          <section>
            <h2>Third-party services</h2>
            <p>Publishing to Google Forms and importing into Microsoft Forms are subject to those providers&apos; own terms.</p>
          </section>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
