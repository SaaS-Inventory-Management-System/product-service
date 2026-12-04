from uuid import UUID

from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.domain.entities import Category, Article
from app.domain.errors import TenantMismatchError
from app.application.ports import CategoryRepository, ArticleRepository
from app.infrastructure.database.models import CategoryModel, ArticleModel


class PostgresCategoryRepository(CategoryRepository):

    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _to_domain(model: CategoryModel) -> Category:
        return Category(
            id=model.id,
            tenant_id=model.tenant_id,
            name=model.name,
            deleted_at=model.deleted_at,
        )

    def save(self, category: Category) -> None:

        # 1. find existing CategoryModel by category.id
        existing_model = self.session.get(CategoryModel, category.id)

        # 2. if model doesn't exist:
        if existing_model is None:
            new_model = CategoryModel(
                id=category.id,
                tenant_id=category.tenant_id,
                name=category.name,
                deleted_at=category.deleted_at
            )
            self.session.add(new_model)
        
        # 3. if model exists:
        else:
            if existing_model.tenant_id != category.tenant_id:
                raise TenantMismatchError("Category belongs to another tenant.")

            existing_model.name = category.name
            existing_model.deleted_at = category.deleted_at

        self.session.flush()

    def get_by_id(self, tenant_id: UUID, category_id: UUID) -> Category | None:

        stmt = (
            select(CategoryModel)
            .where(
                CategoryModel.tenant_id == tenant_id,
                CategoryModel.id == category_id,
                CategoryModel.deleted_at.is_(None)
            )
        )

        model = self.session.scalar(stmt)

        if model is None:
            return None

        return self._to_domain(model)

    def get_by_name(self, tenant_id: UUID, name: str) -> Category | None:

        stmt = (
            select(CategoryModel)
            .where(
                CategoryModel.tenant_id == tenant_id,
                func.lower(CategoryModel.name) == name.strip().lower(),
                CategoryModel.deleted_at.is_(None)
            )
        )

        model = self.session.scalar(stmt)

        if model is None:
            return None

        return self._to_domain(model)

    def list_categories(self, tenant_id: UUID) -> list[Category]:

        stmt = (
            select(CategoryModel)
            .where(
                CategoryModel.tenant_id == tenant_id,
                CategoryModel.deleted_at.is_(None)
            )
        )

        models = self.session.scalars(stmt).all()

        return [self._to_domain(model) for model in models]

    def search(
        self,
        tenant_id: UUID,
        query: str
    ) -> list[Category]:
        query = query.strip().lower()

        stmt = (
            select(CategoryModel)
            .where(
                CategoryModel.tenant_id == tenant_id,
                CategoryModel.deleted_at.is_(None),
                func.lower(CategoryModel.name).contains(query, autoescape=True)
            )
        )

        models = self.session.scalars(stmt).all()
        
        return [self._to_domain(model) for model in models]


class PostgresArticleRepository(ArticleRepository):

    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _to_domain(model: ArticleModel) -> Article:
        return Article(
            id=model.id,
            tenant_id=model.tenant_id,
            name=model.name,
            sku=model.sku,
            unit=model.unit,
            category_id=model.category_id,
            deleted_at=model.deleted_at,
        )

    def save(self, article: Article) -> None:
        # TODO:
        existing_model = self.session.get(ArticleModel, article.id)

        if existing_model is None:
            new_model = ArticleModel(
                id=article.id,
                tenant_id=article.tenant_id,
                name=article.name,
                sku=article.sku,
                unit=article.unit,
                category_id=article.category_id,
                deleted_at=article.deleted_at,
            )
            self.session.add(new_model)
        else:
            if existing_model.tenant_id != article.tenant_id:
                raise TenantMismatchError("Article belongs to another tenant.")

            existing_model.name = article.name
            existing_model.sku = article.sku
            existing_model.unit = article.unit
            existing_model.category_id = article.category_id
            existing_model.deleted_at = article.deleted_at

        self.session.flush()

    def get_by_id(
        self,
        tenant_id: UUID,
        article_id: UUID
    ) -> Article | None:
        stmt = (
            select(ArticleModel)
            .where(
                ArticleModel.id == article_id,
                ArticleModel.tenant_id == tenant_id,
                ArticleModel.deleted_at.is_(None)
            )
        )
        model = self.session.scalar(stmt)
        if model is None:
            return None

        return self._to_domain(model)

    def get_by_sku(
        self,
        tenant_id: UUID,
        sku: str
    ) -> Article | None:
        stmt = (
            select(ArticleModel)
            .where(
                func.lower(ArticleModel.sku) == sku.strip().lower(),
                ArticleModel.tenant_id == tenant_id,
                ArticleModel.deleted_at.is_(None)
            )
        )
        model = self.session.scalar(stmt)
        if model is None:
            return None

        return self._to_domain(model)

    def list_articles(
        self,
        tenant_id: UUID
    ) -> list[Article]:
        stmt = (
            select(ArticleModel)
            .where(
                ArticleModel.tenant_id == tenant_id,
                ArticleModel.deleted_at.is_(None)
            )
        )

        models = self.session.scalars(stmt).all()

        return [self._to_domain(model) for model in models]

    def search(
        self,
        tenant_id: UUID,
        query: str
    ) -> list[Article]:
        query = query.strip().lower()
        
        stmt = (
            select(ArticleModel)
            .where(
                ArticleModel.tenant_id == tenant_id,
                ArticleModel.deleted_at.is_(None),
                or_(
                    func.lower(ArticleModel.name).contains(
                        query, autoescape=True
                    ),
                    func.lower(ArticleModel.sku).contains(
                        query, autoescape=True
                    )
                )
            )
        )

        models = self.session.scalars(stmt).all()
        
        return [self._to_domain(model) for model in models]

    def has_active_articles_in_category(
        self,
        tenant_id: UUID,
        category_id: UUID
    ) -> bool:
        stmt = (
            select(ArticleModel)
            .where(
                ArticleModel.tenant_id==tenant_id,
                ArticleModel.category_id==category_id,
                ArticleModel.deleted_at.is_(None)
            )
            .limit(1)
        )
        model = self.session.scalar(stmt)
        return model is not None