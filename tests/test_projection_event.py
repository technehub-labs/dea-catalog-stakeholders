import hashlib
import json

import pytest

from scripts.prepare_opendeam_projection import EVENT_TYPE, EventError, validate_event

REPOSITORY = "technehub-labs/dea-catalog-stakeholders"
ENTITY_ID = "dea:entity-stakeholder"
MODEL = {
    "model": {"version": "0.9.3"},
    "allocation": {
        "entities": [
            {"entity_id": ENTITY_ID, "catalog_repo": "dea-catalog-stakeholders"}
        ]
    },
}


def make_event(repository=REPOSITORY):
    identity = {
        "root_model_version": "0.9.3",
        "root_model_ref": "v0.9.3",
        "root_model_commit_sha": "a" * 40,
        "source_run_id": "12345",
        "target_repository": repository,
        "entity_ids": [ENTITY_ID],
    }
    event_id = hashlib.sha256(
        json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {"action": EVENT_TYPE, "client_payload": {"event_id": event_id, **identity}}


def test_accepts_matching_published_model_event():
    payload = validate_event(
        make_event(), repository=REPOSITORY, model=MODEL, checked_out_sha="a" * 40
    )
    assert payload["root_model_ref"] == "v0.9.3"
    assert payload["entity_ids"] == [ENTITY_ID]


@pytest.mark.parametrize("mutation", [
    lambda event: event.update(action="wrong-event"),
    lambda event: event["client_payload"].update(target_repository="technehub-labs/other"),
    lambda event: event["client_payload"].update(root_model_version="0.9.2"),
    lambda event: event["client_payload"].update(root_model_ref="v0.9.2"),
    lambda event: event["client_payload"].update(root_model_commit_sha="b" * 40),
    lambda event: event["client_payload"].update(entity_ids=["dea:entity-actor"]),
    lambda event: event["client_payload"].update(event_id="0" * 64),
])
def test_rejects_misdirected_or_inconsistent_events(mutation):
    event = make_event()
    mutation(event)
    with pytest.raises(EventError):
        validate_event(event, repository=REPOSITORY, model=MODEL, checked_out_sha="a" * 40)


def test_rejects_same_repository_slug_under_different_owner():
    with pytest.raises(EventError):
        validate_event(
            make_event(),
            repository="another-org/dea-catalog-stakeholders",
            model=MODEL,
            checked_out_sha="a" * 40,
        )


def test_rejects_wrong_entity_set_for_catalogue():
    model = {
        "model": {"version": "0.9.3"},
        "allocation": {"entities": [
            {"entity_id": ENTITY_ID, "catalog_repo": "dea-catalog-stakeholders"},
            {"entity_id": "dea:entity-actor", "catalog_repo": "dea-catalog-actors"},
        ]},
    }
    event = make_event()
    event["client_payload"]["entity_ids"] = ["dea:entity-actor"]
    with pytest.raises(EventError):
        validate_event(event, repository=REPOSITORY, model=model, checked_out_sha="a" * 40)
