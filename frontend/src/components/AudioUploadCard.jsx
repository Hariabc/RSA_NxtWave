import { useRef, useState } from "react";
import {
  AlertCircle,
  FileAudio,
  RefreshCw,
  Sparkles,
  Trash2,
  UploadCloud,
  User,
} from "lucide-react";
import { DEFAULT_MAX_UPLOAD_MB, formatFileSize, validateAudioFile } from "../utils/format";

export default function AudioUploadCard({
  studentName,
  onStudentNameChange,
  selectedFile,
  onFileSelect,
  onGenerate,
  maxUploadMb = DEFAULT_MAX_UPLOAD_MB,
  isProcessing = false,
  errorMessage = "",
  onClearError,
}) {
  const fileInputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [localError, setLocalError] = useState("");

  const handleIncomingFile = (file) => {
    if (!file) return;
    const validationError = validateAudioFile(file, maxUploadMb);
    if (validationError) {
      setLocalError(validationError);
      return;
    }
    setLocalError("");
    onClearError?.();
    onFileSelect(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (isProcessing) return;
    const file = e.dataTransfer.files?.[0];
    handleIncomingFile(file);
  };

  const handleFileInputChange = (e) => {
    const file = e.target.files?.[0];
    handleIncomingFile(file);
    e.target.value = "";
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!studentName.trim()) {
      setLocalError("Please enter the student's name before generating the report.");
      return;
    }
    const validationError = validateAudioFile(selectedFile, maxUploadMb);
    if (validationError) {
      setLocalError(validationError);
      return;
    }
    setLocalError("");
    onGenerate();
  };

  const displayError = localError || errorMessage;

  return (
    <section className="bg-white rounded-2xl border border-[#E2E6F0] shadow-card p-5 sm:p-6">
      <div className="mb-5">
        <h2 className="font-display text-lg font-bold text-[#303E6C]">
          Student Audio Upload
        </h2>
        <p className="text-xs sm:text-sm text-[#6C7AA7] mt-0.5">
          Upload one student&apos;s interview feedback recording at a time for transcription and RSA analysis.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        <div>
          <label
            htmlFor="student-name-input"
            className="block text-sm font-semibold text-[#303E6C] mb-1.5"
          >
            Student Name
          </label>
          <div className="relative">
            <User className="w-4 h-4 text-[#6C7AA7] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              id="student-name-input"
              type="text"
              value={studentName}
              onChange={(e) => {
                onStudentNameChange(e.target.value);
                if (localError) setLocalError("");
                onClearError?.();
              }}
              disabled={isProcessing}
              placeholder="Enter student full name (e.g., Akash)"
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#D4DCEB] bg-[#FAFBFD] text-sm text-[#1E2438] placeholder-[#8E99B8] focus:outline-none focus:ring-2 focus:ring-[#303E6C]/20 focus:border-[#303E6C] transition-all"
            />
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between gap-2 mb-1.5">
            <label className="block text-sm font-semibold text-[#303E6C]">
              Audio File Upload
            </label>
            <span className="text-xs font-medium text-[#6C7AA7]">
              Max {maxUploadMb} MB
            </span>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept=".aac,.mp3,.wav,.m4a,.webm,.ogg,.oga,.opus,.mp4,.mpeg,.mpga,.flac,audio/*"
            onChange={handleFileInputChange}
            className="hidden"
          />

          {!selectedFile ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={(e) => {
                e.preventDefault();
                setIsDragging(false);
              }}
              onDrop={handleDrop}
              className={`rounded-2xl border-2 border-dashed p-6 sm:p-8 text-center transition-colors ${
                isDragging
                  ? "border-[#303E6C] bg-[#EEF1F8]/60"
                  : "border-[#D4DCEB] bg-[#FAFBFD] hover:border-[#6C7AA7]"
              }`}
            >
              <div className="w-12 h-12 rounded-2xl bg-[#EEF1F8] text-[#303E6C] flex items-center justify-center mx-auto mb-3">
                <UploadCloud className="w-6 h-6" />
              </div>
              <p className="text-sm font-semibold text-[#303E6C]">
                Drag and drop the interview audio recording here
              </p>
              <p className="text-xs text-[#6C7AA7] mt-1">
                Supported formats: AAC, MP3, WAV, M4A, WEBM, OGG, OPUS, MP4, MPEG, MPGA, FLAC (Max {maxUploadMb} MB)
              </p>

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={isProcessing}
                className="mt-4 inline-flex items-center justify-center px-4 py-2 rounded-xl border border-[#D4DCEB] bg-white hover:bg-[#F6F7FB] text-sm font-semibold text-[#303E6C] shadow-sm transition-colors"
              >
                Browse File
              </button>
            </div>
          ) : (
            <div className="rounded-2xl border border-[#D4DCEB] bg-[#FAFBFD] p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-center gap-3.5 min-w-0">
                <div className="w-11 h-11 rounded-xl bg-[#303E6C] text-white flex items-center justify-center shrink-0">
                  <FileAudio className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#303E6C] truncate">
                    {selectedFile.name}
                  </p>
                  <p className="text-xs text-[#6C7AA7] mt-0.5">
                    {formatFileSize(selectedFile.size)} &bull; Ready to process
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isProcessing}
                  className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-[#D4DCEB] bg-white hover:bg-[#F6F7FB] text-xs font-semibold text-[#303E6C] transition-colors"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Replace</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onFileSelect(null);
                    setLocalError("");
                    onClearError?.();
                  }}
                  disabled={isProcessing}
                  className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-rose-200 bg-white hover:bg-rose-50 text-xs font-semibold text-rose-600 transition-colors"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Remove</span>
                </button>
              </div>
            </div>
          )}
        </div>

        {displayError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 flex items-start gap-2.5 text-sm text-rose-800"
          >
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            <span>{displayError}</span>
          </div>
        )}

        <div className="pt-1 flex justify-end">
          <button
            type="submit"
            disabled={isProcessing}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-[#303E6C] hover:bg-[#253158] disabled:opacity-60 disabled:cursor-not-allowed text-white text-sm font-semibold shadow-sm transition-colors"
          >
            <Sparkles className="w-4 h-4" />
            <span>Generate RSA Report</span>
          </button>
        </div>
      </form>
    </section>
  );
}
