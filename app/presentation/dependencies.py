from collections.abc import Generator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.infrastructure.database.session import SessionLocal
from app.infrastructure.repositories.postgres import (
    PostgresArticleRepository,
    PostgresCategoryRepository,
)
from app.application.ports import (
    ArticleRepository,
    CategoryRepository,
)

def get_db() -> Generator[Session, None, None]:
    with SessionLocal.begin() as session:
        yield session

def get_article_repository(
    session: Session = Depends(get_db, scope="function")
) -> ArticleRepository:
    return PostgresArticleRepository(session)

def get_category_repository(
    session: Session = Depends(get_db, scope="function")
) -> CategoryRepository:
    return PostgresCategoryRepository(session)