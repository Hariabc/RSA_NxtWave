export const SUPPORTED_EXTENSIONS = [
  ".aac",
  ".mp3",
  ".wav",
  ".m4a",
  ".webm",
  ".ogg",
  ".oga",
  ".opus",
  ".mp4",
  ".mpeg",
  ".mpga",
  ".flac",
];

export const DEFAULT_MAX_UPLOAD_MB = 24;

export function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let idx = 0;
  let size = bytes;
  while (size >= 1024 && idx < units.length - 1) {
    size /= 1024;
    idx += 1;
  }
  return `${size.toFixed(idx === 0 ? 0 : 2)} ${units[idx]}`;
}

export function validateAudioFile(file, maxUploadMb = DEFAULT_MAX_UPLOAD_MB) {
  if (!file) {
    return "Please select an audio recording.";
  }

  const name = (file.name || "").toLowerCase();
  const hasSupportedExtension = SUPPORTED_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!hasSupportedExtension) {
    return "Unsupported audio format. Please upload AAC, MP3, WAV, M4A, WEBM, OGG, OPUS, MP4, MPEG, MPGA, or FLAC.";
  }

  if (file.size === 0) {
    return "The selected audio file is empty.";
  }

  const maxBytes = maxUploadMb * 1024 * 1024;
  if (file.size > maxBytes) {
    return `File size (${formatFileSize(file.size)}) exceeds the ${maxUploadMb} MB limit.`;
  }

  return null;
}

export function getStatusBadgeStyle(statusText) {
  const normalized = (statusText || "").toLowerCase();
  if (normalized.includes("selected") || normalized.includes("offer") || normalized.includes("cleared")) {
    return "bg-emerald-50 text-emerald-700 border-emerald-200";
  }
  if (normalized.includes("rejected") || normalized.includes("not selected")) {
    return "bg-rose-50 text-rose-700 border-rose-200";
  }
  if (normalized.includes("waiting") || normalized.includes("pending")) {
    return "bg-amber-50 text-amber-800 border-amber-200";
  }
  return "bg-[#EEF1F8] text-[#303E6C] border-[#D4DCEB]";
}
