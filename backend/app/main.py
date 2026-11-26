"""FastAPI entrypoint for the stateless RSA Studio backend."""

from collections import defaultdict, deque
import logging
from pathlib import Path
import time
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.schemas import (
    ExportMasterRequest,
    ExportStudentRequest,
    HealthResponse,
    ProcessResponse,
)
from app.services.docx_service import build_individual_docx, build_master_docx
from app.services.openai_service import (
    build_openai_client,
    generate_rsa_report,
    transcribe_audio_file,
)
from app.utils.file_utils import (
    cleanup_temp_file,
    prepare_audio_for_transcription,
    sanitize_filename_part,
    save_upload_to_temp,
)

logger = logging.getLogger("rsa_studio")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# In-memory sliding window rate limiter (stateless across restarts, zero persistence)
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def _enforce_rate_limit(request: Request, settings: Settings) -> None:
    limit = settings.rate_limit_per_minute
    if limit <= 0:
        return
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _rate_buckets[client_ip]
    cutoff = now - 60.0
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a minute before trying again.",
        )
    bucket.append(now)


def _enforce_optional_access_key(
    settings: Settings,
    x_access_key: str | None = Header(default=None),
) -> None:
    if settings.access_passcode and x_access_key != settings.access_passcode:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing access key.",
        )


def get_openai_client_dep(settings: Settings = Depends(get_settings)):
    return build_openai_client(settings)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="RSA Studio API",
        description="Stateless API for transcribing student interview feedback recordings and generating RSA reports.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check(cfg: Settings = Depends(get_settings)) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="RSA Studio API",
            ai_provider=cfg.active_provider,
            ai_configured=cfg.ai_configured,
            google_client_id=cfg.google_client_id.strip(),
            max_upload_mb=cfg.max_upload_mb,
            stateless=True,
        )

    @app.post("/api/process", response_model=ProcessResponse, tags=["Processing"])
    async def process_student_audio(
        request: Request,
        company_name: str = Form(...),
        student_name: str = Form(...),
        audio: UploadFile = File(...),
        cfg: Settings = Depends(get_settings),
        client=Depends(get_openai_client_dep),
        x_access_key: str | None = Header(default=None),
    ) -> ProcessResponse:
        _enforce_rate_limit(request, cfg)
        _enforce_optional_access_key(cfg, x_access_key)

        cleaned_company = company_name.strip()
        cleaned_student = student_name.strip()
        if not cleaned_company:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Company name is required.",
            )
        if not cleaned_student:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Student name is required.",
            )

        temp_audio_path = None
        converted_audio_path = None
        try:
            temp_audio_path = await save_upload_to_temp(audio, max_bytes=cfg.max_upload_bytes)
            logger.info("Processing audio upload (temporary storage initialized).")

            transcribe_path, converted_audio_path = prepare_audio_for_transcription(temp_audio_path)

            transcript = transcribe_audio_file(
                client=client,
                audio_path=transcribe_path,
                model=cfg.active_transcription_model,
            )

            report = generate_rsa_report(
                client=client,
                transcript=transcript,
                company_name=cleaned_company,
                student_name=cleaned_student,
                model=cfg.active_text_model,
            )
            logger.info("RSA report generated successfully.")
            return ProcessResponse(transcript=transcript, report=report)
        finally:
            await audio.close()
            cleanup_temp_file(converted_audio_path)
            cleanup_temp_file(temp_audio_path)

    @app.post("/api/export/student", tags=["Export"])
    def export_individual_report(
        request: Request,
        payload: ExportStudentRequest,
        cfg: Settings = Depends(get_settings),
        x_access_key: str | None = Header(default=None),
    ) -> Response:
        _enforce_rate_limit(request, cfg)
        _enforce_optional_access_key(cfg, x_access_key)

        docx_bytes = build_individual_docx(
            company_name=payload.company_name,
            report=payload.report,
        )
        safe_company = sanitize_filename_part(payload.company_name, "Company")
        safe_student = sanitize_filename_part(payload.report.student_info.student_name, "Student")
        filename = f"{safe_company}_{safe_student}_RSA.docx"

        return Response(
            content=docx_bytes,
            media_type=DOCX_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.post("/api/export/master", tags=["Export"])
    def export_master_report(
        request: Request,
        payload: ExportMasterRequest,
        cfg: Settings = Depends(get_settings),
        x_access_key: str | None = Header(default=None),
    ) -> Response:
        _enforce_rate_limit(request, cfg)
        _enforce_optional_access_key(cfg, x_access_key)

        docx_bytes = build_master_docx(
            company_name=payload.company_name,
            reports=payload.reports,
        )
        safe_company = sanitize_filename_part(payload.company_name, "Company")
        filename = f"{safe_company}_RSA_Master_Report.docx"

        return Response(
            content=docx_bytes,
            media_type=DOCX_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    static_root = Path(settings.static_dir).resolve()
    index_html = static_root / "index.html"
    if static_root.is_dir() and index_html.is_file():
        assets_dir = static_root / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path == "api" or full_path == "health":
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
            if full_path:
                candidate = (static_root / full_path).resolve()
                if static_root in candidate.parents and candidate.is_file():
                    return FileResponse(candidate)
            return FileResponse(index_html)

    return app


app = create_app()
