from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import grpc
import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from contracts.grpc import product_pb2, product_pb2_grpc

from app.presentation.grpc import product_servicer


@pytest.fixture
def grpc_stub(db_engine, monkeypatch):
    # The existing db_engine fixture verifies product_test_db and applies migrations.
    test_session_factory = sessionmaker(
        bind=db_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(product_servicer, "SessionLocal", test_session_factory)

    with ThreadPoolExecutor(max_workers=2) as executor:
        server = grpc.server(executor)
        product_pb2_grpc.add_ProductServiceServicer_to_server(
            product_servicer.ProductServicer(), server
        )
        port = server.add_insecure_port("127.0.0.1:0")
        server.start()

        try:
            with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
                yield product_pb2_grpc.ProductServiceStub(channel)
        finally:
            server.stop(grace=0).wait()


def article_exists(stub, tenant_id, article_id):
    return stub.ArticleExists(
        product_pb2.ArticleExistsRequest(
            tenant_id=str(tenant_id),
            article_id=str(article_id),
        ),
        timeout=5,
    ).exists


def test_article_exists_checks_tenant_and_soft_delete(grpc_stub, db_engine):
    tenant_id = uuid4()
    active_id = uuid4()
    deleted_id = uuid4()

    insert_article = text(
        """
        INSERT INTO articles (id, tenant_id, name, sku, unit, deleted_at)
        VALUES (:id, :tenant_id, :name, :sku, :unit, :deleted_at)
        """
    )

    # Seed committed rows because each RPC opens its own database session.
    with db_engine.begin() as connection:
        assert connection.scalar(text("SELECT current_database()")) == "product_test_db"

        connection.execute(
            insert_article,
            [
                {
                    "id": active_id,
                    "tenant_id": tenant_id,
                    "name": "Active article",
                    "sku": active_id.hex[:16],
                    "unit": "pcs",
                    "deleted_at": None,
                },
                {
                    "id": deleted_id,
                    "tenant_id": tenant_id,
                    "name": "Deleted article",
                    "sku": deleted_id.hex[:16],
                    "unit": "pcs",
                    "deleted_at": datetime.now(timezone.utc),
                },
            ],
        )

    try:
        assert article_exists(grpc_stub, tenant_id, active_id) is True
        assert article_exists(grpc_stub, tenant_id, uuid4()) is False
        assert article_exists(grpc_stub, uuid4(), active_id) is False
        assert article_exists(grpc_stub, tenant_id, deleted_id) is False

    finally:
        # Delete only the two rows created by this test.
        with db_engine.begin() as connection:
            connection.execute(
                text(
                    """
                    DELETE FROM articles
                    WHERE tenant_id = :tenant_id
                    AND id IN (:active_id, :deleted_id)
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "active_id": active_id,
                    "deleted_id": deleted_id,
                },
            )


@pytest.mark.parametrize("invalid_field", ["tenant_id", "article_id"])
def test_article_exists_rejects_invalid_uuid(grpc_stub, invalid_field):
    request = {
        "tenant_id": str(uuid4()),
        "article_id": str(uuid4()),
    }
    request[invalid_field] = "invalid-uuid"

    with pytest.raises(grpc.RpcError) as error:
        grpc_stub.ArticleExists(
            product_pb2.ArticleExistsRequest(**request),
            timeout=5,
        )

    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT


@pytest.mark.parametrize(
    ("db_error", "expected_status"),
    [
        (
            OperationalError(None, None, Exception("Database unavailable")),
            grpc.StatusCode.UNAVAILABLE,
        ),
        (SQLAlchemyError("Database failure"), grpc.StatusCode.INTERNAL),
    ],
)
def test_article_exists_maps_database_errors(
    grpc_stub, monkeypatch, db_error, expected_status
):
    def failing_begin():
        raise db_error

    monkeypatch.setattr(
        product_servicer,
        "SessionLocal",
        SimpleNamespace(begin=failing_begin),
    )

    with pytest.raises(grpc.RpcError) as error:
        article_exists(grpc_stub, uuid4(), uuid4())

    assert error.value.code() == expected_status
