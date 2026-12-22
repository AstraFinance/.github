import pytest

from blocked_by.rules import Blocker, BlockerState, PullReference, decide, parse_blockers

REPOSITORY = "AstraFinance/astra-agents"
LABELED_AT = "2026-12-22T12:00:00Z"
FIRST = PullReference(REPOSITORY, 1)
SECOND = PullReference("AstraFinance/platform-gcp-v2", 2)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("Blocked by #1", [FIRST]),
        ("blocked by: AstraFinance/platform-gcp-v2#2", [SECOND]),
        ("Blocked by platform-gcp-v2#2", [SECOND]),
        ("Blocked by https://github.com/AstraFinance/platform-gcp-v2/pull/2", [SECOND]),
        ("Heads up\r\nBlocked by #1 and platform-gcp-v2#2\r\nThanks #3", [FIRST, SECOND]),
        ("Blocked by #1\nBlocked by #1", [FIRST]),
        ("> Blocked by #1", []),
        ("This was blocked by #1", []),
        ("Blocked by the vendor", []),
    ],
)
def test_parse_blockers(body: str, expected: list[PullReference]) -> None:
    assert parse_blockers([body], REPOSITORY) == expected


def test_label_without_a_blocker_blocks() -> None:
    assert decide([], LABELED_AT).is_blocked


@pytest.mark.parametrize("state", [BlockerState.OPEN, BlockerState.CLOSED, BlockerState.UNREADABLE])
def test_any_unmerged_blocker_blocks(state: BlockerState) -> None:
    merged = Blocker(FIRST, BlockerState.MERGED, "2026-12-22T13:00:00Z")
    verdict = decide([merged, Blocker(SECOND, state)], LABELED_AT)
    assert verdict.is_blocked
    assert verdict.description == f"Blocked by platform-gcp-v2#2 ({state})"


def test_blocker_merged_before_the_label_was_added_does_not_unblock() -> None:
    merged = Blocker(FIRST, BlockerState.MERGED, "2026-12-22T11:00:00Z")
    assert decide([merged], LABELED_AT).is_blocked


def test_description_fits_the_github_limit() -> None:
    blockers = [Blocker(PullReference(REPOSITORY, number), BlockerState.OPEN) for number in range(30)]
    assert len(decide(blockers, LABELED_AT).description) == 140
