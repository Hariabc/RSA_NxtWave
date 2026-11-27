import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  FilePlus2,
  FileSpreadsheet,
  Loader2,
  Trash2,
} from "lucide-react";
import { getStatusBadgeStyle } from "../utils/format";

export default function CompanyReportsTab({
  companyName,
  approvedReports,
  onDownloadMaster,
  onSaveMasterToGoogleDocs,
  onDownloadIndividual,
  onRequestRemove,
  isExportingMaster = false,
  isSavingMasterGoogleDoc = false,
  exportingStudentId = null,
  exportFeedback = null,
}) {
  return (
    <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-[#E6EAF3]">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[#6C7AA7]">
            Company Master Report
          </p>
          <h2 className="font-display text-xl font-bold text-[#303E6C] mt-0.5">
            Company: {companyName}
          </h2>
          <p className="text-sm text-[#596589] mt-0.5">
            Total students processed:{" "}
            <span className="font-semibold text-[#303E6C]">{approvedReports.length}</span>
          </p>
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
          <button
            type="button"
            onClick={onSaveMasterToGoogleDocs}
            disabled={approvedReports.length === 0 || isExportingMaster || isSavingMasterGoogleDoc}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] disabled:opacity-50 disabled:cursor-not-allowed text-[#303E6C] text-sm font-semibold transition-colors"
          >
            {isSavingMasterGoogleDoc ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <FilePlus2 className="w-4 h-4 text-[#6C7AA7]" />
            )}
            <span>Save Master to Google Docs</span>
          </button>

          <button
            type="button"
            onClick={onDownloadMaster}
            disabled={approvedReports.length === 0 || isExportingMaster || isSavingMasterGoogleDoc}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-[#303E6C] hover:bg-[#253158] disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold shadow-sm transition-colors"
          >
            {isExportingMaster ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            <span>Download Master Report</span>
          </button>
        </div>
      </div>

      {exportFeedback && (
        <div
          role={exportFeedback.type === "error" ? "alert" : "status"}
          className={`rounded-xl border px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 text-sm ${
            exportFeedback.type === "error"
              ? "bg-rose-50 border-rose-200 text-rose-800"
              : "bg-emerald-50 border-emerald-200 text-emerald-800"
          }`}
        >
          <div className="flex items-start gap-2.5">
            {exportFeedback.type === "error" ? (
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            )}
            <span>{exportFeedback.message}</span>
          </div>
          {exportFeedback.url && (
            <a
              href={exportFeedback.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 font-semibold text-emerald-900 underline underline-offset-2 hover:text-emerald-700 shrink-0"
            >
              <span>Open in Google Docs</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          )}
        </div>
      )}

      {approvedReports.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#D4DCEB] bg-[#FAFBFD] py-12 px-6 text-center">
          <div className="w-12 h-12 rounded-2xl bg-[#EEF1F8] text-[#6C7AA7] flex items-center justify-center mx-auto mb-3">
            <FileSpreadsheet className="w-6 h-6" />
          </div>
          <h3 className="font-display text-base font-bold text-[#303E6C]">
            No approved student reports yet
          </h3>
          <p className="text-sm text-[#6C7AA7] mt-1 max-w-md mx-auto">
            Process a student&apos;s interview recording, review the generated RSA report, and click
            &quot;Approve and Add to Master&quot; to include it here.
          </p>
        </div>
      ) : (
        <ol className="divide-y divide-[#ECEFF6] rounded-xl border border-[#E2E6F0] overflow-hidden">
          {approvedReports.map((entry, idx) => {
            const { id, report } = entry;
            const { student_name, interview_round, final_status, role } = report.student_info;
            const isExportingThis = exportingStudentId === id;

            return (
              <li
                key={id}
                className="p-4 sm:px-5 bg-white hover:bg-[#FAFBFD] transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold text-[#303E6C]">
                      {idx + 1}. {student_name}
                    </span>
                    <span className="text-[#9AA5C4]">&ndash;</span>
                    <span className="text-sm font-medium text-[#4B5675]">{interview_round}</span>
                    <span className="text-[#9AA5C4]">&ndash;</span>
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${getStatusBadgeStyle(
                        final_status
                      )}`}
                    >
                      {final_status}
                    </span>
                  </div>
                  <p className="text-xs text-[#6C7AA7]">
                    Role: {role} &bull; Overall Rating: {report.overall_rating || "Provisional"}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => onDownloadIndividual(entry)}
                    disabled={isExportingThis || isExportingMaster || isSavingMasterGoogleDoc}
                    className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-white hover:bg-[#EEF1F8] disabled:opacity-50 text-xs font-semibold text-[#303E6C] transition-colors"
                  >
                    {isExportingThis ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Download className="w-3.5 h-3.5" />
                    )}
                    <span>Download .docx</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onRequestRemove(entry)}
                    disabled={isExportingMaster || isSavingMasterGoogleDoc}
                    className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-rose-200 bg-white hover:bg-rose-50 disabled:opacity-50 text-xs font-semibold text-rose-600 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Remove</span>
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
