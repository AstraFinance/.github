from unittest.mock import Mock, create_autospec

import pytest

from blocked_by.__main__ import check_pull
from blocked_by.github_api import GitHubClient, Pull
from blocked_by.rules import Blocker, BlockerState, PullReference

REFERENCE = PullReference("AstraFinance/astra-agents", 1)


def make_pull(*labels: str) -> Pull:
    return {
        "number": 7,
        "state": "open",
        "merged_at": None,
        "head": {"sha": "abc"},
        "labels": [{"name": label} for label in labels],
    }


@pytest.fixture
def client() -> Mock:
    fake = create_autospec(GitHubClient, instance=True)
    fake.repository = REFERENCE.repository
    fake.human_comments.return_value = ["Blocked by #1"]
    fake.labeled_at.return_value = "2026-12-22T12:00:00Z"
    fake.status.return_value = None
    return fake


def test_unlabeled_pull_passes(client: Mock) -> None:
    check_pull(client, make_pull("feature"))
    client.set_status.assert_called_once_with("abc", "blocked-by", "success", "Not blocked")
    client.remove_label.assert_not_called()


def test_open_blocker_fails_and_keeps_the_label(client: Mock) -> None:
    client.blocker.return_value = Blocker(REFERENCE, BlockerState.OPEN)
    check_pull(client, make_pull("blocked"))
    client.set_status.assert_called_once_with(
        "abc", "blocked-by", "failure", "Blocked by astra-agents#1 (open)"
    )
    client.remove_label.assert_not_called()


def test_merged_blocker_passes_and_removes_the_label(client: Mock) -> None:
    client.blocker.return_value = Blocker(REFERENCE, BlockerState.MERGED, "2026-12-22T13:00:00Z")
    check_pull(client, make_pull("blocked"))
    client.set_status.assert_called_once_with(
        "abc", "blocked-by", "success", "Every blocker has merged"
    )
    client.remove_label.assert_called_once_with(7, "blocked")


def test_unchanged_status_is_not_posted_again(client: Mock) -> None:
    client.status.return_value = ("success", "Not blocked")
    check_pull(client, make_pull())
    client.set_status.assert_not_called()
