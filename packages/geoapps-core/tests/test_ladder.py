"""The plume's ladder (#129): rungs from standing labels, the agreement test, the two-person rule."""

from geoapps_core import (
    LabelView,
    Rung,
    Verdict,
    agrees,
    confirming_pair,
    get_kind,
    may_give_verdict,
    rung_after,
    rungs_from,
)

TAU = 0.5
ANA = LabelView(Verdict.CONFIRM, "ana")
REJECT = LabelView(Verdict.REJECT, "ana")


def full(n: int, iou: float) -> list[list[float]]:
    """Every pair of n outlines overlapping with the same IoU."""
    return [[1.0 if i == j else iou for j in range(n)] for i in range(n)]


def test_no_label_is_a_candidate_and_one_is_labelled():
    assert rung_after([], [], iou_threshold=TAU, solo=False) is Rung.CANDIDATE
    assert rung_after([ANA], full(1, 1.0), iou_threshold=TAU, solo=False) is Rung.LABELLED


def test_agreement_is_iou_at_or_above_the_threshold_for_plumes():
    bo = LabelView(Verdict.REDRAW, "bo")
    assert agrees(ANA, bo, iou=0.5, iou_threshold=TAU)
    assert not agrees(ANA, bo, iou=0.49, iou_threshold=TAU)


def test_two_rejections_agree_whatever_their_outlines_and_a_plume_never_agrees_with_one():
    assert agrees(REJECT, LabelView(Verdict.REJECT, "bo"), iou=0.0, iou_threshold=TAU)
    assert not agrees(ANA, LabelView(Verdict.REJECT, "bo"), iou=1.0, iou_threshold=TAU)
    assert not agrees(REJECT, LabelView(Verdict.CONFIRM, "bo"), iou=1.0, iou_threshold=TAU)


def test_a_disagreement_waits_and_any_later_agreeing_pair_confirms():
    labels = [ANA, LabelView(Verdict.REJECT, "bo")]
    assert rung_after(labels, full(2, 1.0), iou_threshold=TAU, solo=False) is Rung.LABELLED
    # a third analyst siding with the second, not the first, settles it too
    labels.append(LabelView(Verdict.REJECT, "cy"))
    assert confirming_pair(labels, full(3, 1.0), iou_threshold=TAU, solo=False) == (1, 2)
    assert rung_after(labels, full(3, 1.0), iou_threshold=TAU, solo=False) is Rung.CONFIRMED


def test_the_same_analyst_confirms_only_on_a_solo_instance():
    labels = [ANA, LabelView(Verdict.CONFIRM, "ana")]
    assert rung_after(labels, full(2, 1.0), iou_threshold=TAU, solo=False) is Rung.LABELLED
    assert rung_after(labels, full(2, 1.0), iou_threshold=TAU, solo=True) is Rung.CONFIRMED
    assert not may_give_verdict([ANA], "ana", solo=False)
    assert may_give_verdict([ANA], "ana", solo=True)
    assert may_give_verdict([ANA], "bo", solo=False)


def test_a_providers_review_is_nobodys_second_opinion():
    provider = LabelView(Verdict.CONFIRM, "provider:unep-mars")
    assert not provider.by_person
    labels = [provider, ANA]
    assert rung_after(labels, full(2, 1.0), iou_threshold=TAU, solo=False) is Rung.LABELLED
    labels.append(LabelView(Verdict.CONFIRM, "bo"))
    assert confirming_pair(labels, full(3, 1.0), iou_threshold=TAU, solo=False) == (1, 2)


def test_readers_ask_for_the_rung_they_need():
    assert rungs_from(Rung.CANDIDATE) == ("candidate", "labelled", "confirmed", "public")
    assert rungs_from("labelled") == ("labelled", "confirmed", "public")
    assert rungs_from(Rung.PUBLIC) == ("public",)


def test_the_agreement_threshold_is_the_kinds_and_defaults_to_carry_over():
    assert get_kind("ch4_plume").agreement_iou == 0.5
