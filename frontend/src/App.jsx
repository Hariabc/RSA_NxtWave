import { useEffect, useState } from "react";
import { ClipboardList, FileCheck2, ShieldAlert } from "lucide-react";
import {
  checkHealth,
  exportMasterReport,
  exportStudentReport,
  fetchStudentDocxBlob,
  processStudentAudio,
} from "./api/client";
import {
  requestGoogleAccessToken,
  saveDocxToGoogleDocs,
  saveMasterReportWithTabsToGoogleDocs,
  setRuntimeGoogleClientId,
} from "./api/googleDocs";
import AudioUploadCard from "./components/AudioUploadCard";
import CompanyReportsTab from "./components/CompanyReportsTab";
import CompanySessionBar from "./components/CompanySessionBar";
import ConfirmModal from "./components/ConfirmModal";
import Header from "./components/Header";
import HeroSection from "./components/HeroSection";
import ProcessingStatus from "./components/ProcessingStatus";
import ReportEditor from "./components/ReportEditor";
import SessionWarningBanner from "./components/SessionWarningBanner";
import { DEFAULT_MAX_UPLOAD_MB } from "./utils/format";

export default function App() {
  // Pure in-memory session state (cleared on page refresh/close)
  const [companyName, setCompanyName] = useState("");
  const [approvedReports, setApprovedReports] = useState([]);
  const [activeTab, setActiveTab] = useState("process");

  // Student upload & processing state
  const [studentName, setStudentName] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [processingStage, setProcessingStage] = useState(null);
  const [processError, setProcessError] = useState("");

  // Human review state (locks next upload until approved or discarded)
  const [pendingReview, setPendingReview] = useState(null);

  // Export states
  const [isExportingStudent, setIsExportingStudent] = useState(false);
  const [isSavingStudentGoogleDoc, setIsSavingStudentGoogleDoc] = useState(false);
  const [reviewExportFeedback, setReviewExportFeedback] = useState(null);
  const [isExportingMaster, setIsExportingMaster] = useState(false);
  const [isSavingMasterGoogleDoc, setIsSavingMasterGoogleDoc] = useState(false);
  const [exportingMasterStudentId, setExportingMasterStudentId] = useState(null);
  const [masterExportFeedback, setMasterExportFeedback] = useState(null);

  // Ephemeral in-memory Google OAuth token (never stored in localStorage/backend)
  const [googleToken, setGoogleToken] = useState(null);

  // Backend health & config
  const [backendStatus, setBackendStatus] = useState("checking");
  const [maxUploadMb, setMaxUploadMb] = useState(DEFAULT_MAX_UPLOAD_MB);

  // Confirmation modal state
  const [confirmDialog, setConfirmDialog] = useState(null);

  useEffect(() => {
    let active = true;
    checkHealth()
      .then((data) => {
        if (!active) return;
        setBackendStatus("online");
        if (typeof data?.max_upload_mb === "number" && data.max_upload_mb > 0) {
          setMaxUploadMb(data.max_upload_mb);
        }
        if (typeof data?.google_client_id === "string" && data.google_client_id.trim()) {
          setRuntimeGoogleClientId(data.google_client_id);
        }
      })
      .catch(() => {
        if (!active) return;
        setBackendStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleStartCompanySession = (name) => {
    setCompanyName(name);
    setApprovedReports([]);
    setPendingReview(null);
    setStudentName("");
    setSelectedFile(null);
    setProcessError("");
    setReviewExportFeedback(null);
    setMasterExportFeedback(null);
    setActiveTab("process");
  };

  const handleGenerateReport = async () => {
    if (!companyName || !selectedFile || !studentName.trim()) return;
    if (pendingReview) return;

    setProcessError("");
    setReviewExportFeedback(null);
    setProcessingStage("uploading");

    try {
      const result = await processStudentAudio({
        companyName,
        studentName: studentName.trim(),
        audioFile: selectedFile,
        onStageChange: setProcessingStage,
      });

      setPendingReview({
        transcript: result.transcript,
        report: result.report,
      });
      setProcessingStage(null);
    } catch (err) {
      setProcessingStage(null);
      setProcessError(err?.message || "Failed to process the interview recording.");
    }
  };

  const handleDownloadIndividualFromReview = async () => {
    if (!pendingReview) return;
    setIsExportingStudent(true);
    setReviewExportFeedback(null);
    try {
      const filename = await exportStudentReport(companyName, pendingReview.report);
      setReviewExportFeedback({
        type: "success",
        message: `Downloaded individual report: ${filename}`,
      });
    } catch (err) {
      setReviewExportFeedback({
        type: "error",
        message: err?.message || "Failed to download the individual Word report.",
      });
    } finally {
      setIsExportingStudent(false);
    }
  };

  const getValidGoogleToken = async () => {
    if (googleToken?.accessToken && googleToken.expiresAt > Date.now() + 60000) {
      return googleToken.accessToken;
    }
    const fresh = await requestGoogleAccessToken();
    setGoogleToken(fresh);
    return fresh.accessToken;
  };

  const handleSaveIndividualToGoogleDocs = async () => {
    if (!pendingReview) return;
    setIsSavingStudentGoogleDoc(true);
    setReviewExportFeedback(null);
    try {
      const accessToken = await getValidGoogleToken();
      const { blob, filename } = await fetchStudentDocxBlob(companyName, pendingReview.report);
      const created = await saveDocxToGoogleDocs({
        docxBlob: blob,
        docTitle: filename,
        accessToken,
      });
      setReviewExportFeedback({
        type: "success",
        message: `Saved to Google Docs: ${created.name}`,
        url: created.webViewLink,
      });
    } catch (err) {
      if (err?.isAuthExpired) {
        setGoogleToken(null);
      }
      setReviewExportFeedback({
        type: "error",
        message: err?.message || "Failed to save report to Google Docs.",
      });
    } finally {
      setIsSavingStudentGoogleDoc(false);
    }
  };

  const handleSaveMasterToGoogleDocs = async () => {
    if (approvedReports.length === 0) return;
    setIsSavingMasterGoogleDoc(true);
    setMasterExportFeedback(null);
    try {
      const accessToken = await getValidGoogleToken();
      const reports = approvedReports.map((item) => item.report);
      const created = await saveMasterReportWithTabsToGoogleDocs({
        companyName,
        reports,
        accessToken,
      });
      setMasterExportFeedback({
        type: "success",
        message: `Saved master Google Doc with ${reports.length} student sub-tab(s): ${created.name}`,
        url: created.webViewLink,
      });
    } catch (err) {
      if (err?.isAuthExpired) {
        setGoogleToken(null);
      }
      setMasterExportFeedback({
        type: "error",
        message: err?.message || "Failed to save master report to Google Docs.",
      });
    } finally {
      setIsSavingMasterGoogleDoc(false);
    }
  };

  const handleApproveAndAdd = () => {
    if (!pendingReview) return;
    const entry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      report: pendingReview.report,
    };
    setApprovedReports((prev) => [...prev, entry]);
    setPendingReview(null);
    setStudentName("");
    setSelectedFile(null);
    setProcessError("");
    setReviewExportFeedback(null);
    setMasterExportFeedback(null);
  };

  const handleConfirmDiscard = () => {
    setPendingReview(null);
    setStudentName("");
    setSelectedFile(null);
    setProcessError("");
    setReviewExportFeedback(null);
    setConfirmDialog(null);
  };

  const handleConfirmNewCompany = () => {
    setCompanyName("");
    setApprovedReports([]);
    setPendingReview(null);
    setStudentName("");
    setSelectedFile(null);
    setProcessError("");
    setReviewExportFeedback(null);
    setMasterExportFeedback(null);
    setActiveTab("process");
    setConfirmDialog(null);
  };

  const handleDownloadMaster = async () => {
    if (approvedReports.length === 0) return;
    setIsExportingMaster(true);
    setMasterExportFeedback(null);
    try {
      const reports = approvedReports.map((item) => item.report);
      const filename = await exportMasterReport(companyName, reports);
      setMasterExportFeedback({
        type: "success",
        message: `Downloaded consolidated master report: ${filename}`,
      });
    } catch (err) {
      setMasterExportFeedback({
        type: "error",
        message: err?.message || "Failed to download the consolidated master report.",
      });
    } finally {
      setIsExportingMaster(false);
    }
  };

  const handleDownloadIndividualFromMaster = async (entry) => {
    setExportingMasterStudentId(entry.id);
    setMasterExportFeedback(null);
    try {
      const filename = await exportStudentReport(companyName, entry.report);
      setMasterExportFeedback({
        type: "success",
        message: `Downloaded individual report: ${filename}`,
      });
    } catch (err) {
      setMasterExportFeedback({
        type: "error",
        message: err?.message || "Failed to download the individual Word report.",
      });
    } finally {
      setExportingMasterStudentId(null);
    }
  };

  const handleConfirmRemoveStudent = (entry) => {
    setApprovedReports((prev) => prev.filter((item) => item.id !== entry.id));
    setMasterExportFeedback(null);
    setConfirmDialog(null);
  };

  const isProcessing = Boolean(processingStage);

  return (
    <div className="min-h-screen flex flex-col bg-[#F6F7FB]">
      <Header backendStatus={backendStatus} />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 pb-16">
        <HeroSection />
        <SessionWarningBanner />

        <div className="space-y-6">
          <CompanySessionBar
            companyName={companyName}
            studentCount={approvedReports.length}
            onStartSession={handleStartCompanySession}
            onRequestNewCompany={() =>
              setConfirmDialog({
                type: "new_company",
              })
            }
            disabled={isProcessing}
          />

          {companyName && (
            <>
              {/* Clean 2-tab switcher */}
              <div
                role="tablist"
                aria-label="RSA Studio workspace views"
                className="inline-flex w-full sm:w-auto p-1 rounded-xl bg-white border border-[#E2E6F0] shadow-sm"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "process"}
                  onClick={() => setActiveTab("process")}
                  className={`flex-1 sm:flex-initial inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-colors ${
                    activeTab === "process"
                      ? "bg-[#303E6C] text-white"
                      : "text-[#596589] hover:text-[#303E6C]"
                  }`}
                >
                  <ClipboardList className="w-4 h-4" />
                  <span>Student Assessment</span>
                  {pendingReview && (
                    <span className="w-2 h-2 rounded-full bg-amber-400" title="Pending review" />
                  )}
                </button>

                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "reports"}
                  onClick={() => setActiveTab("reports")}
                  className={`flex-1 sm:flex-initial inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-colors ${
                    activeTab === "reports"
                      ? "bg-[#303E6C] text-white"
                      : "text-[#596589] hover:text-[#303E6C]"
                  }`}
                >
                  <FileCheck2 className="w-4 h-4" />
                  <span>Company Reports</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-xs font-bold ${
                      activeTab === "reports"
                        ? "bg-white/20 text-white"
                        : "bg-[#EEF1F8] text-[#303E6C]"
                    }`}
                  >
                    {approvedReports.length}
                  </span>
                </button>
              </div>

              {activeTab === "process" && (
                <>
                  {isProcessing ? (
                    <ProcessingStatus
                      currentStage={processingStage}
                      studentName={studentName}
                    />
                  ) : pendingReview ? (
                    <ReportEditor
                      report={pendingReview.report}
                      transcript={pendingReview.transcript}
                      onChange={(updatedReport) =>
                        setPendingReview((prev) => ({
                          ...prev,
                          report: updatedReport,
                        }))
                      }
                      onDownloadIndividual={handleDownloadIndividualFromReview}
                      onSaveToGoogleDocs={handleSaveIndividualToGoogleDocs}
                      onApprove={handleApproveAndAdd}
                      onRequestDiscard={() => setConfirmDialog({ type: "discard" })}
                      isExporting={isExportingStudent}
                      isSavingGoogleDoc={isSavingStudentGoogleDoc}
                      exportFeedback={reviewExportFeedback}
                    />
                  ) : (
                    <AudioUploadCard
                      studentName={studentName}
                      onStudentNameChange={setStudentName}
                      selectedFile={selectedFile}
                      onFileSelect={setSelectedFile}
                      onGenerate={handleGenerateReport}
                      maxUploadMb={maxUploadMb}
                      isProcessing={isProcessing}
                      errorMessage={processError}
                      onClearError={() => setProcessError("")}
                    />
                  )}
                </>
              )}

              {activeTab === "reports" && (
                <CompanyReportsTab
                  companyName={companyName}
                  approvedReports={approvedReports}
                  onDownloadMaster={handleDownloadMaster}
                  onSaveMasterToGoogleDocs={handleSaveMasterToGoogleDocs}
                  onDownloadIndividual={handleDownloadIndividualFromMaster}
                  onRequestRemove={(entry) =>
                    setConfirmDialog({ type: "remove_student", payload: entry })
                  }
                  isExportingMaster={isExportingMaster}
                  isSavingMasterGoogleDoc={isSavingMasterGoogleDoc}
                  exportingStudentId={exportingMasterStudentId}
                  exportFeedback={masterExportFeedback}
                />
              )}
            </>
          )}
        </div>
      </main>

      <footer className="border-t border-[#E4E8F2] bg-white/80 py-4">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-[#6C7AA7]">
          <p>RSA Studio &bull; Stateless Interview Feedback &amp; Report Automation</p>
          <p className="inline-flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5 text-amber-600 shrink-0" />
            <span>
              No user login is enabled. For public deployments, enable rate limiting or an access passcode on the backend.
            </span>
          </p>
        </div>
      </footer>

      <ConfirmModal
        isOpen={confirmDialog?.type === "new_company"}
        title="Start New Company Session?"
        message={
          approvedReports.length > 0 || pendingReview
            ? `Starting a new company session will clear ${companyName}'s active session, including ${approvedReports.length} approved report(s)${
                pendingReview ? " and 1 unapproved report in review" : ""
              }. Make sure you have downloaded the master report first.`
            : `Clear the active session for ${companyName} and start a new company?`
        }
        confirmLabel="Clear & Start New"
        destructive
        onConfirm={handleConfirmNewCompany}
        onCancel={() => setConfirmDialog(null)}
      />

      <ConfirmModal
        isOpen={confirmDialog?.type === "discard"}
        title="Discard Generated Report?"
        message="This will permanently discard the current student's generated RSA report and transcript from browser memory so you can process another recording."
        confirmLabel="Discard Report"
        destructive
        onConfirm={handleConfirmDiscard}
        onCancel={() => setConfirmDialog(null)}
      />

      <ConfirmModal
        isOpen={confirmDialog?.type === "remove_student"}
        title="Remove Student Report?"
        message={
          confirmDialog?.payload
            ? `Remove ${confirmDialog.payload.report.student_info.student_name}'s approved RSA report from ${companyName}'s master list?`
            : ""
        }
        confirmLabel="Remove Report"
        destructive
        onConfirm={() => handleConfirmRemoveStudent(confirmDialog.payload)}
        onCancel={() => setConfirmDialog(null)}
      />
    </div>
  );
}
