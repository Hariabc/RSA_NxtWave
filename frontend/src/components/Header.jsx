import { Cloud, DatabaseZap, FileAudio2 } from "lucide-react";

export default function Header({ backendStatus }) {
  const statusConfig = {
    online: {
      dot: "bg-emerald-500",
      text: "text-emerald-700",
      bg: "bg-emerald-50 border-emerald-200",
      label: "Cloud Processing",
    },
    checking: {
      dot: "bg-amber-400 animate-pulse",
      text: "text-amber-800",
      bg: "bg-amber-50 border-amber-200",
      label: "Cloud Processing",
    },
    offline: {
      dot: "bg-rose-500",
      text: "text-rose-700",
      bg: "bg-rose-50 border-rose-200",
      label: "Backend Offline",
    },
  };

  const currentStatus = statusConfig[backendStatus] || statusConfig.checking;

  return (
    <header className="border-b border-[#E4E8F2] bg-white/95 backdrop-blur-sm sticky top-0 z-30">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 min-h-16 py-2.5 sm:py-0 flex flex-wrap items-center justify-between gap-2 sm:gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-xl bg-[#303E6C] text-white flex items-center justify-center shrink-0 shadow-sm">
            <FileAudio2 className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-display font-bold text-lg tracking-tight text-[#303E6C]">
                RSA Studio
              </span>
            </div>
            <p className="text-xs text-[#6C7AA7] font-medium">
              Interview Feedback Reports
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] sm:text-xs font-medium border ${currentStatus.bg} ${currentStatus.text}`}
            title="Stateless cloud API processing status"
          >
            <span className={`w-2 h-2 rounded-full ${currentStatus.dot}`} />
            <Cloud className="w-3.5 h-3.5 hidden sm:inline" />
            <span>{currentStatus.label}</span>
          </span>

          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] sm:text-xs font-medium bg-[#F6F7FB] text-[#6C7AA7] border border-[#E2E6F0]">
            <DatabaseZap className="w-3.5 h-3.5 hidden sm:inline" />
            <span>No Database</span>
          </span>
        </div>
      </div>
    </header>
  );
}
