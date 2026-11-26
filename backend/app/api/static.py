from pathlib import PurePosixPath

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from app.api.errors import error_response
from app.domain.errors.codes import ErrorCode


class SpaStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        if scope["method"] not in {"GET", "HEAD"}:
            raise HTTPException(status_code=405)
        clean = path.replace(chr(92), "/").lstrip("/")
        if (
            clean in {"api", "data"}
            or clean.startswith(("api/", "data/"))
            or any(
                part.startswith(".") and part != "."
                for part in PurePosixPath(clean).parts
            )
        ):
            return error_response(ErrorCode.NOT_FOUND)
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            # Only extensionless browser navigation gets the SPA entrypoint.
            if PurePosixPath(clean).suffix or "text/html" not in Headers(
                scope=scope
            ).get("accept", ""):
                raise
            response = await super().get_response("index.html", scope)
        response.headers["Cache-Control"] = (
            "no-cache"
            if response.media_type == "text/html"
            else "public, max-age=31536000, immutable"
        )
        return response
