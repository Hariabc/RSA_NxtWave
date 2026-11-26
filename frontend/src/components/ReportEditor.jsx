import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  FilePlus2,
  FileText,
  Loader2,
  Plus,
  Trash2,
  XCircle,
} from "lucide-react";

const STATUS_PRESETS = ["Selected", "Rejected", "Awaiting Update", "Unclear"];
const QUESTION_RATINGS = ["Not Independently Assessed", "1/5", "2/5", "2.5/5", "3/5", "3.5/5", "4/5", "4.5/5", "5/5"];
const FINAL_RATINGS = ["Not rated", "2.5/5", "3.0/5", "3.5/5", "4.0/5", "4.5/5", "5.0/5"];

function FieldLabel({ children, htmlFor }) {
  return (
    <label
      htmlFor={htmlFor}
      className="block text-xs font-semibold uppercase tracking-wider text-[#6C7AA7] mb-1.5"
    >
      {children}
    </label>
  );
}

const inputClass =
  "w-full px-3.5 py-2.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] text-sm text-[#1E2438] placeholder-[#8E99B8] focus:outline-none focus:ring-2 focus:ring-[#303E6C]/20 focus:border-[#303E6C] transition-all";

const textareaClass =
  "w-full px-3.5 py-2.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] text-sm text-[#1E2438] placeholder-[#8E99B8] focus:outline-none focus:ring-2 focus:ring-[#303E6C]/20 focus:border-[#303E6C] transition-all leading-relaxed";

export default function ReportEditor({
  report,
  transcript,
  onChange,
  onDownloadIndividual,
  onSaveToGoogleDocs,
  onApprove,
  onRequestDiscard,
  isExporting = false,
  isSavingGoogleDoc = false,
  exportFeedback = null,
}) {
  const [showTranscript, setShowTranscript] = useState(false);

  const info = report.student_info || {};
  const interviewProcess = report.interview_process || [];
  const questions = report.technical_questions || [];
  const practicalRounds = report.practical_round_assessments || [];
  const feedbackList = report.interviewer_feedback || [];
  const focusList = report.interview_focus || [];
  const expectations = report.company_expectations || [];
  const selDetails = report.selection_status_details || { headline: "", details: [] };
  const humanRemarks = report.human_remarks || [];

  const updateStudentInfo = (field, value) => {
    onChange({
      ...report,
      student_info: {
        ...info,
        [field]: value,
      },
    });
  };

  const updateObjectListItem = (listKey, index, field, value) => {
    const arr = report[listKey] || [];
    onChange({
      ...report,
      [listKey]: arr.map((item, i) => (i === index ? { ...item, [field]: value } : item)),
    });
  };

  const addListItem = (listKey, item) => {
    const arr = report[listKey] || [];
    onChange({ ...report, [listKey]: [...arr, item] });
  };

  const removeListItem = (listKey, index) => {
    const arr = report[listKey] || [];
    onChange({ ...report, [listKey]: arr.filter((_, i) => i !== index) });
  };

  const updateStringListItem = (listKey, index, value) => {
    const arr = report[listKey] || [];
    onChange({
      ...report,
      [listKey]: arr.map((item, i) => (i === index ? value : item)),
    });
  };

  return (
    <div className="space-y-6">
      {/* Review Header & Transcript Toggle */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-[#EEF1F8] text-[#303E6C] mb-2">
              Human Review Required
            </span>
            <h2 className="font-display text-lg sm:text-xl font-bold text-[#303E6C]">
              {report.report_title}
            </h2>
            <p className="text-xs sm:text-sm text-[#6C7AA7] mt-0.5">
              Review and edit every section below, add Human Remarks if needed, then export or approve to the master report.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowTranscript((prev) => !prev)}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-sm font-semibold text-[#303E6C] transition-colors shrink-0"
          >
            <FileText className="w-4 h-4 text-[#6C7AA7]" />
            <span>{showTranscript ? "Hide Original Transcript" : "View Original Transcript"}</span>
            {showTranscript ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
        </div>

        {showTranscript && (
          <div className="mt-4 pt-4 border-t border-[#E6EAF3]">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#6C7AA7] mb-2">
              Original Audio Transcript (Read-Only Reference)
            </p>
            <div className="rounded-xl border border-[#E2E6F0] bg-[#F6F7FB] p-4 max-h-64 overflow-y-auto text-sm text-[#2A334D] leading-relaxed whitespace-pre-wrap">
              {transcript || "Transcript unavailable."}
            </div>
          </div>
        )}
      </section>

      {/* Candidate Metadata */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-4">
        <h3 className="font-display text-base font-bold text-[#303E6C]">Candidate Information</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <FieldLabel>Candidate Name</FieldLabel>
            <input
              type="text"
              value={info.student_name || ""}
              onChange={(e) => updateStudentInfo("student_name", e.target.value)}
              className={inputClass}
            />
          </div>
          <div>
            <FieldLabel>Company</FieldLabel>
            <input
              type="text"
              value={info.company || ""}
              onChange={(e) => updateStudentInfo("company", e.target.value)}
              className={inputClass}
            />
          </div>
          <div>
            <FieldLabel>Interview Role</FieldLabel>
            <input
              type="text"
              value={info.role || ""}
              onChange={(e) => updateStudentInfo("role", e.target.value)}
              className={inputClass}
            />
          </div>
          <div>
            <FieldLabel>Interview Rounds</FieldLabel>
            <input
              type="text"
              value={info.interview_rounds || ""}
              onChange={(e) => updateStudentInfo("interview_rounds", e.target.value)}
              className={inputClass}
            />
          </div>
          <div className="sm:col-span-2">
            <FieldLabel>Selection Status</FieldLabel>
            <input
              type="text"
              value={info.final_status || ""}
              onChange={(e) => updateStudentInfo("final_status", e.target.value)}
              className={inputClass}
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {STATUS_PRESETS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => updateStudentInfo("final_status", preset)}
                  className={`px-2 py-0.5 rounded-md text-[11px] font-medium border transition-colors ${
                    info.final_status === preset
                      ? "bg-[#303E6C] text-white border-[#303E6C]"
                      : "bg-[#F6F7FB] text-[#596589] border-[#DDE3F0] hover:border-[#6C7AA7]"
                  }`}
                >
                  {preset}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div>
          <FieldLabel>Status Summary</FieldLabel>
          <textarea
            rows={3}
            value={info.status_summary || ""}
            onChange={(e) => updateStudentInfo("status_summary", e.target.value)}
            className={textareaClass}
          />
        </div>
      </section>

      {/* Interview Process Table */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-display text-base font-bold text-[#303E6C]">Interview Process</h3>
          <button
            type="button"
            onClick={() =>
              addListItem("interview_process", {
                round_name: "New Round",
                experience: "",
                status: "Unclear",
              })
            }
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Round</span>
          </button>
        </div>

        {interviewProcess.map((row, idx) => (
          <div key={idx} className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-center rounded-xl border border-[#E2E6F0] bg-[#FAFBFD] p-3">
            <input
              type="text"
              value={row.round_name || ""}
              onChange={(e) => updateObjectListItem("interview_process", idx, "round_name", e.target.value)}
              placeholder="Round"
              className="sm:col-span-3 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-white text-sm"
            />
            <input
              type="text"
              value={row.experience || ""}
              onChange={(e) => updateObjectListItem("interview_process", idx, "experience", e.target.value)}
              placeholder="Candidate's Experience"
              className="sm:col-span-6 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-white text-sm"
            />
            <input
              type="text"
              value={row.status || ""}
              onChange={(e) => updateObjectListItem("interview_process", idx, "status", e.target.value)}
              placeholder="Status"
              className="sm:col-span-2 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-white text-sm"
            />
            <button
              type="button"
              onClick={() => removeListItem("interview_process", idx)}
              className="sm:col-span-1 p-2 text-rose-500 hover:text-rose-700 justify-self-start sm:justify-self-center"
              aria-label="Remove round"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        ))}
      </section>

      {/* Technical Questions and Candidate Assessment */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-display text-base font-bold text-[#303E6C]">
            Technical Questions and Candidate Assessment
          </h3>
          <button
            type="button"
            onClick={() =>
              addListItem("technical_questions", {
                question: "New interview question",
                candidate_answer: [],
                expected_answer: [],
                rating: "Not Independently Assessed",
              })
            }
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Question</span>
          </button>
        </div>

        {questions.length === 0 ? (
          <p className="text-sm text-[#6C7AA7] italic">No technical questions extracted.</p>
        ) : (
          <div className="space-y-4">
            {questions.map((qa, idx) => (
              <div key={idx} className="rounded-xl border border-[#E2E6F0] bg-[#FAFBFD] p-4 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#303E6C]">
                    Q{idx + 1}
                  </span>
                  <button
                    type="button"
                    onClick={() => removeListItem("technical_questions", idx)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-rose-600 hover:text-rose-700"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Remove</span>
                  </button>
                </div>

                <div>
                  <FieldLabel>Exact Question Asked</FieldLabel>
                  <input
                    type="text"
                    value={qa.question || ""}
                    onChange={(e) => updateObjectListItem("technical_questions", idx, "question", e.target.value)}
                    className={inputClass}
                  />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <FieldLabel>Candidate Answer (actual statements, one per line)</FieldLabel>
                    <textarea
                      rows={4}
                      value={(qa.candidate_answer || []).join("\n")}
                      onChange={(e) =>
                        updateObjectListItem(
                          "technical_questions",
                          idx,
                          "candidate_answer",
                          e.target.value.split("\n")
                        )
                      }
                      className={textareaClass}
                    />
                  </div>
                  <div>
                    <FieldLabel>Expected Answer (ideal points, one per line)</FieldLabel>
                    <textarea
                      rows={4}
                      value={(qa.expected_answer || []).join("\n")}
                      onChange={(e) =>
                        updateObjectListItem(
                          "technical_questions",
                          idx,
                          "expected_answer",
                          e.target.value.split("\n")
                        )
                      }
                      className={textareaClass}
                    />
                  </div>
                </div>

                <div>
                  <FieldLabel>Rating (X/5)</FieldLabel>
                  <div className="flex flex-col sm:flex-row sm:items-center gap-2">
                    <input
                      type="text"
                      value={qa.rating || ""}
                      onChange={(e) => updateObjectListItem("technical_questions", idx, "rating", e.target.value)}
                      className="w-full sm:w-44 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-white text-sm font-semibold text-[#303E6C]"
                    />
                    <div className="flex flex-wrap gap-1">
                      {QUESTION_RATINGS.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          onClick={() => updateObjectListItem("technical_questions", idx, "rating", opt)}
                          className={`px-2 py-0.5 rounded text-[11px] font-medium border ${
                            qa.rating === opt
                              ? "bg-[#303E6C] text-white border-[#303E6C]"
                              : "bg-white text-[#596589] border-[#DDE3F0]"
                          }`}
                        >
                          {opt === "Not Independently Assessed" ? "Unassessed" : opt}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Practical / Live Coding Round Assessments */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-display text-base font-bold text-[#303E6C]">
            Live Coding / Practical Round Assessment
          </h3>
          <button
            type="button"
            onClick={() =>
              addListItem("practical_round_assessments", {
                title: "Live Coding Round Assessment",
                candidate_explanation: [],
                assessment: "",
              })
            }
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Practical Round</span>
          </button>
        </div>

        {practicalRounds.length === 0 ? (
          <p className="text-sm text-[#6C7AA7] italic">
            No separate live coding or practical task round recorded.
          </p>
        ) : (
          practicalRounds.map((prac, idx) => (
            <div key={idx} className="rounded-xl border border-[#E2E6F0] bg-[#FAFBFD] p-4 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <input
                  type="text"
                  value={prac.title || ""}
                  onChange={(e) =>
                    updateObjectListItem("practical_round_assessments", idx, "title", e.target.value)
                  }
                  className={inputClass}
                />
                <button
                  type="button"
                  onClick={() => removeListItem("practical_round_assessments", idx)}
                  className="p-2 text-rose-500 hover:text-rose-700"
                  aria-label="Remove practical round"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <div>
                <FieldLabel>Candidate&apos;s Explanation (one point per line)</FieldLabel>
                <textarea
                  rows={4}
                  value={(prac.candidate_explanation || []).join("\n")}
                  onChange={(e) =>
                    updateObjectListItem(
                      "practical_round_assessments",
                      idx,
                      "candidate_explanation",
                      e.target.value.split("\n")
                    )
                  }
                  className={textareaClass}
                />
              </div>
              <div>
                <FieldLabel>Assessment</FieldLabel>
                <textarea
                  rows={2}
                  value={prac.assessment || ""}
                  onChange={(e) =>
                    updateObjectListItem("practical_round_assessments", idx, "assessment", e.target.value)
                  }
                  className={textareaClass}
                />
              </div>
            </div>
          ))
        )}
      </section>

      {/* Interviewer Feedback & Interview Focus */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-base font-bold text-[#303E6C]">Interviewer Feedback</h3>
            <button
              type="button"
              onClick={() => addListItem("interviewer_feedback", "")}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add</span>
            </button>
          </div>
          {feedbackList.map((item, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <input
                type="text"
                value={item}
                onChange={(e) => updateStringListItem("interviewer_feedback", idx, e.target.value)}
                className={inputClass}
              />
              <button
                type="button"
                onClick={() => removeListItem("interviewer_feedback", idx)}
                className="p-2 text-rose-500 hover:text-rose-700"
                aria-label="Remove feedback point"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </section>

        <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-base font-bold text-[#303E6C]">Interview Focus</h3>
            <button
              type="button"
              onClick={() => addListItem("interview_focus", { area: "", important_topics: "" })}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Area</span>
            </button>
          </div>
          {focusList.map((row, idx) => (
            <div key={idx} className="grid grid-cols-12 gap-2 items-center">
              <input
                type="text"
                value={row.area || ""}
                onChange={(e) => updateObjectListItem("interview_focus", idx, "area", e.target.value)}
                placeholder="Area"
                className="col-span-4 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] text-sm"
              />
              <input
                type="text"
                value={row.important_topics || ""}
                onChange={(e) =>
                  updateObjectListItem("interview_focus", idx, "important_topics", e.target.value)
                }
                placeholder="Important Topics"
                className="col-span-7 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] text-sm"
              />
              <button
                type="button"
                onClick={() => removeListItem("interview_focus", idx)}
                className="col-span-1 p-2 text-rose-500 hover:text-rose-700"
                aria-label="Remove focus area"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </section>
      </div>

      {/* Company Expectations & Selection Status Details */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-base font-bold text-[#303E6C]">Company Expectations</h3>
            <button
              type="button"
              onClick={() => addListItem("company_expectations", "")}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add</span>
            </button>
          </div>
          {expectations.map((item, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <input
                type="text"
                value={item}
                onChange={(e) => updateStringListItem("company_expectations", idx, e.target.value)}
                className={inputClass}
              />
              <button
                type="button"
                onClick={() => removeListItem("company_expectations", idx)}
                className="p-2 text-rose-500 hover:text-rose-700"
                aria-label="Remove expectation"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </section>

        <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-3">
          <h3 className="font-display text-base font-bold text-[#303E6C]">Selection Status Details</h3>
          <div>
            <FieldLabel>Status Headline</FieldLabel>
            <input
              type="text"
              value={selDetails.headline || ""}
              onChange={(e) =>
                onChange({
                  ...report,
                  selection_status_details: { ...selDetails, headline: e.target.value },
                })
              }
              className={inputClass}
            />
          </div>
          <div>
            <FieldLabel>Details (one per line)</FieldLabel>
            <textarea
              rows={4}
              value={(selDetails.details || []).join("\n")}
              onChange={(e) =>
                onChange({
                  ...report,
                  selection_status_details: { ...selDetails, details: e.target.value.split("\n") },
                })
              }
              className={textareaClass}
            />
          </div>
        </section>
      </div>

      {/* Final Rating, Final Remark & Human Remarks */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <FieldLabel htmlFor="final-rating-input">Final Rating (X.X/5 or Not rated)</FieldLabel>
            <input
              id="final-rating-input"
              type="text"
              value={report.overall_rating || ""}
              onChange={(e) => onChange({ ...report, overall_rating: e.target.value })}
              className={inputClass}
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {FINAL_RATINGS.map((opt) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => onChange({ ...report, overall_rating: opt })}
                  className={`px-2 py-0.5 rounded-md text-[11px] font-medium border transition-colors ${
                    report.overall_rating === opt
                      ? "bg-[#303E6C] text-white border-[#303E6C]"
                      : "bg-[#F6F7FB] text-[#596589] border-[#DDE3F0] hover:border-[#6C7AA7]"
                  }`}
                >
                  {opt}
                </button>
              ))}
            </div>
          </div>

          <div>
            <FieldLabel>Rating Note / Disclaimer</FieldLabel>
            <input
              type="text"
              value={report.rating_disclaimer || ""}
              onChange={(e) => onChange({ ...report, rating_disclaimer: e.target.value })}
              className={inputClass}
            />
          </div>
        </div>

        <div>
          <FieldLabel>Final Remark</FieldLabel>
          <textarea
            rows={3}
            value={report.final_remark || ""}
            onChange={(e) => onChange({ ...report, final_remark: e.target.value })}
            className={textareaClass}
          />
        </div>

        <div className="pt-2 border-t border-[#E6EAF3]">
          <div className="flex items-center justify-between gap-2 mb-2">
            <FieldLabel>Human Remarks (Optional placement team notes)</FieldLabel>
            <button
              type="button"
              onClick={() => addListItem("human_remarks", "")}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] text-xs font-semibold text-[#303E6C]"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Remark</span>
            </button>
          </div>
          {humanRemarks.length === 0 ? (
            <p className="text-xs text-[#6C7AA7]">
              No human remarks added yet. Click &quot;Add Remark&quot; to include notes like communication or presentation feedback.
            </p>
          ) : (
            <div className="space-y-2">
              {humanRemarks.map((item, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    value={item}
                    onChange={(e) => updateStringListItem("human_remarks", idx, e.target.value)}
                    placeholder="e.g., Good Communication"
                    className={inputClass}
                  />
                  <button
                    type="button"
                    onClick={() => removeListItem("human_remarks", idx)}
                    className="p-2 text-rose-500 hover:text-rose-700"
                    aria-label="Remove human remark"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Export Feedback Banner */}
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

      {/* Action Bar */}
      <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <button
          type="button"
          onClick={onRequestDiscard}
          disabled={isExporting || isSavingGoogleDoc}
          className="w-full lg:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-rose-200 bg-white hover:bg-rose-50 text-sm font-semibold text-rose-600 transition-colors"
        >
          <XCircle className="w-4 h-4" />
          <span>Discard Report</span>
        </button>

        <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-3">
          <button
            type="button"
            onClick={onDownloadIndividual}
            disabled={isExporting || isSavingGoogleDoc}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[#303E6C] bg-white hover:bg-[#EEF1F8] disabled:opacity-60 text-sm font-semibold text-[#303E6C] transition-colors"
          >
            {isExporting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            <span>Download Individual Report</span>
          </button>

          <button
            type="button"
            onClick={onSaveToGoogleDocs}
            disabled={isExporting || isSavingGoogleDoc}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] hover:bg-[#EEF1F8] disabled:opacity-60 text-sm font-semibold text-[#303E6C] transition-colors"
          >
            {isSavingGoogleDoc ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <FilePlus2 className="w-4 h-4 text-[#6C7AA7]" />
            )}
            <span>Save to Google Docs</span>
          </button>

          <button
            type="button"
            onClick={onApprove}
            disabled={isExporting || isSavingGoogleDoc}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-[#303E6C] hover:bg-[#253158] disabled:opacity-60 text-sm font-semibold text-white shadow-sm transition-colors"
          >
            <CheckCircle2 className="w-4 h-4" />
            <span>Approve and Add to Master</span>
          </button>
        </div>
      </section>
    </div>
  );
}
