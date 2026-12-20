"""Detection status, analyst verdicts and the plume's ladder (workstream E, E4; #129).

A detection is born a ``candidate`` and ``predicted``. Its *rung* says how far review has
taken it, its *status* what review decided it is:

    rung      candidate → labelled → confirmed → public
    status    predicted → validated (a plume) | rejected (not a plume)

One analyst's verdict makes it ``labelled`` and sets its status; a second verdict that agrees,
by another analyst (or, on a solo instance, by the same one in a separate step, marked
self-confirmed), makes it ``confirmed``; its status is then the agreeing pair's. Two verdicts
agree when both say "not a plume", or both say "a plume" and their outlines overlap with
IoU(a, b) ≥ τ, τ the kind's ``agreement_iou``. A provider's accepted review labels a
detection but never takes part in confirming it. Drafts never move a detection, so they have no rung of their own.

Only ``validated`` rows reach sources, events and totals (labelled and up), and only
``validated`` rows on a confirmed rung reach the Watchlist's rules
(docs/design/target/core/target-objects.md, "The plume's ladder").
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    PREDICTED = "predicted"
    VALIDATED = "validated"
    REJECTED = "rejected"


class Verdict(StrEnum):
    CONFIRM = "confirm"
    REDRAW = "redraw"
    REJECT = "reject"


class Rung(StrEnum):
    CANDIDATE = "candidate"
    LABELLED = "labelled"
    CONFIRMED = "confirmed"
    PUBLIC = "public"


# the ladder, bottom to top
_LADDER: tuple[Rung, ...] = (Rung.CANDIDATE, Rung.LABELLED, Rung.CONFIRMED, Rung.PUBLIC)


def rungs_from(rung: Rung | str) -> tuple[str, ...]:
    """The rungs at or above ``rung``, as stored values, for a reader that needs at least it.

    >>> rungs_from("confirmed")
    ('confirmed', 'public')
    """
    start = _LADDER.index(Rung(rung))
    return tuple(r.value for r in _LADDER[start:])


def status_after(verdict: Verdict) -> Status:
    """Confirm and redraw validate a detection; reject marks it a false positive."""
    if verdict in (Verdict.CONFIRM, Verdict.REDRAW):
        return Status.VALIDATED
    return Status.REJECTED


# a label by a provider whose review the instance accepts is recorded as "provider:<name>"
PROVIDER_PREFIX = "provider:"


@dataclass(frozen=True)
class LabelView:
    """One standing (not retracted) verdict on a detection, as the ladder reads it."""

    verdict: Verdict
    analyst: str

    @property
    def by_person(self) -> bool:
        """A provider's accepted review labels a detection but is nobody's second opinion."""
        return not self.analyst.startswith(PROVIDER_PREFIX)


def agrees(a: LabelView, b: LabelView, *, iou: float, iou_threshold: float) -> bool:
    """Two verdicts agree: both "not a plume", or both a plume with IoU(G_a, G_b) ≥ τ."""
    a_is_plume = status_after(a.verdict) is Status.VALIDATED
    b_is_plume = status_after(b.verdict) is Status.VALIDATED
    if a_is_plume != b_is_plume:
        return False
    return not a_is_plume or iou >= iou_threshold


def may_give_verdict(labels: Sequence[LabelView], analyst: str, *, solo: bool) -> bool:
    """On a team instance an analyst gives one verdict per detection; on a solo one, more.

    The two-person rule: a second opinion must come from someone else, unless the instance
    has one person, who then confirms in a separate step (docs/design/target/core/target-access.md).
    """
    return solo or all(lab.analyst != analyst for lab in labels)


def confirming_pair(
    labels: Sequence[LabelView],
    ious: Sequence[Sequence[float]],
    *,
    iou_threshold: float,
    solo: bool,
) -> tuple[int, int] | None:
    """The earliest pair of labels (i, j), i < j, that confirms a detection, or ``None``.

    Two labels confirm when both are people's, they agree, and they come from two analysts
    (or the same one on a solo instance, which makes ``j`` self-confirmed). ``ious[i][j]`` is
    IoU(G_i, G_j) of the two labels' outlines, computed where the outlines live. The pair is
    the earliest by its later label, so the first agreement reached is the one that stands.
    """
    for j, later in enumerate(labels):
        for i in range(j):
            earlier = labels[i]
            if not (earlier.by_person and later.by_person):
                continue
            if not solo and earlier.analyst == later.analyst:
                continue
            if agrees(earlier, later, iou=ious[i][j], iou_threshold=iou_threshold):
                return i, j
    return None


def rung_after(
    labels: Sequence[LabelView],
    ious: Sequence[Sequence[float]],
    *,
    iou_threshold: float,
    solo: bool,
) -> Rung:
    """The rung a detection's standing labels put it on, oldest label first.

    No label: candidate. Labels of which no two people's agree: labelled (it waits for a
    second opinion). Two that agree (``confirming_pair``): confirmed. Public is set by the
    kind's publish policy, never by labels.

    >>> a, b = LabelView(Verdict.CONFIRM, "ana"), LabelView(Verdict.REDRAW, "bo")
    >>> rung_after([a, b], [[1.0, 0.7], [0.7, 1.0]], iou_threshold=0.5, solo=False)
    <Rung.CONFIRMED: 'confirmed'>
    >>> rung_after([a, b], [[1.0, 0.3], [0.3, 1.0]], iou_threshold=0.5, solo=False)
    <Rung.LABELLED: 'labelled'>
    """
    if not labels:
        return Rung.CANDIDATE
    if confirming_pair(labels, ious, iou_threshold=iou_threshold, solo=solo) is not None:
        return Rung.CONFIRMED
    return Rung.LABELLED
