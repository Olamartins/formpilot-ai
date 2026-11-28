import { ArrowRight, CheckCircle2, FileText, Sparkles } from "lucide-react";

/** Document → AI → Form illustration (pure markup, no images). */
export function HeroIllustration() {
  return (
    <div className="relative mx-auto w-full max-w-xl" aria-hidden>
      <div className="absolute -inset-6 -z-10 rounded-[2rem] bg-gradient-to-br from-brand-100 via-white to-violet-500/10 blur-2xl" />
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 sm:gap-5">
        {/* document */}
        <div className="relative overflow-hidden rounded-2xl border border-ink-200 bg-white p-4 shadow-lift">
          <div className="mb-3 flex items-center gap-2">
            <FileText className="size-4 text-brand-600" />
            <span className="truncate text-xs font-medium text-ink-700">survey.docx</span>
          </div>
          <div className="space-y-2.5 text-[10px] leading-tight text-ink-500 sm:text-[11px]">
            <p className="font-semibold text-ink-800">Section A: About you</p>
            <p>1. Which service do you use?</p>
            <p className="pl-3">a) Mobile banking</p>
            <p className="pl-3">b) Internet banking</p>
            <p>2. Rate our support (1–5)</p>
            <p>3. Any suggestions?</p>
          </div>
          <div className="animate-scan absolute inset-x-0 top-10 h-8 bg-gradient-to-b from-brand-500/0 via-brand-500/15 to-brand-500/0" />
        </div>
        {/* engine */}
        <div className="flex flex-col items-center gap-2">
          <div className="bg-brand-gradient flex size-11 items-center justify-center rounded-xl text-white shadow-lift sm:size-14">
            <Sparkles className="size-5 sm:size-6" />
          </div>
          <ArrowRight className="size-4 text-ink-400" />
        </div>
        {/* form */}
        <div className="rounded-2xl border border-ink-200 bg-white p-4 shadow-lift">
          <div className="mb-3 h-1.5 w-10 rounded-full bg-brand-gradient" />
          <div className="space-y-3">
            <div className="rounded-lg border border-ink-200 p-2">
              <p className="text-[10px] font-medium text-ink-800 sm:text-[11px]">Which service do you use? *</p>
              <div className="mt-1.5 space-y-1">
                {["Mobile banking", "Internet banking"].map((o, i) => (
                  <div key={o} className="flex items-center gap-1.5 text-[10px] text-ink-600">
                    <span className={`size-2.5 rounded-full border ${i === 0 ? "border-brand-600 bg-brand-600" : "border-ink-300"}`} />
                    {o}
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-lg border border-ink-200 p-2">
              <p className="text-[10px] font-medium text-ink-800 sm:text-[11px]">Rate our support</p>
              <div className="mt-1.5 flex gap-1">
                {[1, 2, 3, 4, 5].map((n) => (
                  <span key={n} className={`flex size-4 items-center justify-center rounded text-[8px] ${n === 4 ? "bg-brand-600 text-white" : "bg-ink-100 text-ink-500"}`}>
                    {n}
                  </span>
                ))}
              </div>
            </div>
            <div className="flex items-center gap-1 text-[10px] text-emerald-700">
              <CheckCircle2 className="size-3" /> 3 questions · 98% confidence
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
