"""Web layer: the FastAPI delivery mechanism.

It receives the injected use cases, exposes them as HTTP routes, and
translates domain errors into HTTP status codes. This is the only place that
imports FastAPI.
"""
from uuid import UUID

from fastapi import APIRouter, HTTPException, Depends

from app.domain.errors import ArticleNotFoundError, ArticleAlreadyExistsError, CategoryNotFoundError
from app.application.usecases.article import (
    GetArticle, 
    CreateArticle,
    ListArticles,
    SearchArticles,
    UpdateArticle,
    DeleteArticle
)
from app.application.ports import ArticleRepository, CategoryRepository
from app.presentation.schemas import (
    ArticleCreateRequest, 
    ArticleResponse,
    ArticleUpdateRequest,
)
from app.presentation.dependencies import (
    get_category_repository,
    get_article_repository,
)

# TEMPORARY
DEV_TENANT_ID = UUID("11111111-1111-4111-8111-111111111111")

router = APIRouter(
    prefix="/articles",
    tags=["Articles"]
)

@router.post("", response_model=ArticleResponse, status_code=201)
def create_article(
    request: ArticleCreateRequest,
    repository: ArticleRepository = Depends(get_article_repository),
    category_repository: CategoryRepository = Depends(get_category_repository)
):
    try:
        article = CreateArticle(repository, category_repository)(
            tenant_id=DEV_TENANT_ID,
            name=request.name,
            sku=request.sku,
            unit=request.unit,
            category_id=request.category_id
        )
    except ArticleAlreadyExistsError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error
    except CategoryNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error
    
    return article

@router.get("/{article_id}", response_model=ArticleResponse)
def get_article(
    article_id: UUID,
    repository: ArticleRepository = Depends(get_article_repository),
):
    try:
        article = GetArticle(repository)(
            tenant_id=DEV_TENANT_ID,
            article_id=article_id
        )
    except ArticleNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    return article

@router.get("", response_model=list[ArticleResponse])
def list_articles(
    search: str | None = None,
    repository: ArticleRepository = Depends(get_article_repository)
):

    if search is None:
        return ListArticles(repository)(
            tenant_id=DEV_TENANT_ID
        )

    try:
        return SearchArticles(repository)(
            tenant_id=DEV_TENANT_ID,
            query=search
        )

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

@router.put("/{article_id}", response_model=ArticleResponse)
def update_article(
    article_id: UUID,
    request: ArticleUpdateRequest,
    repository: ArticleRepository = Depends(get_article_repository),
    category_repository: CategoryRepository = Depends(get_category_repository)
):
    try:
        return UpdateArticle(repository, category_repository)(
            tenant_id=DEV_TENANT_ID,
            article_id=article_id,
            name=request.name,
            sku=request.sku,
            unit=request.unit,
            category_id=request.category_id
        )
    
    except ArticleNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error
    except ArticleAlreadyExistsError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error
    except CategoryNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

@router.delete("/{article_id}", status_code=204)
def delete_article(
    article_id: UUID,
    repository: ArticleRepository = Depends(get_article_repository),
):
    try:
        DeleteArticle(repository)(
            tenant_id=DEV_TENANT_ID,
            article_id=article_id
        )

    except ArticleNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error
