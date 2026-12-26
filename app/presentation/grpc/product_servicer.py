from uuid import UUID

import grpc
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from contracts.grpc import product_pb2, product_pb2_grpc

from app.infrastructure.database.session import SessionLocal
from app.infrastructure.repositories.postgres import PostgresArticleRepository
from app.application.usecases.article import ArticleExists

class ProductServicer(product_pb2_grpc.ProductServiceServicer):

    def ArticleExists(self, request, context):
        try:
            tenant_id = UUID(request.tenant_id)
            article_id = UUID(request.article_id)
        except ValueError:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Invalid tenant_id or article_id."
            )

        try:
            with SessionLocal.begin() as session:
                repository = PostgresArticleRepository(session)
                usecase = ArticleExists(repository)
                exists = usecase(tenant_id, article_id)

        except OperationalError:
            context.abort(
                grpc.StatusCode.UNAVAILABLE,
                "Database unavailable."
            )

        except SQLAlchemyError:
            context.abort(
                grpc.StatusCode.INTERNAL,
                "Database error."
            )

        return product_pb2.ArticleExistsResponse(exists=exists)