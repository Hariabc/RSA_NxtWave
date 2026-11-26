const rawBase = import.meta.env.VITE_API_BASE_URL;
export const API_BASE_URL = (
  rawBase !== undefined && rawBase !== ""
    ? rawBase
    : rawBase === "" || !import.meta.env.DEV
      ? ""
      : "http://localhost:8000"
).replace(/\/+$/, "");

const ACCESS_KEY = import.meta.env.VITE_ACCESS_KEY || "";

function buildHeaders(extra = {}) {
  const headers = { ...extra };
  if (ACCESS_KEY) {
    headers["X-Access-Key"] = ACCESS_KEY;
  }
  return headers;
}

async function parseErrorMessage(response, fallback) {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg;
    }
  } catch {
    // Ignore non-JSON error body
  }
  return fallback;
}

function extractFilename(disposition, fallback) {
  if (!disposition) return fallback;
  const match = disposition.match(/filename\*?=(?:UTF-8'')?["']?([^"';]+)["']?/i);
  if (match && match[1]) {
    return decodeURIComponent(match[1]);
  }
  return fallback;
}

export function sanitizeFilenamePart(value, fallback = "Report") {
  const cleaned = (value || "")
    .trim()
    .replace(/[^\w\s-]/g, "")
    .replace(/\s+/g, "_")
    .replace(/^[_-]+|[_-]+$/g, "");
  return cleaned || fallback;
}

function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function checkHealth() {
  const response = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
  });
  if (!response.ok) {
    throw new Error("Backend service is unavailable.");
  }
  return response.json();
}

export function processStudentAudio({ companyName, studentName, audioFile, onStageChange }) {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("company_name", companyName);
    formData.append("student_name", studentName);
    formData.append("audio", audioFile);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/process`);
    if (ACCESS_KEY) {
      xhr.setRequestHeader("X-Access-Key", ACCESS_KEY);
    }

    let timers = [];
    const clearTimers = () => {
      timers.forEach((id) => clearTimeout(id));
      timers = [];
    };

    onStageChange?.("uploading");

    xhr.upload.onload = () => {
      onStageChange?.("transcribing");
      timers.push(setTimeout(() => onStageChange?.("analyzing"), 2800));
      timers.push(setTimeout(() => onStageChange?.("generating"), 6500));
    };

    xhr.onload = () => {
      clearTimers();
      let payload = null;
      try {
        payload = JSON.parse(xhr.responseText || "{}");
      } catch {
        payload = null;
      }

      if (xhr.status >= 200 && xhr.status < 300 && payload?.report) {
        onStageChange?.("preparing");
        setTimeout(() => resolve(payload), 250);
        return;
      }

      const detail =
        typeof payload?.detail === "string"
          ? payload.detail
          : Array.isArray(payload?.detail) && payload.detail[0]?.msg
            ? payload.detail[0].msg
            : `Audio processing failed (HTTP ${xhr.status || "error"}).`;
      reject(new Error(detail));
    };

    xhr.onerror = () => {
      clearTimers();
      reject(
        new Error(
          `Could not reach the backend API at ${API_BASE_URL || window.location.origin}. Please ensure the backend server is running.`
        )
      );
    };

    xhr.ontimeout = () => {
      clearTimers();
      reject(new Error("The request timed out while processing the recording. Please try again."));
    };

    xhr.timeout = 240000;
    xhr.send(formData);
  });
}

export async function fetchStudentDocxBlob(companyName, report) {
  const response = await fetch(`${API_BASE_URL}/api/export/student`, {
    method: "POST",
    headers: buildHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      company_name: companyName,
      report,
    }),
  });

  if (!response.ok) {
    const msg = await parseErrorMessage(response, "Failed to generate the individual Word report.");
    throw new Error(msg);
  }

  const blob = await response.blob();
  const fallbackName = `${sanitizeFilenamePart(companyName, "Company")}_${sanitizeFilenamePart(
    report?.student_info?.student_name,
    "Student"
  )}_RSA.docx`;
  const filename = extractFilename(response.headers.get("Content-Disposition"), fallbackName);
  return { blob, filename };
}

export async function exportStudentReport(companyName, report) {
  const { blob, filename } = await fetchStudentDocxBlob(companyName, report);
  triggerBlobDownload(blob, filename);
  return filename;
}

export async function fetchMasterDocxBlob(companyName, reports) {
  const response = await fetch(`${API_BASE_URL}/api/export/master`, {
    method: "POST",
    headers: buildHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      company_name: companyName,
      reports,
    }),
  });

  if (!response.ok) {
    const msg = await parseErrorMessage(response, "Failed to generate the consolidated master report.");
    throw new Error(msg);
  }

  const blob = await response.blob();
  const fallbackName = `${sanitizeFilenamePart(companyName, "Company")}_RSA_Master_Report.docx`;
  const filename = extractFilename(response.headers.get("Content-Disposition"), fallbackName);
  return { blob, filename };
}

export async function exportMasterReport(companyName, reports) {
  const { blob, filename } = await fetchMasterDocxBlob(companyName, reports);
  triggerBlobDownload(blob, filename);
  return filename;
}
