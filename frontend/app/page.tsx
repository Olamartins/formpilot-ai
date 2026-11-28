import Link from "next/link";
import {
  ArrowRight,
  BookOpenCheck,
  Briefcase,
  Building2,
  ClipboardList,
  FileCheck2,
  FileText,
  FileType2,
  GraduationCap,
  Layers,
  ListChecks,
  Megaphone,
  ScanText,
  ShieldCheck,
  Sparkles,
  Upload,
  Users,
  Wand2,
} from "lucide-react";
import { SiteNav } from "@/components/marketing/site-nav";
import { SiteFooter } from "@/components/marketing/site-footer";
import { HeroIllustration } from "@/components/marketing/hero-illustration";
import { PricingGrid } from "@/components/marketing/pricing";
import { Button } from "@/components/ui/button";

const steps = [
  { icon: Upload, title: "Upload", text: "Drop in a Word document or PDF — surveys, quizzes, research questionnaires or evaluation forms." },
  { icon: ScanText, title: "Understand", text: "FormPilot reads the layout, finds sections, numbering, questions, options and answer keys — with OCR when a page is scanned." },
  { icon: Wand2, title: "Convert", text: "Each question is classified (choice, Likert, rating, date, text…) and validated, with low-confidence items flagged for review." },
  { icon: FileCheck2, title: "Publish", text: "Create a Google Form in your account, or download a Word file ready for Microsoft Forms Quick Import." },
];

const features = [
  { icon: Sparkles, title: "AI question recognition", text: "Detects 10 question types including Likert grids, rating scales and true/false." },
  { icon: Layers, title: "Structure preserved", text: "Sections, numbering and option order stay exactly as they appear in your document." },
  { icon: ListChecks, title: "Validation & confidence", text: "Missing options, duplicates, numbering gaps and unclear scales are flagged — never silently guessed." },
  { icon: BookOpenCheck, title: "Quiz answer keys", text: "Recognises printed answer keys and marks, and carries them into Google Forms quizzes." },
  { icon: ShieldCheck, title: "Private by design", text: "Your documents stay in your account. AI processing by third parties only with your consent." },
  { icon: ClipboardList, title: "Every export you need", text: "Google Forms, Microsoft Forms-ready Word, JSON, PDF and CSV question structures." },
];

const audiences = [
  { icon: GraduationCap, title: "Students & researchers", text: "Digitise thesis questionnaires in minutes." },
  { icon: BookOpenCheck, title: "Lecturers & schools", text: "Turn printed tests into online quizzes." },
  { icon: Users, title: "HR & recruitment", text: "Engagement surveys and assessments." },
  { icon: Megaphone, title: "Marketing & CX", text: "Customer feedback and satisfaction forms." },
  { icon: Briefcase, title: "Consultants", text: "Client intake and evaluation forms." },
  { icon: Building2, title: "SMEs & enterprises", text: "Standardise data collection at scale." },
];

const faqs = [
  {
    q: "Which files can I upload?",
    a: "Microsoft Word (.docx) and PDF files up to 15 MB and 100 pages. Scanned PDFs are supported where OCR is available; legacy .doc files must be saved as .docx first.",
  },
  {
    q: "Does FormPilot publish to Microsoft Forms directly?",
    a: "No. Microsoft does not offer a generally available API for creating Microsoft Forms. FormPilot generates a Word document laid out for Microsoft Forms' Quick Import, which you upload in Microsoft Forms to finish publishing.",
  },
  {
    q: "How does Google Forms publishing work?",
    a: "You connect your Google account (we only request permission to create and edit forms). FormPilot creates the form in your Google Drive, adds the questions and sections, and shows you the real edit and response links returned by Google.",
  },
  {
    q: "How accurate is the conversion?",
    a: "Conventionally formatted documents convert very reliably. Every question gets a confidence score and anything ambiguous is flagged so you can review it before publishing. Confidence scores are guidance, not a guarantee.",
  },
  {
    q: "Is my data used to train AI models?",
    a: "No. Documents are processed only to produce your form. If you enable AI-assisted extraction, document text is sent to our AI provider solely for processing, and you can turn this off at any time in Settings.",
  },
  { q: "Can I cancel anytime?", a: "Yes. Paid plans are monthly. If you cancel, you keep your plan until the end of the paid period and then return to Free." },
];

export default function Home() {
  return (
    <>
      <SiteNav />
      <main>
        {/* Hero */}
        <section className="relative overflow-hidden">
          <div className="absolute inset-x-0 top-0 -z-10 h-[520px] bg-gradient-to-b from-brand-50/70 to-white" />
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 pt-16 pb-20 sm:px-6 lg:grid-cols-2 lg:pt-24">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 bg-white px-3 py-1 text-xs font-medium text-brand-700">
                <Sparkles className="size-3.5" /> Upload. Understand. Convert. Publish.
              </span>
              <h1 className="mt-5 text-4xl font-semibold tracking-tight text-ink-950 sm:text-5xl lg:text-[3.4rem] lg:leading-[1.05]">
                Turn documents into <span className="text-gradient">digital forms</span>, automatically.
              </h1>
              <p className="mt-5 max-w-xl text-lg text-ink-500">
                Upload your Word document or PDF and let FormPilot AI extract questions, structure response options and prepare your form for publishing in minutes.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Button size="lg" asChild>
                  <Link href="/register">
                    Start converting <ArrowRight />
                  </Link>
                </Button>
                <Button size="lg" variant="secondary" asChild>
                  <Link href="#how-it-works">See how it works</Link>
                </Button>
              </div>
              <p className="mt-4 text-sm text-ink-500">Free plan includes 3 conversions every month. No card required.</p>
            </div>
            <HeroIllustration />
          </div>
        </section>

        {/* Value proposition */}
        <section className="border-y border-ink-200 bg-white">
          <div className="mx-auto grid max-w-6xl gap-6 px-4 py-12 sm:px-6 md:grid-cols-3">
            {[
              ["Hours → minutes", "Stop retyping questionnaires question by question."],
              ["Nothing lost", "Sections, numbering, options and instructions carried across."],
              ["Review what matters", "Confidence scores point you to the few items that need a look."],
            ].map(([t, d]) => (
              <div key={t}>
                <p className="text-lg font-semibold text-ink-950">{t}</p>
                <p className="mt-1 text-sm text-ink-500">{d}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Demo */}
        <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-3xl font-semibold tracking-tight text-ink-950">See a conversion</h2>
            <p className="mt-3 text-ink-500">A printed questionnaire on the left, the structured form FormPilot produces on the right.</p>
          </div>
          <div className="mt-10 grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-ink-200 bg-ink-50 p-6 font-mono text-[13px] leading-6 text-ink-700">
              <p className="font-sans font-semibold text-ink-900">Employee Engagement Survey</p>
              <p className="mt-2">Section B: Your Manager</p>
              <p>4. My manager gives useful feedback.</p>
              <p className="pl-4">☐ Strongly disagree ☐ Disagree ☐ Neutral</p>
              <p className="pl-4">☐ Agree ☐ Strongly agree</p>
              <p>5. Which benefits do you use? (Tick all that apply)</p>
              <p className="pl-4">☐ Health insurance ☐ Pension ☐ Training</p>
              <p>6. Date you joined the company: ________</p>
            </div>
            <div className="flex flex-col gap-3">
              {[
                ["Likert scale", "My manager gives useful feedback.", "5-point agreement scale", "0.96"],
                ["Multiple choice", "Which benefits do you use?", "3 options · select all", "0.97"],
                ["Date", "Date you joined the company", "Date picker", "0.93"],
              ].map(([type, q, meta, conf]) => (
                <div key={q} className="flex items-start justify-between gap-4 rounded-xl border border-ink-200 bg-white p-4 shadow-soft">
                  <div>
                    <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700">{type}</span>
                    <p className="mt-2 text-sm font-medium text-ink-900">{q}</p>
                    <p className="text-xs text-ink-500">{meta}</p>
                  </div>
                  <span className="text-xs text-emerald-700">{Math.round(Number(conf) * 100)}% confidence</span>
                </div>
              ))}
              <p className="text-xs text-ink-500">Illustrative example.</p>
            </div>
          </div>
        </section>

        {/* Supported documents */}
        <section className="bg-ink-50">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <h2 className="text-center text-2xl font-semibold tracking-tight text-ink-950">Works with the documents you already have</h2>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              {["Surveys", "Research questionnaires", "Customer feedback forms", "Employee engagement surveys", "Quizzes", "Examinations", "Training assessments", "Evaluation forms"].map((t) => (
                <span key={t} className="rounded-full border border-ink-200 bg-white px-4 py-2 text-sm text-ink-700 shadow-soft">
                  {t}
                </span>
              ))}
            </div>
            <div className="mt-8 flex justify-center gap-6 text-sm text-ink-600">
              <span className="flex items-center gap-2"><FileText className="size-4 text-brand-600" /> Word (.docx)</span>
              <span className="flex items-center gap-2"><FileType2 className="size-4 text-brand-600" /> PDF (text or scanned)</span>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-20 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-3xl font-semibold tracking-tight text-ink-950">How it works</h2>
            <p className="mt-3 text-ink-500">Four steps. No manual re-typing.</p>
          </div>
          <ol className="mt-12 grid gap-6 md:grid-cols-4">
            {steps.map((s, i) => (
              <li key={s.title} className="rounded-2xl border border-ink-200 bg-white p-6 shadow-soft">
                <div className="flex items-center gap-3">
                  <span className="flex size-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                    <s.icon className="size-5" />
                  </span>
                  <span className="text-xs font-medium text-ink-400">Step {i + 1}</span>
                </div>
                <h3 className="mt-4 font-semibold text-ink-950">{s.title}</h3>
                <p className="mt-1.5 text-sm text-ink-500">{s.text}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* Destinations */}
        <section className="mx-auto max-w-6xl px-4 pb-20 sm:px-6">
          <div className="grid gap-6 md:grid-cols-2">
            <div className="rounded-2xl border border-ink-200 bg-white p-8 shadow-soft">
              <p className="text-sm font-medium text-brand-700">Direct publishing</p>
              <h3 className="mt-2 text-xl font-semibold text-ink-950">Google Forms</h3>
              <p className="mt-2 text-sm text-ink-500">
                Connect your Google account and FormPilot creates the form for you through the official Google Forms API — questions, sections, required fields and quiz answers included.
              </p>
            </div>
            <div className="rounded-2xl border border-ink-200 bg-white p-8 shadow-soft">
              <p className="text-sm font-medium text-violet-600">Quick Import ready</p>
              <h3 className="mt-2 text-xl font-semibold text-ink-950">Microsoft Forms</h3>
              <p className="mt-2 text-sm text-ink-500">
                Download a cleanly formatted Word document designed for Microsoft Forms Quick Import, with step-by-step instructions to finish in Microsoft Forms.
              </p>
            </div>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="scroll-mt-20 bg-ink-950 text-white">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">Built for accuracy, not guesswork</h2>
            <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {features.map((f) => (
                <div key={f.title} className="rounded-2xl border border-white/10 bg-white/5 p-6">
                  <f.icon className="size-5 text-brand-200" />
                  <h3 className="mt-4 font-semibold">{f.title}</h3>
                  <p className="mt-1.5 text-sm text-ink-400">{f.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Audiences */}
        <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
          <h2 className="text-center text-3xl font-semibold tracking-tight text-ink-950">Made for everyone who collects data</h2>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {audiences.map((a) => (
              <div key={a.title} className="flex gap-4 rounded-2xl border border-ink-200 p-5">
                <a.icon className="mt-0.5 size-5 shrink-0 text-brand-600" />
                <div>
                  <p className="font-medium text-ink-950">{a.title}</p>
                  <p className="text-sm text-ink-500">{a.text}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Pricing */}
        <section id="pricing" className="scroll-mt-20 bg-ink-50">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
            <div className="mx-auto mb-10 max-w-2xl text-center">
              <h2 className="text-3xl font-semibold tracking-tight text-ink-950">Simple, transparent pricing</h2>
              <p className="mt-3 text-ink-500">Start free. Upgrade when you need more conversions and Google Forms publishing.</p>
            </div>
            <PricingGrid />
          </div>
        </section>

        {/* FAQ */}
        <section id="faq" className="mx-auto max-w-3xl scroll-mt-20 px-4 py-20 sm:px-6">
          <h2 className="text-center text-3xl font-semibold tracking-tight text-ink-950">Frequently asked questions</h2>
          <div className="mt-10 divide-y divide-ink-200 rounded-2xl border border-ink-200 bg-white">
            {faqs.map((f) => (
              <details key={f.q} className="group p-5 [&_summary::-webkit-details-marker]:hidden">
                <summary className="flex cursor-pointer items-center justify-between gap-4 font-medium text-ink-900">
                  {f.q}
                  <span className="text-ink-400 transition group-open:rotate-45">+</span>
                </summary>
                <p className="mt-3 text-sm text-ink-600">{f.a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* CTA */}
        <section className="mx-auto max-w-6xl px-4 pb-20 sm:px-6">
          <div className="bg-brand-gradient rounded-3xl px-6 py-14 text-center text-white sm:px-12">
            <h2 className="text-3xl font-semibold tracking-tight">Your next form is already written.</h2>
            <p className="mx-auto mt-3 max-w-xl text-white/85">Upload it and let FormPilot AI do the rest.</p>
            <Button size="lg" variant="secondary" className="mt-8" asChild>
              <Link href="/register">
                Start converting for free <ArrowRight />
              </Link>
            </Button>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
