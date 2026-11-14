"""API tests with FastAPI TestClient, running against the Podman test database."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from agriflow.api.deps import db_session
from agriflow.api.main import create_app


@pytest.fixture()
def client(session: Session):
    def use_test_session():
        yield session

    app = create_app()
    app.dependency_overrides[db_session] = use_test_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_farm_crud(client):
    created = client.post("/farms", json={"name": "Green Valley", "region": "Punjab"})
    assert created.status_code == 201
    farm_id = created.json()["id"]

    assert client.get(f"/farms/{farm_id}").json()["name"] == "Green Valley"
    assert len(client.get("/farms").json()) == 1

    renamed = client.put(f"/farms/{farm_id}", json={"name": "Blue Valley"})
    assert renamed.json()["name"] == "Blue Valley"

    assert client.delete(f"/farms/{farm_id}").status_code == 204
    assert client.get(f"/farms/{farm_id}").status_code == 404


def test_missing_farm_returns_404(client):
    assert client.get(f"/farms/{uuid4()}").status_code == 404


def test_empty_farm_name_is_rejected_with_422(client):
    response = client.post("/farms", json={"name": ""})
    assert response.status_code == 422


def test_unknown_fields_are_rejected(client):
    response = client.post("/farms", json={"name": "Farm", "owner_password": "x"})
    assert response.status_code == 422


def test_field_under_missing_farm_returns_422(client):
    response = client.post(f"/farms/{uuid4()}/fields", json={"name": "Plot", "area_ha": 2})
    assert response.status_code == 422


def test_field_with_zero_area_is_rejected(client):
    farm = client.post("/farms", json={"name": "Farm"}).json()
    response = client.post(f"/farms/{farm['id']}/fields", json={"name": "Plot", "area_ha": 0})
    assert response.status_code == 422


def test_crop_lifecycle_and_harvest_rule(client):
    farm = client.post("/farms", json={"name": "Farm"}).json()
    field = client.post(
        f"/farms/{farm['id']}/fields", json={"name": "Plot", "area_ha": 5.0}
    ).json()

    bad = client.post(
        f"/fields/{field['id']}/crops",
        json={"name": "Wheat", "sown_on": "2026-05-01", "harvested_on": "2026-04-01"},
    )
    assert bad.status_code == 422

    good = client.post(
        f"/fields/{field['id']}/crops",
        json={"name": "Wheat", "variety": "HD-2967", "sown_on": "2026-11-01"},
    )
    assert good.status_code == 201
    crop_id = good.json()["id"]

    assert len(client.get(f"/fields/{field['id']}/crops").json()) == 1
    assert client.delete(f"/crops/{crop_id}").status_code == 204
    assert client.get(f"/crops/{crop_id}").status_code == 404
