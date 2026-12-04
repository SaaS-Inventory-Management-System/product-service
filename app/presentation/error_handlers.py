from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

from app.domain.errors import TenantMismatchError


def register_error_handlers(app: FastAPI) -> None:

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(
        request: Request,
        exc: IntegrityError
    ):
        sqlstate = getattr(exc.orig, "sqlstate", None)
        diagnostic = getattr(exc.orig, "diag", None)
        constraint = getattr(diagnostic, "constraint_name", None)

        # unique constraint violation
        if sqlstate == "23505":

            if constraint == "uq_categories_active_name":
                detail = "Category name already exists."

            elif constraint == "uq_articles_active_sku":
                detail = "Article SKU already exists."

            else:
                detail = "Duplicate value violates a database constraint."

            return JSONResponse(
                status_code=409,
                content={"detail": detail}
            )

        # foreign key violation
        if sqlstate == "23503":
            return JSONResponse(
                status_code=409,
                content={
                    "detail": "Referenced category is invalid or does not exist."
                }
            )

        return JSONResponse(
            status_code=500,
            content={"detail": "Database integrity error."}
        )

    @app.exception_handler(OperationalError)
    async def handle_operational_error(
        request: Request,
        exc: OperationalError
    ):
        return JSONResponse(
            status_code=503,
            content={"detail": "Database temporarily unavailable."}
        )

    @app.exception_handler(TenantMismatchError)
    async def handle_tenant_mismatch(
        request: Request,
        exc: TenantMismatchError
    ):
        return JSONResponse(
            status_code=404,
            content={"detail": "Resource not found."}
        )