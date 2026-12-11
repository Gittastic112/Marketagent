from app.api.dependencies import get_current_user
from app.main import app
from app.models import User
from helpers import response_data


PATH = "/api/research-lists"


def company(client, ticker, name, market="US", mic="XNAS"):
    return response_data(client.post("/companies", json={
        "name": name, "ticker": ticker, "primary_exchange": mic, "market": market,
    }))["id"]


def create(client, name, ids):
    response = client.post(PATH, json={"name": name, "company_ids": ids})
    assert response.status_code == 201
    return response_data(response)


def test_members_use_exact_company_id_order_and_current_name(client):
    a = company(client, "DUAL", "Mock Data first listing")
    b = company(client, "DUAL", "Mock Data second listing", "IN", "XNSE")
    row = create(client, "  Dual listings  ", [b, a])
    assert row["name"] == "Dual listings" and row["version"] == 1 and not row["archived"]
    assert [(m["company_id"], m["position"], m["market"]) for m in row["members"]] == [(b, 1, "IN"), (a, 2, "US")]
    path = f"{PATH}/{row['id']}"
    assert client.delete(f"/companies/{a}").status_code == 409
    response_data(client.patch(f"/companies/{b}", json={"name": "Updated Mock Data name"}))
    assert response_data(client.get(path))["members"][0]["name"] == "Updated Mock Data name"
    update = {"name": "Ordered", "expected_version": 1, "company_ids": [a, b]}
    assert [m["company_id"] for m in response_data(client.put(path, json=update))["members"]] == [a, b]
    assert client.put(path, json=update).status_code == 409
    assert response_data(client.patch(path + "/archive", json={"archived": True, "expected_version": 2}))["version"] == 3
    assert response_data(client.get(PATH))["total"] == 0
    assert response_data(client.get(PATH, params={"archived": True}))["items"][0]["members"][0]["company_id"] == a
    assert client.put(path, json={**update, "expected_version": 3}).status_code == 409
    assert response_data(client.patch(path + "/archive", json={"archived": False, "expected_version": 3}))["version"] == 4
    assert response_data(client.put(path, json={**update, "company_ids": [], "expected_version": 4}))["members"] == []


def test_failed_members_or_conflicting_names_roll_back_atomically(client):
    a = company(client, "MOCK", "Mock Data")
    row = create(client, "Straße", [a])
    path = f"{PATH}/{row['id']}"
    for invalid in ([a, a], [True], [0], [999999], [a] * 501):
        assert client.post(PATH, json={"name": "Available", "company_ids": invalid}).status_code == 422
    assert client.post(PATH, json={"name": "STRASSE", "company_ids": []}).status_code == 409
    assert client.post(PATH, json={"name": "   ", "company_ids": []}).status_code == 422
    create(client, "Available", [])
    for name, ids, status in [("Uncommitted", [99999], 422), ("available", [], 409)]:
        assert client.put(path, json={"name": name, "company_ids": ids, "expected_version": 1}).status_code == status
    assert response_data(client.get(path)) == row
    page = response_data(client.get(PATH, params={"offset": 1, "limit": 1}))
    assert page["total"] == 2 and [row["name"] for row in page["items"]] == ["Available"]


def test_named_lists_require_auth_and_conceal_other_owners(client, db):
    row = create(client, "One", [])
    path = f"{PATH}/{row['id']}"
    db.add(User(id="second-owner", email="other@example.invalid"))
    db.commit()
    app.dependency_overrides[get_current_user] = lambda: {"id": "second-owner"}
    assert response_data(client.get(PATH))["items"] == []
    assert create(client, "One", [])["id"] != row["id"]
    assert client.get(path).status_code == 404
    assert client.put(path, json={"name": "Hijack", "company_ids": [], "expected_version": 1}).status_code == 404
    assert client.patch(path + "/archive", json={"archived": True, "expected_version": 1}).status_code == 404
    app.dependency_overrides.pop(get_current_user)
    assert client.get(PATH).status_code == 401
