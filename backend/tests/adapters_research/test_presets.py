import copy
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.api.dependencies import get_current_user
from app.main import app
from app.models.processing_run import ProcessingRun
from app.models.research_preset import ResearchPresetRevision
from app.services.research_lab import service
from app.services.research_lab.errors import ResearchAdapterError


API = "/api/research-lab"


@pytest.fixture
def sample_run(client, monkeypatch):
    monkeypatch.setattr(service, "package_version", lambda name: "1.0" if name == "pandas" else None)
    monkeypatch.setattr(service, "run_bounded", lambda *a, **kw: {
        "adapter": "native", "adapter_version": "1", "score": 9, "warnings": [],
    })

    def create(query="software"):
        response = client.post(API + "/peers", json={"query": query})
        assert response.status_code == 200, response.text
        return response.json()["data"]

    return create


def save_body(run, name="Weekly peers", expected=0):
    return {"name": name, "run_id": run["run_id"], "input_sha256": run["manifest"]["input_sha256"],
            "expected_version": expected}


def test_old_export_preserved_and_replay_records_dependency_changes(client, sample_run, monkeypatch):
    base = sample_run()
    source_export = API + f"/runs/{base['run_id']}/export"
    before = client.get(source_export).content
    assert "replay" not in client.get(source_export).json()
    row = client.post(API + "/presets", json=save_body(base)).json()["data"]
    monkeypatch.setattr(service, "package_version", lambda name: "2.0" if name == "numpy" else None)
    monkeypatch.setattr(service, "run_bounded", lambda *a, **kw: {
        "adapter": "native", "adapter_version": "2", "score": 10, "warnings": [],
    })
    url = API + f"/presets/{row['id']}/replay"
    request = {"input_sha256": row["input_sha256"], "request_key": str(uuid4())}
    replay = client.post(url, json=request)
    assert replay.status_code == 200, replay.text
    result = replay.json()["data"]
    assert result["replay"]["changes"] == [
        {"component": "adapter_version", "before": "1", "after": "2"},
        {"component": "dependency.numpy", "before": None, "after": "2.0"},
        {"component": "dependency.pandas", "before": "1.0", "after": None},
    ]
    assert not result["replay"]["output_matches"]
    assert result["replay"]["source_run_id"] == base["run_id"]
    assert result["run_id"] != base["run_id"]
    assert result["manifest"]["input_sha256"] == row["input_sha256"]
    assert client.post(url, json=request).json()["data"] == result
    assert client.get(source_export).content == before
    new_export = client.get(API + f"/runs/{result['run_id']}/export").json()
    assert new_export["input"] == client.get(source_export).json()["input"]
    assert new_export["replay"] == result["replay"]
    assert client.get(API + f"/runs/{result['run_id']}").json()["data"] == result
    fresh = client.post(url, json={**request, "request_key": str(uuid4())}).json()["data"]
    assert fresh["run_id"] != result["run_id"]


def test_name_versions_idempotency_and_owner_scoping(client, sample_run):
    first, second = sample_run("one"), sample_run("two")
    base = save_body(first, "  Weekly   Peers  ")
    one = client.post(API + "/presets", json=base).json()["data"]
    assert one["name"] == "Weekly Peers"
    assert client.post(API + "/presets", json={**base, "name": "WEEKLY Peers"}).json()["data"] == one
    stale = client.post(API + "/presets", json=save_body(second, "Weekly PEERS"))
    assert stale.status_code == 409
    two = client.post(API + "/presets", json=save_body(second, "WEEKLY peers", 1)).json()["data"]
    assert two["version"] == 2 and two["id"] != one["id"] and two["name"] == one["name"]
    assert client.post(API + "/presets", json=base).json()["data"] == one
    assert client.get(API + "/presets", params={"limit": 1}).json()["data"] == [two]
    assert client.get(API + "/presets", params={"before_id": two["id"]}).json()["data"] == [one]
    key = str(uuid4())
    def replay(row):
        return client.post(API + f"/presets/{row['id']}/replay", json={"input_sha256": row["input_sha256"], "request_key": key})
    assert replay(one).json()["data"]["replay"]["output_matches"]
    assert replay(two).status_code == 409
    app.dependency_overrides[get_current_user] = lambda: {"id": "different-owner"}
    assert client.get(API + "/presets").json()["data"] == []
    assert replay(one).status_code == 404
    assert client.post(API + "/presets", json=base).status_code == 404
    assert client.get(API + f"/runs/{first['run_id']}/export").status_code == 404


def test_replay_diffs_reference_snapshot_and_rejects_misbound_origin(client, sample_run, monkeypatch, db_session):
    revision = {"revision": "v1", "sha256": "a" * 64}
    monkeypatch.setattr(service, "run_bounded", lambda *a, **kw: {
        "adapter": "FinanceDatabase_snapshot", "adapter_version": "1", "snapshot": dict(revision),
    })
    original = sample_run()
    row = client.post(API + "/presets", json=save_body(original)).json()["data"]
    revision.update(revision="v2", sha256="b" * 64)
    replay = client.post(API + f"/presets/{row['id']}/replay", json={"input_sha256": row["input_sha256"]}).json()["data"]
    assert replay["replay"]["changes"] == [
        {"component": "snapshot.revision", "before": "v1", "after": "v2"},
        {"component": "snapshot.sha256", "before": "a" * 64, "after": "b" * 64},
    ]
    run = db_session.get(ProcessingRun, replay["run_id"])
    metadata = copy.deepcopy(run.metadata_json)
    metadata["research_result"]["replay"]["source_run_id"] = 999
    run.metadata_json = metadata
    db_session.commit()
    invalid = client.get(API + f"/runs/{replay['run_id']}/export")
    assert invalid.status_code == 409
    assert invalid.json()["errors"][0]["code"] == "RESEARCH_RUN_INVALID"


def test_replay_validates_hash_and_full_receipt_before_creating_a_run(client, sample_run, db_session):
    base = sample_run()
    wrong = "0" * 64
    assert client.post(API + "/presets", json={**save_body(base), "input_sha256": wrong}).status_code == 409
    row = client.post(API + "/presets", json=save_body(base)).json()["data"]
    url = API + f"/presets/{row['id']}/replay"
    assert client.post(url, json={"input_sha256": wrong}).status_code == 409
    run = db_session.get(ProcessingRun, base["run_id"])
    metadata = copy.deepcopy(run.metadata_json)
    metadata["research_result"]["manifest"]["dependencies"] = {"pandas": "changed"}
    run.metadata_json = metadata
    db_session.commit()
    blocked = client.post(url, json={"input_sha256": row["input_sha256"]})
    assert blocked.status_code == 409
    assert blocked.json()["errors"][0]["code"] == "RESEARCH_PRESET_SOURCE_CHANGED"
    assert db_session.scalar(select(func.count()).select_from(ProcessingRun)) == 1


def test_failed_replay_preserves_original_run_and_request_receipt(client, sample_run, db_session, monkeypatch):
    base = sample_run()
    row = client.post(API + "/presets", json=save_body(base)).json()["data"]
    url = API + f"/presets/{row['id']}/replay"
    request = {"input_sha256": row["input_sha256"], "request_key": str(uuid4())}
    def unavailable(*args, **kwargs):
        raise ResearchAdapterError("PEER_SNAPSHOT_NOT_CONFIGURED", "Snapshot unavailable.", 503)
    monkeypatch.setattr(service, "run_bounded", unavailable)
    first = client.post(url, json=request)
    assert first.status_code == 503
    failed_id = first.json()["errors"][0]["processing_run_id"]
    duplicate = client.post(url, json=request)
    assert duplicate.status_code == 409
    assert duplicate.json()["errors"][0]["processing_run_id"] == failed_id
    assert duplicate.json()["errors"][0]["code"] == "RESEARCH_REPLAY_FAILED"
    assert db_session.get(ProcessingRun, failed_id).metadata_json["preset_origin"]["preset_id"] == row["id"]
    assert db_session.scalar(select(func.count()).select_from(ProcessingRun)) == 2
    assert client.get(API + f"/runs/{base['run_id']}/export").status_code == 200
    interrupted = db_session.get(ProcessingRun, failed_id)
    interrupted.status = "running"
    interrupted.started_at = datetime.now(UTC) - timedelta(hours=1)
    db_session.commit()
    unknown = client.post(url, json=request)
    assert unknown.status_code == 409 and unknown.json()["errors"][0]["code"] == "RESEARCH_REPLAY_OUTCOME_UNKNOWN"
    assert unknown.json()["errors"][0]["processing_run_id"] == failed_id
    assert db_session.scalar(select(func.count()).select_from(ProcessingRun)) == 2


@pytest.mark.parametrize("label", ["api_key=test-value", "https://user:password@sample.invalid/input", "Bearer mock-token"])
def test_credentials_are_rejected_without_echo_or_preset_write(client, sample_run, db_session, label):
    saved = sample_run(label)
    response = client.post(API + "/presets", json=save_body(saved))
    assert response.status_code == 422
    assert label not in response.text
    safe = sample_run()
    response = client.post(API + "/presets", json=save_body(safe, label))
    assert response.status_code == 422 and label not in response.text
    assert db_session.scalar(select(func.count()).select_from(ResearchPresetRevision)) == 0
