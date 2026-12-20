"""The plume's ladder (#129): candidate → labelled → confirmed, drafts and retraction as history."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, func, select, text

from geoapps_db import repo
from geoapps_db.models import Alert, Detection, Draft, Label

NOW = datetime(2026, 10, 1, 12, tzinfo=UTC)
MARKS = {"q_kg_h": 850.0, "q_sigma_kg_h": 210.0, "p": 0.92}


def box(west: float, south: float, east: float, north: float) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [[west, south], [east, south], [east, north], [west, north], [west, south]]
        ],
    }


# the candidate's outline: 0.004° on a side
CANDIDATE = box(-103.502, 31.898, -103.498, 31.902)


def add(session):
    return repo.add_detection(
        session,
        kind="ch4_plume",
        geometry=CANDIDATE,
        marks=MARKS,
        observed_at=NOW - timedelta(hours=6),
        scene_id="tanager-demo-001",
        now=NOW,
    )


def test_a_second_verdict_by_the_same_analyst_is_refused_on_a_team_instance(session):
    det = add(session)
    first = repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    assert (first.status, first.rung) == ("validated", "labelled")
    with pytest.raises(repo.NotReviewable, match="another analyst"):
        repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    assert session.get(Detection, det.id).rung == "labelled"


def test_on_a_solo_instance_the_same_analyst_confirms_and_is_marked_self_confirmed(session):
    det = add(session)
    repo.record_verdict(session, det.id, verdict="confirm", analyst="eman", solo=True)
    second = repo.record_verdict(session, det.id, verdict="confirm", analyst="eman", solo=True)
    assert (second.rung, second.self_confirmed) == ("confirmed", True)
    assert session.get(Label, second.label_id).self_confirmed


def test_another_analyst_confirming_is_not_self_confirmed(session):
    det = add(session)
    repo.record_verdict(session, det.id, verdict="confirm", analyst="eman", solo=True)
    second = repo.record_verdict(session, det.id, verdict="confirm", analyst="ana", solo=True)
    assert (second.rung, second.self_confirmed) == ("confirmed", False)


def test_outlines_under_the_iou_threshold_leave_it_labelled_for_a_second_opinion(session):
    det = add(session)
    repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    # the right half of the candidate: IoU = 0.5 · A / A = 0.5, at τ, so it agrees ...
    half = box(-103.500, 31.898, -103.498, 31.902)
    # ... and a quarter of it: IoU = 0.25 < τ = 0.5, so it does not
    quarter = box(-103.500, 31.900, -103.498, 31.902)
    res = repo.record_verdict(session, det.id, verdict="redraw", analyst="ana", geometry=quarter)
    assert (res.status, res.rung) == ("validated", "labelled")
    assert [f["id"] for f in repo.queue(session, rung="labelled")["features"]] == [det.id]
    assert repo.queue(session)["features"] == []

    res = repo.record_verdict(session, det.id, verdict="redraw", analyst="bo", geometry=half)
    assert res.rung == "confirmed"
    assert repo.queue(session, rung="labelled")["features"] == []


def test_a_plume_and_not_a_plume_disagree_and_two_rejections_confirm(session):
    det = add(session)
    repo.record_verdict(session, det.id, verdict="reject", analyst="eman")
    res = repo.record_verdict(session, det.id, verdict="confirm", analyst="ana")
    assert (res.status, res.rung) == ("rejected", "labelled")
    res = repo.record_verdict(session, det.id, verdict="reject", analyst="bo")
    assert (res.status, res.rung) == ("rejected", "confirmed")


def test_a_dispute_is_settled_by_any_two_analysts_who_agree(session):
    det = add(session)
    repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    repo.record_verdict(session, det.id, verdict="reject", analyst="ana")
    res = repo.record_verdict(session, det.id, verdict="reject", analyst="bo")
    assert (res.status, res.rung) == ("rejected", "confirmed")


def test_a_providers_review_and_one_person_do_not_confirm(session):
    repo.create_watch(session, owner="eman", name="pad", geometry=box(-104, 31, -103, 32))
    det = add(session)
    repo.record_verdict(session, det.id, verdict="confirm", analyst="provider:unep-mars")
    res = repo.record_verdict(session, det.id, verdict="confirm", analyst="ana")
    assert (res.rung, res.alerts_raised) == ("labelled", 0)
    res = repo.record_verdict(session, det.id, verdict="confirm", analyst="bo")
    assert (res.rung, res.alerts_raised) == ("confirmed", 1)


def test_a_label_that_no_longer_confirms_loses_its_self_confirmed_mark(session):
    det = add(session)
    first = repo.record_verdict(session, det.id, verdict="confirm", analyst="eman", solo=True)
    second = repo.record_verdict(session, det.id, verdict="confirm", analyst="eman", solo=True)
    assert second.self_confirmed
    repo.retract_verdict(session, first.label_id, analyst="eman", reason="wrong scene", solo=True)
    assert session.get(Detection, det.id).rung == "labelled"
    assert not session.get(Label, second.label_id).self_confirmed


def test_a_redraw_keeps_both_the_candidates_shape_and_the_analysts(session):
    det = add(session)
    redrawn = box(-103.501, 31.899, -103.499, 31.901)
    res = repo.record_verdict(session, det.id, verdict="redraw", analyst="eman", geometry=redrawn)
    candidate_area = session.scalar(
        select(func.ST_Area(Detection.geom)).where(Detection.id == det.id)
    )
    label_area = session.scalar(select(func.ST_Area(Label.geom)).where(Label.id == res.label_id))
    # 0.004² and 0.002² square degrees
    assert candidate_area == pytest.approx(1.6e-5)
    assert label_area == pytest.approx(4.0e-6)


def test_retracting_closes_the_label_and_steps_the_rung_down(session):
    repo.create_watch(session, owner="eman", name="pad", geometry=box(-104, 31, -103, 32))
    det = add(session)
    first = repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    second = repo.record_verdict(session, det.id, verdict="confirm", analyst="ana")
    assert second.alerts_raised == 1

    rung = repo.retract_verdict(session, second.label_id, analyst="ana", reason="misread the scene")
    assert rung == "labelled"
    closed = session.get(Label, second.label_id)
    assert (closed.retracted_by, closed.retraction_reason) == ("ana", "misread the scene")
    assert closed.retracted_at is not None
    with pytest.raises(repo.NotReviewable):
        repo.retract_verdict(session, second.label_id, analyst="ana", reason="again")

    assert repo.retract_verdict(session, first.label_id, analyst="eman", reason="cloud") == (
        "candidate"
    )
    det = session.get(Detection, det.id)
    assert (det.status, det.rung) == ("predicted", "candidate")
    # history kept: both labels and the alert the confirmation raised are still there
    assert session.scalar(select(func.count(Label.id))) == 2
    assert session.scalar(select(func.count(Alert.id))) == 1
    # with its old labels retracted, the same analyst may label it again
    again = repo.record_verdict(session, det.id, verdict="reject", analyst="ana")
    assert (again.status, again.rung) == ("rejected", "labelled")


def test_drafts_move_nothing_are_private_and_go_with_the_verdict(session):
    det = add(session)
    outline = box(-103.501, 31.899, -103.499, 31.901)
    draft_id = repo.save_draft(session, det.id, analyst="eman", geometry=outline, note="first")
    assert repo.save_draft(session, det.id, analyst="eman", geometry=outline, note="2") == draft_id
    repo.save_draft(session, det.id, analyst="ana", geometry=outline)
    assert repo.draft_for(session, det.id, analyst="eman")["properties"]["note"] == "2"
    assert repo.draft_for(session, det.id, analyst="bo") is None
    assert session.get(Detection, det.id).rung == "candidate"

    repo.record_verdict(session, det.id, verdict="redraw", analyst="eman", geometry=outline)
    assert repo.draft_for(session, det.id, analyst="eman") is None
    assert repo.discard_draft(session, det.id, analyst="ana")
    assert session.scalar(select(func.count(Draft.id))) == 0


def test_the_migration_maps_existing_rows_to_rungs(db_url):
    """A1 with data: rows reviewed before the ladder are labelled, unreviewed ones candidates."""
    from alembic import command

    from geoapps_db.cli import alembic_config

    cfg = alembic_config(db_url)
    command.downgrade(cfg, "0002")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        for status in ("predicted", "validated", "rejected"):
            conn.execute(
                text(
                    "INSERT INTO review.detection (kind, status, observed_at, geom) "
                    "VALUES ('ch4_plume', :s, now(), ST_SetSRID(ST_MakePoint(0, 0), 4326))"
                ),
                {"s": status},
            )
    command.upgrade(cfg, "heads")
    with engine.connect() as conn:
        rows = dict(conn.execute(text("SELECT status, rung FROM review.detection")).all())
    engine.dispose()
    assert rows == {"predicted": "candidate", "validated": "labelled", "rejected": "labelled"}


def test_a_confirmation_raises_alerts_whatever_the_labels_clock_says(session):
    """A verdict whose transaction began before its predecessor's has an earlier created_at
    (now() is the transaction's start); confirming must still raise the watch's alert."""
    repo.create_watch(session, owner="eman", name="pad", geometry=box(-104, 31, -103, 32))
    det = add(session)
    first = repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    session.get(Label, first.label_id).created_at = datetime.now(UTC) + timedelta(hours=1)
    session.flush()
    second = repo.record_verdict(session, det.id, verdict="confirm", analyst="ana")
    assert (second.rung, second.alerts_raised) == ("confirmed", 1)
