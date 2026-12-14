"""Authentication / ownership regressions for module creation."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from app.models import Module
from forge_tests.support import create_module, files_under, upload_pdf


def test_create_module_records_the_authenticated_user(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
) -> None:
    response = client.post(
        "/api/modules/",
        json={"title": "Ownership test", "description": "created by a specific user"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user_id"] == unique_user_id

    stored = db_session.query(Module).filter(Module.id == body["id"]).one()
    assert stored.user_id == unique_user_id


def test_create_module_ignores_a_spoofed_user_id_payload(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
) -> None:
    # A client-supplied user_id must never win over the X-User-Id identity.
    title = "Spoofed ownership test"
    response = client.post(
        "/api/modules/",
        json={"title": title, "user_id": "spoofed-user"},
        headers=headers,
    )

    # Rejecting unknown fields is also safe; accepting them must not change
    # the persisted owner.
    assert response.status_code in (200, 422), response.text
    if response.status_code == 200:
        assert response.json()["user_id"] == unique_user_id

    stored = db_session.query(Module).filter(Module.title == title).one_or_none()
    if stored is not None:
        assert stored.user_id == unique_user_id


def test_module_access_is_scoped_to_the_owner(client) -> None:
    headers_a = {"X-User-Id": f"owner-a-{uuid4().hex}"}
    headers_b = {"X-User-Id": f"owner-b-{uuid4().hex}"}

    module_a = create_module(client, headers_a, title="Owner A module")
    module_b = create_module(client, headers_b, title="Owner B module")

    list_a = client.get("/api/modules/", headers=headers_a)
    assert list_a.status_code == 200
    assert [module["id"] for module in list_a.json()] == [module_a["id"]]

    list_b = client.get("/api/modules/", headers=headers_b)
    assert list_b.status_code == 200
    assert [module["id"] for module in list_b.json()] == [module_b["id"]]

    assert client.get(f"/api/modules/{module_a['id']}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/modules/{module_a['id']}",
            json={"title": "Stolen"},
            headers=headers_b,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/modules/{module_a['id']}", headers=headers_b).status_code == 404

    # Cross-user failures must not remove or mutate the original module.
    still_there = client.get(f"/api/modules/{module_a['id']}", headers=headers_a)
    assert still_there.status_code == 200
    assert still_there.json()["title"] == module_a["title"]


@pytest.mark.parametrize("header_value", [None, ""])
def test_create_module_requires_a_non_empty_user_header(
    client,
    db_session,
    header_value: str | None,
) -> None:
    title = f"missing-owner-{uuid4().hex}"
    headers = {} if header_value is None else {"X-User-Id": header_value}

    response = client.post("/api/modules/", json={"title": title}, headers=headers)

    assert response.status_code in (400, 422)
    assert db_session.query(Module).filter(Module.title == title).count() == 0


def test_upload_into_another_users_module_is_rejected(
    client,
    upload_root: Path,
) -> None:
    headers_a = {"X-User-Id": f"upload-owner-a-{uuid4().hex}"}
    headers_b = {"X-User-Id": f"upload-owner-b-{uuid4().hex}"}
    module = create_module(client, headers_a, title="Owner A private upload")

    response = upload_pdf(client, headers_b, module["id"])

    assert response.status_code == 404
    assert client.get(f"/api/modules/{module['id']}/documents/", headers=headers_a).json() == []
    assert files_under(upload_root) == []


@pytest.mark.pending
def test_create_module_rejects_whitespace_only_user_header(
    client,
    db_session,
) -> None:
    title = f"whitespace-owner-{uuid4().hex}"

    response = client.post(
        "/api/modules/",
        json={"title": title},
        headers={"X-User-Id": "   "},
    )

    assert response.status_code in (400, 422)
    assert db_session.query(Module).filter(Module.title == title).count() == 0
