import json
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.domain.errors.codes import ErrorCode
from app.domain.source_urls import SourceUrlError
from app.modules.ingest.imports import YoutubeImportService
from app.modules.ingest.models import (
    ImportJobResponse,
    UploadResponse,
    YoutubeImportRequest,
)
from app.modules.ingest.service import UploadService
from app.modules.projects.models import ProjectId


def upload_router(
    get_service: Callable[[], UploadService],
    get_imports: Callable[[], YoutubeImportService],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects", tags=["sources"])
    dependency = Depends(get_service)
    imports_dependency = Depends(get_imports)

    @router.post(
        "/{project_id}/sources",
        response_model=UploadResponse | ImportJobResponse,
        status_code=201,
    )
    async def upload(
        project_id: ProjectId,
        request: Request,
        filename: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
        service: UploadService = dependency,
        imports: YoutubeImportService = imports_dependency,
    ) -> UploadResponse | ImportJobResponse | Response:
        if (
            request.headers.get("content-type", "").split(";", 1)[0].lower()
            == "application/json"
        ):
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 8192:
                    raise SourceUrlError(ErrorCode.INVALID_URL)
                body.extend(chunk)
            try:
                submitted = YoutubeImportRequest.model_validate(json.loads(body))
            except (ValueError, json.JSONDecodeError) as error:
                if isinstance(error, ValidationError):
                    raise RequestValidationError(error.errors()) from error
                raise SourceUrlError(ErrorCode.INVALID_URL) from error
            result = await run_in_threadpool(imports.submit, project_id, submitted)
            return JSONResponse(status_code=202, content=result.model_dump(mode="json"))
        if filename is None:
            raise RequestValidationError(
                [
                    {
                        "loc": ("query", "filename"),
                        "msg": "Field required",
                        "type": "missing",
                    }
                ]
            )
        return await service.receive(
            project_id,
            filename,
            request.headers.get("content-type", "").lower(),
            request.headers.get("content-length"),
            request.stream(),
        )

    return router
