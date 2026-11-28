import type { Metadata } from "next";
import { SiteNav } from "@/components/marketing/site-nav";
import { SiteFooter } from "@/components/marketing/site-footer";

export const metadata: Metadata = { title: "Privacy policy", description: "How FormPilot AI collects, uses and protects your data." };

export default function PrivacyPage() {
  return (
    <>
      <SiteNav />
      <main className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-ink-950">Privacy policy</h1>
        <p className="mt-2 text-sm text-ink-500">This is a template for review by your legal counsel before launch.</p>
        <div className="mt-8 space-y-6 text-sm leading-6 text-ink-700 [&_h2]:text-base [&_h2]:font-semibold [&_h2]:text-ink-950">
          <section>
            <h2>What we collect</h2>
            <p>Account details (name, email, organisation), the documents you upload, the forms generated from them, billing records from our payment processor, and security logs (such as sign-in events and IP addresses).</p>
          </section>
          <section>
            <h2>How we use it</h2>
            <p>Solely to provide the service: converting your documents, publishing forms at your request, billing, security and support. We do not sell personal data and we do not use your documents to train AI models.</p>
          </section>
          <section>
            <h2>AI processing</h2>
            <p>By default, documents are processed by FormPilot&apos;s own rule-based engine. If you enable AI-assisted extraction in Settings, document text is sent to our AI provider (Anthropic) only to produce your form. You can withdraw this consent at any time.</p>
          </section>
          <section>
            <h2>Connected accounts</h2>
            <p>When you connect Google, we request only permission to create and edit Google Forms you own. Access tokens are encrypted at rest and you can disconnect at any time, which revokes our access.</p>
          </section>
          <section>
            <h2>Retention and deletion</h2>
            <p>Original uploads are deleted automatically after your chosen retention period (90 days by default). You can delete individual documents or your entire account from Settings; deletion removes stored files and associated records.</p>
          </section>
          <section>
            <h2>Your rights</h2>
            <p>We process personal data in line with the Nigeria Data Protection Act 2023 and, where applicable, the GDPR. You may request access, correction, portability or erasure of your data, and object to or restrict processing, by contacting privacy@formpilot.ai.</p>
          </section>
          <section>
            <h2>Security</h2>
            <p>Data is encrypted in transit (HTTPS) and access is restricted to your account. Administrative access is logged and limited to what is needed to operate the service.</p>
          </section>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
