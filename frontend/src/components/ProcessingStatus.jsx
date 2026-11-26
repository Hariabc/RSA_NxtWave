import { CheckCircle2, Circle, Loader2 } from "lucide-react";

const STAGES = [
  { id: "uploading", label: "Uploading audio" },
  { id: "transcribing", label: "Transcribing recording" },
  { id: "analyzing", label: "Analyzing interview feedback" },
  { id: "generating", label: "Generating RSA report" },
  { id: "preparing", label: "Preparing report for review" },
];

export default function ProcessingStatus({ currentStage, studentName }) {
  const activeIndex = STAGES.findIndex((s) => s.id === currentStage);

  return (
    <section
      aria-live="polite"
      className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-6 sm:p-8"
    >
      <div className="max-w-lg mx-auto">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-[#EEF1F8] text-[#303E6C] flex items-center justify-center shrink-0">
            <Loader2 className="w-5 h-5 animate-spin" />
          </div>
          <div>
            <h3 className="font-display text-lg font-bold text-[#303E6C]">
              Processing Interview Recording
            </h3>
            <p className="text-xs sm:text-sm text-[#6C7AA7]">
              Preparing RSA assessment for <span className="font-semibold text-[#303E6C]">{studentName}</span>
            </p>
          </div>
        </div>

        <ol className="space-y-3">
          {STAGES.map((stage, idx) => {
            const isCompleted = activeIndex > idx;
            const isActive = activeIndex === idx;

            return (
              <li
                key={stage.id}
                className={`flex items-center gap-3 px-4 py-3 rounded-xl border transition-colors ${
                  isActive
                    ? "bg-[#EEF1F8]/70 border-[#303E6C]/30 text-[#303E6C]"
                    : isCompleted
                      ? "bg-emerald-50/60 border-emerald-200 text-emerald-800"
                      : "bg-[#FAFBFD] border-[#ECEFF6] text-[#8E99B8]"
                }`}
              >
                {isCompleted ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                ) : isActive ? (
                  <Loader2 className="w-4 h-4 text-[#303E6C] animate-spin shrink-0" />
                ) : (
                  <Circle className="w-4 h-4 text-[#C7CFE2] shrink-0" />
                )}
                <span className={`text-sm ${isActive ? "font-semibold" : "font-medium"}`}>
                  {stage.label}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
