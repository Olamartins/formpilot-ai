import { Mail } from "lucide-react";
import { PageHeader } from "@/components/ui/misc";
import { Card, CardContent } from "@/components/ui/card";

const topics = [
  {
    q: "How should I format my document for the best results?",
    a: "Number each question (1., 2., Q3…), put each response option on its own line (a), b), ☐, or bullets), and use headings for sections. Likert scales work best as a table with the scale labels in the header row.",
  },
  {
    q: "Why is a question marked low confidence?",
    a: "The layout was ambiguous — for example a question that says 'select' but has no visible options, or an unusual scale. Open the question, check it against your document, and edit if needed.",
  },
  {
    q: "My PDF failed with a 'scanned image' message.",
    a: "The PDF contains pictures of pages rather than text. Use a text-based PDF or the original Word file, or enable AI-assisted extraction in Settings, which can read scanned pages.",
  },
  {
    q: "Which question types are supported?",
    a: "Short answer, paragraph, single choice, multiple choice, dropdown, rating scale, Likert scale (including grids), date, number and true/false.",
  },
  {
    q: "Why can't I publish straight to Microsoft Forms?",
    a: "Microsoft does not provide a public API for creating Microsoft Forms. Download the Microsoft Forms-compatible document and use Quick Import in Microsoft Forms — it takes about a minute.",
  },
  {
    q: "Is a Google Form public after publishing?",
    a: "FormPilot asks Google to publish the form and shows the status Google reports. Who can respond is controlled by your Google account (for Workspace accounts, often only your organisation). Check the form's settings in Google Forms.",
  },
];

export default function HelpPage() {
  return (
    <div className="max-w-3xl">
      <PageHeader title="Help & support" description="Answers to common questions." />
      <div className="divide-y divide-ink-200 rounded-2xl border border-ink-200 bg-white">
        {topics.map((t) => (
          <details key={t.q} className="group p-5">
            <summary className="cursor-pointer font-medium text-ink-900">{t.q}</summary>
            <p className="mt-2 text-sm text-ink-600">{t.a}</p>
          </details>
        ))}
      </div>
      <Card className="mt-6">
        <CardContent className="flex items-center gap-3 p-5 text-sm text-ink-600">
          <Mail className="size-5 text-brand-600" />
          Still stuck? Email{" "}
          <a href="mailto:support@formpilot.ai" className="font-medium text-brand-600 hover:underline">
            support@formpilot.ai
          </a>{" "}
          with the conversion link and we will help.
        </CardContent>
      </Card>
    </div>
  );
}
