from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.domain.entities import Category
from app.domain.errors import TenantMismatchError


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------

def make_category(
    tenant_id=None,
    name="Orodje",
    category_id=None,
):
    return Category(
        id=category_id or uuid4(),
        tenant_id=tenant_id or uuid4(),
        name=name,
    )


# ---------------------------------------------------------
# SAVE
# ---------------------------------------------------------

def test_save_creates_category(category_repository):

    category = make_category()

    category_repository.save(category)

    saved = category_repository.get_by_id(
        category.tenant_id,
        category.id,
    )

    assert saved is not None
    assert saved.id == category.id
    assert saved.tenant_id == category.tenant_id
    assert saved.name == category.name
    assert saved.deleted_at is None


def test_save_updates_existing_category(category_repository):

    category = make_category(name="Orodje")

    category_repository.save(category)

    updated = category.with_updated_details(
        name="Električno orodje"
    )

    category_repository.save(updated)

    saved = category_repository.get_by_id(
        category.tenant_id,
        category.id,
    )

    assert saved is not None
    assert saved.name == "Električno orodje"

    categories = category_repository.list_categories(
        category.tenant_id
    )

    assert len(categories) == 1


def test_save_soft_delete(category_repository):

    category = make_category()

    category_repository.save(category)

    deleted = category.mark_deleted()

    category_repository.save(deleted)

    saved = category_repository.get_by_id(
        category.tenant_id,
        category.id,
    )

    assert saved is None


def test_save_rejects_tenant_mismatch(category_repository):

    category = make_category()

    category_repository.save(category)

    other_tenant_category = Category(
        id=category.id,
        tenant_id=uuid4(),
        name="Spremenjena kategorija",
    )

    with pytest.raises(TenantMismatchError):
        category_repository.save(other_tenant_category)


# ---------------------------------------------------------
# GET BY ID
# ---------------------------------------------------------

def test_get_by_id_returns_none_for_missing_category(
    category_repository,
):

    result = category_repository.get_by_id(
        uuid4(),
        uuid4(),
    )

    assert result is None


def test_get_by_id_respects_tenant_isolation(
    category_repository,
):

    category = make_category()

    category_repository.save(category)

    result = category_repository.get_by_id(
        uuid4(),
        category.id,
    )

    assert result is None


# ---------------------------------------------------------
# GET BY NAME
# ---------------------------------------------------------

def test_get_by_name_is_case_insensitive(
    category_repository,
):

    category = make_category(name="Električno orodje")

    category_repository.save(category)

    result = category_repository.get_by_name(
        category.tenant_id,
        "ELEKTRIČNO ORODJE",
    )

    assert result is not None
    assert result.id == category.id


def test_get_by_name_ignores_whitespace(
    category_repository,
):

    category = make_category(name="Orodje")

    category_repository.save(category)

    result = category_repository.get_by_name(
        category.tenant_id,
        "  orodje  ",
    )

    assert result is not None
    assert result.id == category.id


def test_get_by_name_respects_tenant_isolation(
    category_repository,
):

    category = make_category()

    category_repository.save(category)

    result = category_repository.get_by_name(
        uuid4(),
        category.name,
    )

    assert result is None


# ---------------------------------------------------------
# LIST CATEGORIES
# ---------------------------------------------------------

def test_list_categories_returns_only_tenant_categories(
    category_repository,
):

    tenant_a = uuid4()
    tenant_b = uuid4()

    category_a1 = make_category(
        tenant_id=tenant_a,
        name="Orodje",
    )

    category_a2 = make_category(
        tenant_id=tenant_a,
        name="Material",
    )

    category_b = make_category(
        tenant_id=tenant_b,
        name="Rezervni deli",
    )

    category_repository.save(category_a1)
    category_repository.save(category_a2)
    category_repository.save(category_b)

    results = category_repository.list_categories(
        tenant_a
    )

    assert len(results) == 2

    result_ids = {category.id for category in results}

    assert result_ids == {
        category_a1.id,
        category_a2.id,
    }


def test_list_categories_excludes_deleted(
    category_repository,
):

    tenant_id = uuid4()

    active = make_category(
        tenant_id=tenant_id,
        name="Aktivna",
    )

    deleted = make_category(
        tenant_id=tenant_id,
        name="Izbrisana",
    )

    category_repository.save(active)
    category_repository.save(deleted)

    category_repository.save(
        deleted.mark_deleted()
    )

    results = category_repository.list_categories(
        tenant_id
    )

    assert len(results) == 1
    assert results[0].id == active.id


def test_list_categories_returns_empty_list(
    category_repository,
):

    results = category_repository.list_categories(
        uuid4()
    )

    assert results == []


# ---------------------------------------------------------
# SEARCH
# ---------------------------------------------------------

def test_search_matches_partial_name(
    category_repository,
):

    tenant_id = uuid4()

    category_repository.save(
        make_category(
            tenant_id=tenant_id,
            name="Električno orodje",
        )
    )

    category_repository.save(
        make_category(
            tenant_id=tenant_id,
            name="Ročno orodje",
        )
    )

    category_repository.save(
        make_category(
            tenant_id=tenant_id,
            name="Vijaki",
        )
    )

    results = category_repository.search(
        tenant_id,
        "orodje",
    )

    assert len(results) == 2

    assert {category.name for category in results} == {
        "Električno orodje",
        "Ročno orodje",
    }


def test_search_is_case_insensitive(
    category_repository,
):

    category = make_category(
        name="Električno orodje"
    )

    category_repository.save(category)

    results = category_repository.search(
        category.tenant_id,
        "ELEKTRIČNO",
    )

    assert len(results) == 1
    assert results[0].id == category.id


def test_search_excludes_deleted_categories(
    category_repository,
):

    category = make_category(
        name="Električno orodje"
    )

    category_repository.save(category)

    category_repository.save(
        category.mark_deleted()
    )

    results = category_repository.search(
        category.tenant_id,
        "orodje",
    )

    assert results == []


def test_search_respects_tenant_isolation(
    category_repository,
):

    category = make_category(
        name="Električno orodje"
    )

    category_repository.save(category)

    results = category_repository.search(
        uuid4(),
        "orodje",
    )

    assert results == []


def test_search_treats_wildcards_as_literal_characters(
    category_repository,
):

    tenant_id = uuid4()

    category_repository.save(
        make_category(
            tenant_id=tenant_id,
            name="Popust 10%",
        )
    )

    category_repository.save(
        make_category(
            tenant_id=tenant_id,
            name="Material",
        )
    )

    results = category_repository.search(
        tenant_id,
        "%",
    )

    assert len(results) == 1
    assert results[0].name == "Popust 10%"


# ---------------------------------------------------------
# DATABASE CONSTRAINTS
# ---------------------------------------------------------

def test_duplicate_active_category_name_is_rejected(
    category_repository,
):

    tenant_id = uuid4()

    category_a = make_category(
        tenant_id=tenant_id,
        name="Orodje",
    )

    category_b = make_category(
        tenant_id=tenant_id,
        name="ORODJE",
    )

    category_repository.save(category_a)

    with pytest.raises(IntegrityError):
        category_repository.save(category_b)


def test_same_category_name_allowed_for_different_tenants(
    category_repository,
):

    category_a = make_category(
        name="Orodje"
    )

    category_b = make_category(
        name="Orodje"
    )

    category_repository.save(category_a)
    category_repository.save(category_b)

    assert category_repository.get_by_id(
        category_a.tenant_id,
        category_a.id,
    ) is not None

    assert category_repository.get_by_id(
        category_b.tenant_id,
        category_b.id,
    ) is not None


def test_deleted_category_name_can_be_reused(
    category_repository,
):

    tenant_id = uuid4()

    original = make_category(
        tenant_id=tenant_id,
        name="Orodje",
    )

    category_repository.save(original)

    category_repository.save(
        original.mark_deleted()
    )

    replacement = make_category(
        tenant_id=tenant_id,
        name="Orodje",
    )

    category_repository.save(replacement)

    results = category_repository.list_categories(
        tenant_id
    )

    assert len(results) == 1
    assert results[0].id == replacement.id