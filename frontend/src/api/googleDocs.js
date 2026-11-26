const BUILD_GOOGLE_CLIENT_ID = (import.meta.env.VITE_GOOGLE_CLIENT_ID || "").trim();
let runtimeGoogleClientId = "";
const DRIVE_FILE_SCOPE = "https://www.googleapis.com/auth/drive.file";

export function setRuntimeGoogleClientId(clientId) {
  runtimeGoogleClientId = (clientId || "").trim();
}

function getGoogleClientId() {
  return BUILD_GOOGLE_CLIENT_ID || runtimeGoogleClientId;
}

const BLACK_COLOR = {
  color: { rgbColor: { red: 0.067, green: 0.094, blue: 0.153 } }, // #111827
};
const NAVY_COLOR = {
  color: { rgbColor: { red: 0.188, green: 0.243, blue: 0.424 } }, // #303E6C
};
const MUTED_COLOR = {
  color: { rgbColor: { red: 0.294, green: 0.333, blue: 0.388 } }, // #4B5563
};
const WHITE_COLOR = {
  color: { rgbColor: { red: 1, green: 1, blue: 1 } },
};
const HEADER_FILL = {
  color: { rgbColor: { red: 0.188, green: 0.243, blue: 0.424 } }, // #303E6C
};
const LIGHT_FILL = {
  color: { rgbColor: { red: 0.965, green: 0.969, blue: 0.984 } }, // #F6F7FB
};

export function isGoogleDocsConfigured() {
  return Boolean(getGoogleClientId());
}

export function requestGoogleAccessToken() {
  return new Promise((resolve, reject) => {
    const clientId = getGoogleClientId();
    if (!clientId) {
      reject(
        new Error(
          "Google Docs export requires GOOGLE_CLIENT_ID (backend env) or VITE_GOOGLE_CLIENT_ID (frontend/.env)."
        )
      );
      return;
    }

    const oauth2 = window.google?.accounts?.oauth2;
    if (!oauth2) {
      reject(
        new Error(
          "Google Sign-In script is not loaded. Please check your internet connection or disable script blockers."
        )
      );
      return;
    }

    const tokenClient = oauth2.initTokenClient({
      client_id: clientId,
      scope: DRIVE_FILE_SCOPE,
      callback: (response) => {
        if (response?.error) {
          reject(
            new Error(`Google authorization failed: ${response.error_description || response.error}`)
          );
          return;
        }
        if (!response?.access_token) {
          reject(new Error("Did not receive a Google Drive access token."));
          return;
        }
        resolve({
          accessToken: response.access_token,
          expiresAt: Date.now() + (Number(response.expires_in) || 3500) * 1000,
        });
      },
      error_callback: (err) => {
        reject(
          new Error(
            err?.type === "popup_closed"
              ? "Google sign-in popup was closed before completing authorization."
              : "Could not open Google sign-in window. Please allow popups for this site."
          )
        );
      },
    });

    tokenClient.requestAccessToken({ prompt: "" });
  });
}

async function parseGoogleApiError(response, fallback) {
  let message = fallback;
  try {
    const payload = await response.json();
    if (payload?.error?.message) {
      message = payload.error.message;
    }
  } catch {
    // Ignore non-JSON error body
  }

  if (response.status === 401) {
    const err = new Error("Google session expired. Please click Save to Google Docs again.");
    err.isAuthExpired = true;
    return err;
  }

  if (response.status === 403 && /docs\.googleapis\.com|Google Docs API/i.test(message)) {
    return new Error(
      "Google Docs API is not enabled in your Google Cloud project. Enable 'Google Docs API' in Google Cloud Console and retry."
    );
  }

  return new Error(message);
}

export async function saveDocxToGoogleDocs({ docxBlob, docTitle, accessToken }) {
  const boundary = `rsa_studio_${Date.now()}_${Math.random().toString(36).slice(2)}`;
  const metadata = {
    name: docTitle.replace(/\.docx$/i, ""),
    mimeType: "application/vnd.google-apps.document",
  };

  const metadataPart =
    `--${boundary}\r\n` +
    `Content-Type: application/json; charset=UTF-8\r\n\r\n` +
    `${JSON.stringify(metadata)}\r\n` +
    `--${boundary}\r\n` +
    `Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document\r\n\r\n`;
  const closingPart = `\r\n--${boundary}--`;

  const body = new Blob([metadataPart, docxBlob, closingPart]);

  const response = await fetch(
    "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,webViewLink",
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": `multipart/related; boundary=${boundary}`,
      },
      body,
    }
  );

  if (!response.ok) {
    throw await parseGoogleApiError(response, `Google Docs creation failed (HTTP ${response.status}).`);
  }

  const data = await response.json();
  return {
    id: data.id,
    name: data.name,
    webViewLink: data.webViewLink || `https://docs.google.com/document/d/${data.id}/edit`,
  };
}

function flattenTabs(tabs = []) {
  const list = [];
  for (const tab of tabs) {
    list.push(tab);
    if (Array.isArray(tab.childTabs) && tab.childTabs.length > 0) {
      list.push(...flattenTabs(tab.childTabs));
    }
  }
  return list;
}

function makeParagraphLine(text, kind = "body", options = {}) {
  const singleLine = String(text ?? "")
    .replace(/\r?\n+/g, " ")
    .trim();
  return {
    type: "paragraph",
    text: `${singleLine || "Not specified"}\n`,
    kind,
    ...options,
  };
}

function makeLabelLine(label, value) {
  const cleanVal =
    String(value ?? "")
      .replace(/\r?\n+/g, " ")
      .trim() || "Not specified";
  const prefix = `${label}: `;
  return makeParagraphLine(`${prefix}${cleanVal}`, "label_line", {
    boldLength: prefix.length,
  });
}

function appendMultilineBody(blocks, text, kind = "body", options = {}) {
  const lines = String(text ?? "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (lines.length === 0) {
    blocks.push(makeParagraphLine("Not specified", kind, options));
    return;
  }
  for (const line of lines) {
    blocks.push(makeParagraphLine(line, kind, options));
  }
}

function appendBullets(blocks, items, emptyFallback = "Not specified") {
  const cleaned = (items || [])
    .map((x) => String(x || "").replace(/^[\s\-•*]+/, "").trim())
    .filter(Boolean);
  if (cleaned.length === 0) {
    blocks.push(makeParagraphLine(emptyFallback, "body"));
    return;
  }
  cleaned.forEach((item) => blocks.push(makeParagraphLine(item, "bullet")));
}

function makeTableBlock(rows, headerRow = true) {
  return {
    type: "table",
    rows,
    headerRow,
  };
}

function buildOverviewTabBlocks(companyName, reports) {
  return [
    makeParagraphLine("RSA – Company-wise Student Interview Performance & Feedback Report", "title"),
    makeLabelLine("Company Name", companyName),
    makeLabelLine("Total Students", String(reports.length)),
    makeParagraphLine(
      "Select a candidate sub-tab in the left Document Tabs panel to open that student's complete RSA report.",
      "muted"
    ),
    makeParagraphLine("Table of Contents", "h2"),
    makeTableBlock([
      ["#", "Candidate Name", "Interview Role", "Interview Rounds", "Selection Status", "Final Rating"],
      ...reports.map((r, idx) => [
        String(idx + 1),
        r.student_info?.student_name || "Not specified",
        r.student_info?.role || "Not specified",
        r.student_info?.interview_rounds || "Not specified",
        r.student_info?.final_status || "Unclear",
        r.overall_rating || "Not rated",
      ]),
    ]),
  ];
}

function buildStudentTabBlocks(companyName, report) {
  const info = report.student_info || {};
  const blocks = [
    makeLabelLine("Candidate Name", info.student_name),
    makeLabelLine("Company", companyName || info.company),
    makeLabelLine("Interview Role", info.role),
    makeLabelLine("Interview Rounds", info.interview_rounds),
    makeLabelLine("Selection Status", info.final_status),
  ];
  appendMultilineBody(blocks, info.status_summary, "body");

  // Interview Process Table
  blocks.push(makeParagraphLine("Interview Process", "h2"));
  const procRows = report.interview_process || [];
  if (procRows.length === 0) {
    blocks.push(makeParagraphLine("No round-by-round breakdown was specified.", "body"));
  } else {
    blocks.push(
      makeTableBlock([
        ["Round", "Candidate's Experience", "Status"],
        ...procRows.map((r) => [
          r.round_name || "Interview Round",
          r.experience || "Not specified",
          r.status || "Unclear",
        ]),
      ])
    );
  }

  // Technical Questions and Candidate Assessment
  blocks.push(makeParagraphLine("Technical Questions and Candidate Assessment", "h2"));
  const questions = report.technical_questions || [];
  if (questions.length === 0) {
    blocks.push(makeParagraphLine("No specific technical questions were reported in the recording.", "body"));
  } else {
    questions.forEach((qa, idx) => {
      const qText = (qa.question || "Not specified").trim().replace(/^"+|"+$/g, "");
      blocks.push(makeParagraphLine(`Q${idx + 1}: "${qText}"`, "h3"));
      blocks.push(makeParagraphLine("Candidate Answer:", "bold_line"));
      appendBullets(blocks, qa.candidate_answer, "Not mentioned in the recording.");
      blocks.push(makeParagraphLine("Expected Answer:", "bold_line"));
      appendBullets(blocks, qa.expected_answer);
      blocks.push(makeLabelLine("Rating", qa.rating || "Not Independently Assessed"));
    });
  }

  // Practical / Live Coding Round Assessments
  (report.practical_round_assessments || []).forEach((prac) => {
    blocks.push(makeParagraphLine(prac.title || "Live Coding / Practical Round Assessment", "h2"));
    blocks.push(makeParagraphLine("Candidate's Explanation:", "bold_line"));
    appendBullets(blocks, prac.candidate_explanation);
    blocks.push(makeLabelLine("Assessment", prac.assessment));
  });

  // Interviewer Feedback
  blocks.push(makeParagraphLine("Interviewer Feedback", "h2"));
  appendBullets(blocks, report.interviewer_feedback);

  // Interview Focus Table
  blocks.push(makeParagraphLine("Interview Focus", "h2"));
  const focusRows = report.interview_focus || [];
  if (focusRows.length === 0) {
    blocks.push(makeParagraphLine("Not specified", "body"));
  } else {
    blocks.push(
      makeTableBlock([
        ["Area", "Important Topics"],
        ...focusRows.map((f) => [f.area || "Area", f.important_topics || "Not specified"]),
      ])
    );
  }

  // Company Expectations
  blocks.push(makeParagraphLine("Company Expectations", "h2"));
  blocks.push(makeParagraphLine("Based on the candidate's account of the interview process:", "body"));
  appendBullets(blocks, report.company_expectations);

  // Selection Status
  blocks.push(makeParagraphLine("Selection Status", "h2"));
  const sel = report.selection_status_details || {};
  blocks.push(makeParagraphLine(sel.headline || info.final_status || "Unclear", "bold_line"));
  appendBullets(blocks, sel.details);

  // Final Rating
  blocks.push(makeParagraphLine("Final Rating", "h2"));
  blocks.push(makeParagraphLine(report.overall_rating || "Not rated", "bold_line"));
  if (report.rating_disclaimer && report.rating_disclaimer !== "Not specified") {
    blocks.push(makeParagraphLine(report.rating_disclaimer, "muted"));
  }

  // Final Remark
  blocks.push(makeParagraphLine("Final Remark", "h2"));
  appendMultilineBody(blocks, report.final_remark, "body");

  // Human Remarks (optional)
  const humanRemarks = (report.human_remarks || []).map((x) => x.trim()).filter(Boolean);
  if (humanRemarks.length > 0) {
    blocks.push(makeParagraphLine("Human Remarks", "h2"));
    appendBullets(blocks, humanRemarks);
  }

  return blocks;
}

function buildPhaseARequestsForTab(tabId, blocks) {
  const requests = [];
  for (const block of blocks) {
    if (block.type === "paragraph") {
      requests.push({
        insertText: {
          endOfSegmentLocation: { segmentId: "", tabId },
          text: block.text,
        },
      });
    } else if (block.type === "table") {
      requests.push({
        insertTable: {
          rows: block.rows.length,
          columns: block.rows[0]?.length || 2,
          endOfSegmentLocation: { segmentId: "", tabId },
        },
      });
    }
  }
  return requests;
}

function getParagraphText(element) {
  const elements = element?.paragraph?.elements || [];
  return elements.map((e) => e.textRun?.content || "").join("");
}

function buildPhaseBRequestsForTab(tabObj, tabId, blocks) {
  const bodyContent = tabObj?.documentTab?.body?.content || [];
  const docParagraphs = bodyContent.filter((el) => el.paragraph);
  const docTables = bodyContent.filter((el) => el.table);

  const styleRequests = [];
  const tableCellOperations = [];

  const paragraphBlocks = blocks.filter((b) => b.type === "paragraph");
  const tableBlocks = blocks.filter((b) => b.type === "table");

  let pCursor = 0;
  for (const pBlock of paragraphBlocks) {
    const targetClean = pBlock.text.trim();
    let matchedIdx = -1;
    for (let i = pCursor; i < docParagraphs.length; i += 1) {
      if (getParagraphText(docParagraphs[i]).trim() === targetClean) {
        matchedIdx = i;
        break;
      }
    }
    if (matchedIdx === -1) continue;
    pCursor = matchedIdx + 1;

    const candidate = docParagraphs[matchedIdx];
    const startIndex = candidate.startIndex;
    const endIndex = candidate.endIndex;
    const textEndIndex = Math.max(startIndex, endIndex - 1);

    styleRequests.push({
      updateTextStyle: {
        range: { startIndex, endIndex: textEndIndex, tabId },
        textStyle: {
          weightedFontFamily: { fontFamily: "Arial" },
          fontSize: { magnitude: 10.5, unit: "PT" },
          foregroundColor: BLACK_COLOR,
        },
        fields: "weightedFontFamily,fontSize,foregroundColor",
      },
    });

    if (pBlock.kind === "title") {
      styleRequests.push({
        updateParagraphStyle: {
          range: { startIndex, endIndex, tabId },
          paragraphStyle: { namedStyleType: "HEADING_1", spaceBelow: { magnitude: 8, unit: "PT" } },
          fields: "namedStyleType,spaceBelow",
        },
      });
      styleRequests.push({
        updateTextStyle: {
          range: { startIndex, endIndex: textEndIndex, tabId },
          textStyle: {
            bold: true,
            weightedFontFamily: { fontFamily: "Arial" },
            fontSize: { magnitude: 18, unit: "PT" },
            foregroundColor: NAVY_COLOR,
          },
          fields: "bold,weightedFontFamily,fontSize,foregroundColor",
        },
      });
    } else if (pBlock.kind === "h2") {
      styleRequests.push({
        updateParagraphStyle: {
          range: { startIndex, endIndex, tabId },
          paragraphStyle: {
            namedStyleType: "HEADING_2",
            spaceAbove: { magnitude: 12, unit: "PT" },
            spaceBelow: { magnitude: 4, unit: "PT" },
          },
          fields: "namedStyleType,spaceAbove,spaceBelow",
        },
      });
      styleRequests.push({
        updateTextStyle: {
          range: { startIndex, endIndex: textEndIndex, tabId },
          textStyle: {
            bold: true,
            weightedFontFamily: { fontFamily: "Arial" },
            fontSize: { magnitude: 13, unit: "PT" },
            foregroundColor: NAVY_COLOR,
          },
          fields: "bold,weightedFontFamily,fontSize,foregroundColor",
        },
      });
    } else if (pBlock.kind === "h3") {
      styleRequests.push({
        updateParagraphStyle: {
          range: { startIndex, endIndex, tabId },
          paragraphStyle: {
            namedStyleType: "HEADING_3",
            spaceAbove: { magnitude: 9, unit: "PT" },
            spaceBelow: { magnitude: 3, unit: "PT" },
          },
          fields: "namedStyleType,spaceAbove,spaceBelow",
        },
      });
      styleRequests.push({
        updateTextStyle: {
          range: { startIndex, endIndex: textEndIndex, tabId },
          textStyle: {
            bold: true,
            weightedFontFamily: { fontFamily: "Arial" },
            fontSize: { magnitude: 11, unit: "PT" },
            foregroundColor: BLACK_COLOR,
          },
          fields: "bold,weightedFontFamily,fontSize,foregroundColor",
        },
      });
    } else if (pBlock.kind === "label_line" && pBlock.boldLength) {
      const boldEnd = Math.min(textEndIndex, startIndex + pBlock.boldLength);
      styleRequests.push({
        updateTextStyle: {
          range: { startIndex, endIndex: boldEnd, tabId },
          textStyle: { bold: true },
          fields: "bold",
        },
      });
    } else if (pBlock.kind === "bold_line") {
      styleRequests.push({
        updateTextStyle: {
          range: { startIndex, endIndex: textEndIndex, tabId },
          textStyle: { bold: true },
          fields: "bold",
        },
      });
    } else if (pBlock.kind === "muted") {
      styleRequests.push({
        updateTextStyle: {
          range: { startIndex, endIndex: textEndIndex, tabId },
          textStyle: { italic: true, foregroundColor: MUTED_COLOR },
          fields: "italic,foregroundColor",
        },
      });
    } else if (pBlock.kind === "bullet") {
      styleRequests.push({
        createParagraphBullets: {
          range: { startIndex, endIndex, tabId },
          bulletPreset: "BULLET_DISC_CIRCLE_SQUARE",
        },
      });
    }
  }

  tableBlocks.forEach((tBlock, tableIdx) => {
    const docTable = docTables[tableIdx];
    if (!docTable?.table?.tableRows) return;
    const tableStartIndex = docTable.startIndex;

    tBlock.rows.forEach((rowValues, rIdx) => {
      const docRow = docTable.table.tableRows[rIdx];
      if (!docRow?.tableCells) return;

      rowValues.forEach((cellText, cIdx) => {
        const docCell = docRow.tableCells[cIdx];
        const cellStart = docCell?.content?.[0]?.startIndex;
        if (typeof cellStart !== "number") return;

        const cleanText = String(cellText ?? "").trim() || "Not specified";
        const isHeaderRow = tBlock.headerRow && rIdx === 0;

        if (isHeaderRow || rIdx % 2 === 0) {
          styleRequests.push({
            updateTableCellStyle: {
              tableRange: {
                tableCellLocation: {
                  tableStartLocation: { index: tableStartIndex, tabId },
                  rowIndex: rIdx,
                  columnIndex: cIdx,
                },
                rowSpan: 1,
                columnSpan: 1,
              },
              tableCellStyle: {
                backgroundColor: isHeaderRow ? HEADER_FILL : LIGHT_FILL,
              },
              fields: "backgroundColor",
            },
          });
        }

        tableCellOperations.push({
          cellStart,
          requests: [
            {
              insertText: {
                location: { index: cellStart, tabId },
                text: cleanText,
              },
            },
            {
              updateTextStyle: {
                range: {
                  startIndex: cellStart,
                  endIndex: cellStart + cleanText.length,
                  tabId,
                },
                textStyle: {
                  weightedFontFamily: { fontFamily: "Arial" },
                  fontSize: { magnitude: 10, unit: "PT" },
                  bold: isHeaderRow,
                  foregroundColor: isHeaderRow ? WHITE_COLOR : BLACK_COLOR,
                },
                fields: "weightedFontFamily,fontSize,bold,foregroundColor",
              },
            },
          ],
        });
      });
    });
  });

  tableCellOperations.sort((a, b) => b.cellStart - a.cellStart);
  const orderedCellRequests = tableCellOperations.flatMap((op) => op.requests);

  return [...styleRequests, ...orderedCellRequests];
}

export async function saveMasterReportWithTabsToGoogleDocs({
  companyName,
  reports,
  accessToken,
}) {
  const cleanCompany = (companyName || "Company").trim();
  const docTitle = `${cleanCompany} – RSA Master Report`;

  const createResp = await fetch("https://docs.googleapis.com/v1/documents", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ title: docTitle }),
  });

  if (!createResp.ok) {
    throw await parseGoogleApiError(
      createResp,
      `Failed to create master Google Doc (HTTP ${createResp.status}).`
    );
  }

  const createdDoc = await createResp.json();
  const documentId = createdDoc.documentId;

  let overviewTabId = createdDoc.tabs?.[0]?.tabProperties?.tabId;
  if (!overviewTabId) {
    const inspectResp = await fetch(
      `https://docs.googleapis.com/v1/documents/${documentId}?includeTabsContent=true`,
      {
        headers: { Authorization: `Bearer ${accessToken}` },
      }
    );
    if (!inspectResp.ok) {
      throw await parseGoogleApiError(inspectResp, "Failed to read initial Google Doc tabs.");
    }
    const inspected = await inspectResp.json();
    overviewTabId = inspected.tabs?.[0]?.tabProperties?.tabId;
  }

  if (!overviewTabId) {
    throw new Error("Could not determine initial Google Doc tab ID.");
  }

  const tabSetupRequests = [
    {
      updateDocumentTabProperties: {
        tabProperties: {
          tabId: overviewTabId,
          title: "Overview & Summary",
        },
        fields: "title",
      },
    },
    ...reports.map((report, idx) => {
      const studentName = (report?.student_info?.student_name || `Student ${idx + 1}`).trim();
      const statusText = (report?.student_info?.final_status || "").trim();
      const rawTitle = statusText ? `${studentName} – ${statusText}` : `${idx + 1}. ${studentName}`;
      const tabTitle = rawTitle.length > 80 ? `${rawTitle.slice(0, 77)}...` : rawTitle;
      return {
        addDocumentTab: {
          tabProperties: {
            title: tabTitle,
            parentTabId: overviewTabId,
          },
        },
      };
    }),
  ];

  const setupResp = await fetch(
    `https://docs.googleapis.com/v1/documents/${documentId}:batchUpdate`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ requests: tabSetupRequests }),
    }
  );

  if (!setupResp.ok) {
    throw await parseGoogleApiError(
      setupResp,
      "Failed to create student sub-tabs in Google Docs."
    );
  }

  const setupData = await setupResp.json();
  const studentTabIds = reports.map(
    (_, idx) => setupData.replies?.[idx + 1]?.addDocumentTab?.tabProperties?.tabId
  );

  if (studentTabIds.some((id) => !id)) {
    throw new Error("Google Docs did not return all student sub-tab IDs.");
  }

  const tabPlans = [
    { tabId: overviewTabId, blocks: buildOverviewTabBlocks(cleanCompany, reports) },
    ...reports.map((report, idx) => ({
      tabId: studentTabIds[idx],
      blocks: buildStudentTabBlocks(cleanCompany, report),
    })),
  ];

  const phaseARequests = tabPlans.flatMap((plan) =>
    buildPhaseARequestsForTab(plan.tabId, plan.blocks)
  );

  const phaseAResp = await fetch(
    `https://docs.googleapis.com/v1/documents/${documentId}:batchUpdate`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ requests: phaseARequests }),
    }
  );

  if (!phaseAResp.ok) {
    throw await parseGoogleApiError(
      phaseAResp,
      "Failed to write student report structures into Google Docs tabs."
    );
  }

  const fullDocResp = await fetch(
    `https://docs.googleapis.com/v1/documents/${documentId}?includeTabsContent=true`,
    {
      headers: { Authorization: `Bearer ${accessToken}` },
    }
  );

  if (!fullDocResp.ok) {
    throw await parseGoogleApiError(
      fullDocResp,
      "Failed to inspect Google Docs layout for formatting."
    );
  }

  const fullDoc = await fullDocResp.json();
  const allDocTabs = flattenTabs(fullDoc.tabs || []);
  const tabById = new Map(allDocTabs.map((t) => [t.tabProperties?.tabId, t]));

  const phaseBRequests = tabPlans.flatMap((plan) =>
    buildPhaseBRequestsForTab(tabById.get(plan.tabId), plan.tabId, plan.blocks)
  );

  if (phaseBRequests.length > 0) {
    const phaseBResp = await fetch(
      `https://docs.googleapis.com/v1/documents/${documentId}:batchUpdate`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ requests: phaseBRequests }),
      }
    );

    if (!phaseBResp.ok) {
      throw await parseGoogleApiError(
        phaseBResp,
        "Failed to format Google Docs tables and headings."
      );
    }
  }

  return {
    id: documentId,
    name: docTitle,
    webViewLink: `https://docs.google.com/document/d/${documentId}/edit`,
  };
}
