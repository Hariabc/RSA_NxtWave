import { useState } from "react";
import { Building2, PlusCircle, RotateCcw, Users } from "lucide-react";

export default function CompanySessionBar({
  companyName,
  studentCount,
  onStartSession,
  onRequestNewCompany,
  disabled = false,
}) {
  const [inputName, setInputName] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = inputName.trim();
    if (!trimmed) {
      setError("Please enter a company name to start a session.");
      return;
    }
    setError("");
    onStartSession(trimmed);
    setInputName("");
  };

  if (!companyName) {
    return (
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6">
        <div className="flex items-center gap-2.5 mb-4">
          <div className="w-8 h-8 rounded-lg bg-[#EEF1F8] text-[#303E6C] flex items-center justify-center">
            <Building2 className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-display text-base sm:text-lg font-bold text-[#303E6C]">
              Start Company Session
            </h2>
            <p className="text-xs sm:text-sm text-[#6C7AA7]">
              Create one active company session before uploading student interview recordings.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="flex-1">
            <label htmlFor="company-name-input" className="sr-only">
              Company Name
            </label>
            <input
              id="company-name-input"
              type="text"
              value={inputName}
              onChange={(e) => {
                setInputName(e.target.value);
                if (error) setError("");
              }}
              placeholder="Company Name (e.g., Nextware)"
              className="w-full px-4 py-2.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] text-sm text-[#1E2438] placeholder-[#8E99B8] focus:outline-none focus:ring-2 focus:ring-[#303E6C]/20 focus:border-[#303E6C] transition-all"
            />
          </div>
          <button
            type="submit"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-[#303E6C] hover:bg-[#253158] text-white text-sm font-semibold transition-colors shrink-0"
          >
            <PlusCircle className="w-4 h-4" />
            <span>Start Company Session</span>
          </button>
        </form>
        {error && <p className="mt-2 text-xs text-rose-600 font-medium">{error}</p>}
      </section>
    );
  }

  return (
    <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4 sm:gap-6">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#EEF1F8] text-[#303E6C] flex items-center justify-center shrink-0">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-[#6C7AA7]">
                Active Company Session
              </p>
              <h2 className="font-display text-lg sm:text-xl font-bold text-[#303E6C]">
                {companyName}
              </h2>
            </div>
          </div>

          <div className="h-8 w-px bg-[#E5E9F3] hidden sm:block" />

          <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#F6F7FB] border border-[#E4E8F2]">
            <Users className="w-4 h-4 text-[#6C7AA7]" />
            <span className="text-sm font-semibold text-[#303E6C]">{studentCount}</span>
            <span className="text-sm text-[#596589]">
              {studentCount === 1 ? "Student Added" : "Students Added"}
            </span>
          </div>
        </div>

        <button
          type="button"
          onClick={onRequestNewCompany}
          disabled={disabled}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[#D4DCEB] bg-white hover:bg-[#F6F7FB] disabled:opacity-50 disabled:cursor-not-allowed text-sm font-semibold text-[#303E6C] transition-colors"
        >
          <RotateCcw className="w-4 h-4 text-[#6C7AA7]" />
          <span>New Company</span>
        </button>
      </div>
    </section>
  );
}
