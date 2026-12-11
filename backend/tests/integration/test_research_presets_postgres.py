"""Competing version and replay requests over independent PostgreSQL transactions."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ProcessingRun, User
from app.schemas.research_lab import AllocationRequest
from app.schemas.research_presets import ResearchPresetReplayRequest, ResearchPresetSave
from app.services.research_lab import presets, service
from app.services.research_lab.errors import ResearchAdapterError
from adapters_research.test_research_contracts import dataset_payload
from test_ingestion_postgres import pg_engine


def compete(engine, first, second):
    ready = Barrier(2)

    def invoke(operation):
        with Session(engine) as db:
            ready.wait(timeout=10)
            return operation(db)

    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [pool.submit(invoke, operation) for operation in (first, second)]
        return [task.result(timeout=45) for task in tasks]


def inputs(label):
    dataset = dataset_payload(20)
    dataset["source_label"] = label
    return AllocationRequest.model_validate({"objective": "equal_weight", "dataset": dataset})


@pytest.fixture
def owners(pg_engine):
    with Session(pg_engine) as db:
        for owner in ("mock-researcher", "mock-colleague"):
            db.add(User(id=owner, email=f"{owner}@example.invalid", name="Mock Data researcher"))
        db.commit()
    return "mock-researcher", "mock-colleague"


def test_duplicate_save_and_replay_publish_one_result_and_preserve_owner(pg_engine, owners, monkeypatch):
    owner, other = owners
    with Session(pg_engine) as db:
        source = service.execute(db, owner, "allocation", inputs("Mock Data original"))
    save = ResearchPresetSave(name="Weekly model", run_id=source.run_id, input_sha256=source.manifest.input_sha256,
                              expected_version=0)

    def save_once(db):
        saved = presets.save_preset(db, owner, save)
        return saved.id, saved.version

    first, second = compete(pg_engine, save_once, save_once)
    assert first == second and first[1] == 1
    replay = ResearchPresetReplayRequest(input_sha256=source.manifest.input_sha256, request_key=uuid4())
    installed_version = service.package_version
    monkeypatch.setattr(service, "package_version", lambda name: "mock-replay-version" if name == "pandas" else installed_version(name))

    def replay_once(db):
        try:
            return presets.replay_preset(db, owner, first[0], replay).run_id
        except ResearchAdapterError as error:
            assert error.code == "RESEARCH_REPLAY_IN_PROGRESS" and error.status_code == 409
            return error.processing_run_id

    left, right = compete(pg_engine, replay_once, replay_once)
    assert left == right != source.run_id
    with Session(pg_engine) as db:
        completed = presets.replay_preset(db, owner, first[0], replay)
        assert completed.run_id == left
        assert completed.manifest.input_sha256 == source.manifest.input_sha256
        assert completed.manifest.output_sha256 == source.manifest.output_sha256
        assert completed.replay.source_run_id == source.run_id and completed.replay.output_matches
        assert any(change.before == source.manifest.dependencies["pandas"] and change.after == "mock-replay-version"
                   for change in completed.replay.changes)
        assert db.scalar(select(func.count()).select_from(ProcessingRun)) == 2
        assert service.saved_run(db, owner, source.run_id)["input"] == inputs("Mock Data original").model_dump(mode="json")
        with pytest.raises(ResearchAdapterError) as denied:
            presets.replay_preset(db, other, first[0], replay)
        assert denied.value.status_code == 404
        assert db.scalar(select(func.count()).select_from(ProcessingRun)) == 2


def test_competing_updates_allow_one_successor_version(pg_engine, owners):
    owner, _ = owners
    with Session(pg_engine) as db:
        original, changed_a, changed_b = [
            service.execute(db, owner, "allocation", inputs(f"Mock Data {label}")) for label in ("base", "a", "b")
        ]
        first = presets.save_preset(db, owner, ResearchPresetSave(
            name="Revision race", run_id=original.run_id, input_sha256=original.manifest.input_sha256, expected_version=0,
        ))
        assert first.version == 1

    def save_version(db, run):
        command = ResearchPresetSave(name="Revision race", run_id=run.run_id,
                                     input_sha256=run.manifest.input_sha256, expected_version=1)
        try:
            saved = presets.save_preset(db, owner, command)
        except ResearchAdapterError as error:
            return error.status_code, None
        return 200, saved.version

    outcomes = compete(pg_engine, lambda db: save_version(db, changed_a), lambda db: save_version(db, changed_b))
    assert sorted(outcomes, key=lambda row: row[0]) == [(200, 2), (409, None)]
