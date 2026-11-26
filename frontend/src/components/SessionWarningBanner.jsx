import { AlertTriangle } from "lucide-react";

export default function SessionWarningBanner() {
  return (
    <div
      role="status"
      className="mb-6 rounded-xl border border-amber-200 bg-amber-50/90 px-4 py-3 flex items-start gap-3 text-xs sm:text-sm text-amber-900"
    >
      <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
      <p className="leading-relaxed">
        Your current company session is stored only in this browser tab. Download your master
        report before refreshing or closing the page.
      </p>
    </div>
  );
}
