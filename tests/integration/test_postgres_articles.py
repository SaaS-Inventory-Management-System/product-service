from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.domain.entities import Article
from app.domain.entities import Category
from app.domain.errors import TenantMismatchError
from app.infrastructure.repositories.postgres import (
    PostgresArticleRepository,
    PostgresCategoryRepository,
)


# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture
def article_repository(db_session):
    return PostgresArticleRepository(db_session)


@pytest.fixture
def category_repository(db_session):
    return PostgresCategoryRepository(db_session)


# =========================================================
# HELPERS
# =========================================================

def make_article(
    tenant_id=None,
    name="Vijak M8",
    sku="VIJ-M8",
    unit="kos",
    category_id=None,
    article_id=None,
):
    return Article(
        id=article_id or uuid4(),
        tenant_id=tenant_id or uuid4(),
        name=name,
        sku=sku,
        unit=unit,
        category_id=category_id,
    )


def make_category(
    tenant_id,
    name="Orodje",
):
    return Category(
        id=uuid4(),
        tenant_id=tenant_id,
        name=name,
    )


# =========================================================
# SAVE
# =========================================================

def test_save_creates_article(article_repository):

    article = make_article()

    article_repository.save(article)

    saved = article_repository.get_by_id(
        article.tenant_id,
        article.id,
    )

    assert saved is not None
    assert saved.id == article.id
    assert saved.tenant_id == article.tenant_id
    assert saved.name == article.name
    assert saved.sku == article.sku
    assert saved.unit == article.unit
    assert saved.category_id is None
    assert saved.deleted_at is None


def test_save_updates_existing_article(article_repository):

    article = make_article()

    article_repository.save(article)

    updated = article.with_updated_details(
        name="Vijak M10",
        sku="VIJ-M10",
        unit="paket",
        category_id=None,
    )

    article_repository.save(updated)

    saved = article_repository.get_by_id(
        article.tenant_id,
        article.id,
    )

    assert saved is not None
    assert saved.name == "Vijak M10"
    assert saved.sku == "VIJ-M10"
    assert saved.unit == "paket"

    articles = article_repository.list_articles(
        article.tenant_id
    )

    assert len(articles) == 1


def test_save_soft_delete(article_repository):

    article = make_article()

    article_repository.save(article)

    deleted = article.mark_deleted()

    article_repository.save(deleted)

    assert article_repository.get_by_id(
        article.tenant_id,
        article.id,
    ) is None


def test_save_rejects_tenant_mismatch(article_repository):

    article = make_article()

    article_repository.save(article)

    other_tenant_article = Article(
        id=article.id,
        tenant_id=uuid4(),
        name="Drug artikel",
        sku="DRUG-001",
        unit="kos",
    )

    with pytest.raises(TenantMismatchError):
        article_repository.save(other_tenant_article)


# =========================================================
# GET BY ID
# =========================================================

def test_get_by_id_returns_none_for_missing_article(
    article_repository,
):

    result = article_repository.get_by_id(
        uuid4(),
        uuid4(),
    )

    assert result is None


def test_get_by_id_respects_tenant_isolation(
    article_repository,
):

    article = make_article()

    article_repository.save(article)

    result = article_repository.get_by_id(
        uuid4(),
        article.id,
    )

    assert result is None


# =========================================================
# GET BY SKU
# =========================================================

def test_get_by_sku_returns_correct_article(
    article_repository,
):

    article = make_article(sku="VIJ-M8")

    article_repository.save(article)

    result = article_repository.get_by_sku(
        article.tenant_id,
        "VIJ-M8",
    )

    assert result is not None
    assert result.id == article.id


def test_get_by_sku_is_case_insensitive(
    article_repository,
):

    article = make_article(sku="VIJ-M8")

    article_repository.save(article)

    result = article_repository.get_by_sku(
        article.tenant_id,
        "vij-m8",
    )

    assert result is not None
    assert result.id == article.id


def test_get_by_sku_respects_tenant_isolation(
    article_repository,
):

    article = make_article()

    article_repository.save(article)

    result = article_repository.get_by_sku(
        uuid4(),
        article.sku,
    )

    assert result is None


def test_get_by_sku_excludes_deleted_articles(
    article_repository,
):

    article = make_article()

    article_repository.save(article)
    article_repository.save(article.mark_deleted())

    result = article_repository.get_by_sku(
        article.tenant_id,
        article.sku,
    )

    assert result is None


# =========================================================
# LIST ARTICLES
# =========================================================

def test_list_articles_returns_only_tenant_articles(
    article_repository,
):

    tenant_a = uuid4()
    tenant_b = uuid4()

    article_a1 = make_article(
        tenant_id=tenant_a,
        sku="A-001",
    )

    article_a2 = make_article(
        tenant_id=tenant_a,
        sku="A-002",
    )

    article_b = make_article(
        tenant_id=tenant_b,
        sku="B-001",
    )

    article_repository.save(article_a1)
    article_repository.save(article_a2)
    article_repository.save(article_b)

    results = article_repository.list_articles(tenant_a)

    assert {article.id for article in results} == {
        article_a1.id,
        article_a2.id,
    }


def test_list_articles_excludes_deleted(
    article_repository,
):

    tenant_id = uuid4()

    active = make_article(
        tenant_id=tenant_id,
        sku="ACTIVE",
    )

    deleted = make_article(
        tenant_id=tenant_id,
        sku="DELETED",
    )

    article_repository.save(active)
    article_repository.save(deleted)

    article_repository.save(deleted.mark_deleted())

    results = article_repository.list_articles(tenant_id)

    assert len(results) == 1
    assert results[0].id == active.id


def test_list_articles_returns_empty_list(
    article_repository,
):

    assert article_repository.list_articles(uuid4()) == []


# =========================================================
# SEARCH
# =========================================================

def test_search_matches_article_name(
    article_repository,
):

    tenant_id = uuid4()

    article_repository.save(
        make_article(
            tenant_id=tenant_id,
            name="Vijak M8",
            sku="SKU-001",
        )
    )

    article_repository.save(
        make_article(
            tenant_id=tenant_id,
            name="Vijak M10",
            sku="SKU-002",
        )
    )

    article_repository.save(
        make_article(
            tenant_id=tenant_id,
            name="Matica M8",
            sku="SKU-003",
        )
    )

    results = article_repository.search(
        tenant_id,
        "vijak",
    )

    assert len(results) == 2

    assert {article.name for article in results} == {
        "Vijak M8",
        "Vijak M10",
    }


def test_search_matches_sku(
    article_repository,
):

    article = make_article(
        name="Vijak M8",
        sku="ABC-123",
    )

    article_repository.save(article)

    results = article_repository.search(
        article.tenant_id,
        "abc",
    )

    assert len(results) == 1
    assert results[0].id == article.id


def test_search_is_case_insensitive(
    article_repository,
):

    article = make_article(
        name="Električni vrtalnik",
        sku="VRT-001",
    )

    article_repository.save(article)

    results = article_repository.search(
        article.tenant_id,
        "ELEKTRIČNI",
    )

    assert len(results) == 1
    assert results[0].id == article.id


def test_search_respects_tenant_isolation(
    article_repository,
):

    article = make_article()

    article_repository.save(article)

    results = article_repository.search(
        uuid4(),
        "vijak",
    )

    assert results == []


def test_search_excludes_deleted(
    article_repository,
):

    article = make_article()

    article_repository.save(article)
    article_repository.save(article.mark_deleted())

    results = article_repository.search(
        article.tenant_id,
        "vijak",
    )

    assert results == []


def test_search_treats_wildcards_as_literals(
    article_repository,
):

    tenant_id = uuid4()

    article_repository.save(
        make_article(
            tenant_id=tenant_id,
            name="Popust 10%",
            sku="POP-001",
        )
    )

    article_repository.save(
        make_article(
            tenant_id=tenant_id,
            name="Vijak M8",
            sku="VIJ-001",
        )
    )

    results = article_repository.search(
        tenant_id,
        "%",
    )

    assert len(results) == 1
    assert results[0].name == "Popust 10%"


# =========================================================
# CATEGORY RELATIONSHIPS
# =========================================================

def test_article_can_be_assigned_to_category(
    article_repository,
    category_repository,
):

    tenant_id = uuid4()

    category = make_category(tenant_id)

    category_repository.save(category)

    article = make_article(
        tenant_id=tenant_id,
        category_id=category.id,
    )

    article_repository.save(article)

    saved = article_repository.get_by_id(
        tenant_id,
        article.id,
    )

    assert saved is not None
    assert saved.category_id == category.id


def test_has_active_articles_in_category(
    article_repository,
    category_repository,
):

    tenant_id = uuid4()

    category = make_category(tenant_id)

    category_repository.save(category)

    article = make_article(
        tenant_id=tenant_id,
        category_id=category.id,
    )

    article_repository.save(article)

    assert article_repository.has_active_articles_in_category(
        tenant_id,
        category.id,
    ) is True


def test_has_active_articles_in_category_excludes_deleted(
    article_repository,
    category_repository,
):

    tenant_id = uuid4()

    category = make_category(tenant_id)

    category_repository.save(category)

    article = make_article(
        tenant_id=tenant_id,
        category_id=category.id,
    )

    article_repository.save(article)
    article_repository.save(article.mark_deleted())

    assert article_repository.has_active_articles_in_category(
        tenant_id,
        category.id,
    ) is False


def test_has_active_articles_in_category_respects_tenant(
    article_repository,
    category_repository,
):

    tenant_id = uuid4()

    category = make_category(tenant_id)

    category_repository.save(category)

    article = make_article(
        tenant_id=tenant_id,
        category_id=category.id,
    )

    article_repository.save(article)

    assert article_repository.has_active_articles_in_category(
        uuid4(),
        category.id,
    ) is False


# =========================================================
# DATABASE CONSTRAINTS
# =========================================================

def test_duplicate_active_sku_is_rejected(
    article_repository,
):

    tenant_id = uuid4()

    first = make_article(
        tenant_id=tenant_id,
        sku="VIJ-001",
    )

    duplicate = make_article(
        tenant_id=tenant_id,
        sku="vij-001",
    )

    article_repository.save(first)

    with pytest.raises(IntegrityError):
        article_repository.save(duplicate)


def test_same_sku_allowed_for_different_tenants(
    article_repository,
):

    first = make_article(sku="VIJ-001")
    second = make_article(sku="VIJ-001")

    article_repository.save(first)
    article_repository.save(second)

    assert article_repository.get_by_id(
        first.tenant_id,
        first.id,
    ) is not None

    assert article_repository.get_by_id(
        second.tenant_id,
        second.id,
    ) is not None


def test_deleted_sku_can_be_reused(
    article_repository,
):

    tenant_id = uuid4()

    original = make_article(
        tenant_id=tenant_id,
        sku="VIJ-001",
    )

    article_repository.save(original)
    article_repository.save(original.mark_deleted())

    replacement = make_article(
        tenant_id=tenant_id,
        sku="VIJ-001",
    )

    article_repository.save(replacement)

    results = article_repository.list_articles(tenant_id)

    assert len(results) == 1
    assert results[0].id == replacement.id


def test_article_cannot_reference_category_of_other_tenant(
    article_repository,
    category_repository,
):

    tenant_a = uuid4()
    tenant_b = uuid4()

    category = make_category(tenant_b)

    category_repository.save(category)

    article = make_article(
        tenant_id=tenant_a,
        category_id=category.id,
    )

    with pytest.raises(IntegrityError):
        article_repository.save(article)


def test_article_cannot_reference_nonexistent_category(
    article_repository,
):

    article = make_article(
        category_id=uuid4(),
    )

    with pytest.raises(IntegrityError):
        article_repository.save(article)