from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, Uuid, UniqueConstraint, ForeignKeyConstraint, Index, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass

class CategoryModel(Base):
    __tablename__ = "categories"
    
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True
    )
    tenant_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        Index(
            "uq_categories_active_name",
            "tenant_id",
            func.lower(name),
            unique=True,
            postgresql_where=deleted_at.is_(None)
        ),
    )

    
class ArticleModel(Base):
    __tablename__ = "articles"
    
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True
    )
    tenant_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    sku: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    unit: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    category_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "category_id"],
            ["categories.tenant_id", "categories.id"]
        ),
        Index(
            "uq_articles_active_sku",
            "tenant_id",
            func.lower(sku),
            unique=True,
            postgresql_where=deleted_at.is_(None)
        ),
    )