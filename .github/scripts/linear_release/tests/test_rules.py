from linear_release.model import ReleaseRef
from linear_release.rules import build_plan

from .factories import CFG, brief, child, ids, moves, note, ticket


def test_immediate_story_goes_to_astra_and_waits_at_deployed():
    """Given an immediate top-level story ready for deployment,
    When the plan is built,
    Then it is in the Astra release and stops at Deployed until a person releases it."""
    plan = build_plan([ticket("ENG-1", "immediate", "story")], {}, CFG)
    assert ids(plan.releases["astra"]) == ["ENG-1"]
    assert moves(plan) == {"ENG-1": "Deployed"}


def test_released_ticket_goes_to_done_when_its_release_is_already_released():
    """Given this deploy's Astra release was already moved to Released by a person,
    When a re-run adds a newly qualifying story,
    Then the story goes straight to Done, since no later release event will move it."""
    plan = build_plan(
        [ticket("ENG-1", "immediate", "story")], {}, CFG, completed_audiences=frozenset({"astra"})
    )
    assert ids(plan.releases["astra"]) == ["ENG-1"]
    assert moves(plan) == {"ENG-1": "Done"}


def test_internal_ticket_of_any_type_goes_to_internal():
    """Given an immediate internal ticket typed as a task,
    When the plan is built,
    Then it is in the Internal release and no Astra release exists."""
    plan = build_plan([ticket("ENG-2", "immediate", "internal", "task")], {}, CFG)
    assert ids(plan.releases["internal"]) == ["ENG-2"]
    assert "astra" not in plan.releases


def test_both_audiences_from_one_deploy():
    """Given a client-facing bug and an internal ticket in one deploy,
    When the plan is built,
    Then both an Astra and an Internal release are planned."""
    plan = build_plan(
        [ticket("ENG-1", "immediate", "bug"), ticket("ENG-2", "immediate", "internal")], {}, CFG
    )
    assert set(plan.releases) == {"astra", "internal"}


def test_gated_is_deployed_and_not_released():
    """Given a gated story,
    When the plan is built,
    Then it moves to Deployed and waits for its gate outside any release."""
    plan = build_plan([ticket("ENG-3", "gated", "story")], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {"ENG-3": "Deployed"}


def test_immediate_task_is_done_but_not_released():
    """Given an immediate ticket deliberately typed as a task,
    When the plan is built,
    Then it is finished and left out of the release with a plain note."""
    plan = build_plan([ticket("ENG-4", "immediate", "task")], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {"ENG-4": "Done"}
    assert brief(note(plan, "ENG-4")) == ("not a story or bug", False)


def test_immediate_ticket_without_a_type_label_is_flagged():
    """Given an immediate top-level ticket with no type label at all,
    When the plan is built,
    Then it is finished but flagged, because it may be a story nobody labeled."""
    plan = build_plan([ticket("ENG-12", "immediate", "payments-core")], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {"ENG-12": "Done"}
    assert brief(note(plan, "ENG-12")) == ("no type label", True)


def test_bug_without_release_method_is_deployed_and_flagged():
    """Given a bug with no Release Method label,
    When the plan is built,
    Then it stops at Deployed and is flagged for attention."""
    plan = build_plan([ticket("ENG-5", "bug")], {}, CFG)
    assert moves(plan) == {"ENG-5": "Deployed"}
    assert brief(note(plan, "ENG-5")) == ("no Release Method label", True)


def test_unlabeled_top_level_ticket_is_deployed_and_flagged():
    """Given a top-level ticket with neither a type nor a Release Method label,
    When the plan is built,
    Then it stops at Deployed and is flagged, since nothing says whether it is gated."""
    plan = build_plan([ticket("ENG-6", "dual-sponsor")], {}, CFG)
    assert moves(plan) == {"ENG-6": "Deployed"}
    assert plan.releases == {}
    assert brief(note(plan, "ENG-6")) == ("no type or Release Method label", True)


def test_unlabeled_sub_issue_is_done_without_a_flag():
    """Given a sub-issue with no labels, which is how implementation pieces are usually filed,
    When the plan is built,
    Then it is finished and noted only as a sub-issue."""
    parent = ticket("ENG-90", "immediate", "story", children=(child("ENG-91", "Ready for Deployment"),
                                                              child("ENG-92", "Todo", "unstarted")))
    plan = build_plan([ticket("ENG-91", parent="ENG-90")], {"ENG-90": parent}, CFG)
    assert moves(plan) == {"ENG-91": "Done"}
    assert brief(note(plan, "ENG-91")) == ("sub-issue of ENG-90", False)


def test_advance_notice_is_deployed_flagged_and_not_released():
    """Given an immediate story that requires advance notice,
    When the plan is built,
    Then it is left to its planned release, at Deployed, and flagged."""
    plan = build_plan(
        [ticket("ENG-7", "immediate", "story", "advance-notice-required")], {}, CFG
    )
    assert plan.releases == {}
    assert moves(plan) == {"ENG-7": "Deployed"}
    assert note(plan, "ENG-7").attention


def test_unfinished_ticket_is_left_out_without_a_flag():
    """Given a shipped story still In Review, as when one of its several pull requests is still open,
    When the plan is built,
    Then it is not released, its status is untouched, and nobody is asked to fix it."""
    plan = build_plan([ticket("ENG-8", "immediate", "story", state="In Review")], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {}
    assert brief(note(plan, "ENG-8")) == ("In Review, not finished", False)


def test_unfinished_ticket_is_quiet_even_without_labels():
    """Given a shipped ticket still in Backlog with no type or Release Method label,
    When the plan is built,
    Then it is left out without a flag, since its labels matter only once its work is finished."""
    plan = build_plan([ticket("ENG-13", "security", state="Backlog", state_type="backlog")], {}, CFG)
    assert moves(plan) == {}
    assert brief(note(plan, "ENG-13")) == ("Backlog, not finished", False)


def test_canceled_ticket_with_shipped_work_is_flagged():
    """Given a canceled story whose own commit shipped,
    When the plan is built,
    Then it is neither released nor moved, and is flagged so someone reopens it or reverts the work."""
    plan = build_plan([ticket("ENG-14", "immediate", "story", state="Canceled", state_type="canceled")], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {}
    assert brief(note(plan, "ENG-14")) == ("Canceled, so not released", True)


def test_attention_notes_carry_a_hint_and_the_ticket_uuid():
    """Given a flagged ticket,
    When the plan is built,
    Then its note says what to do and identifies the ticket for a comment."""
    plan = build_plan([ticket("ENG-5", "bug")], {}, CFG)
    flagged = note(plan, "ENG-5")
    assert "`immediate` or `gated`" in flagged.hint
    assert flagged.uuid == "uuid-ENG-5"


def test_done_ticket_not_yet_released_is_released_without_a_move():
    """Given an immediate story someone already moved to Done,
    When the plan is built,
    Then it is released and its status is left as it is."""
    plan = build_plan(
        [ticket("ENG-9", "immediate", "story", state="Done", state_type="completed")], {}, CFG
    )
    assert ids(plan.releases["astra"]) == ["ENG-9"]
    assert moves(plan) == {}


def test_ticket_in_another_completed_release_is_skipped():
    """Given a ticket already in an earlier completed release, as after a hotfix forward-port,
    When the plan is built,
    Then it is neither released again nor moved."""
    t = ticket(
        "ENG-10", "immediate", "bug", state="Done",
        completed_releases=(ReleaseRef("r1", "Astra 2026.11.12"),),
    )
    plan = build_plan([t], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {}
    assert note(plan, "ENG-10").reason == "already in Astra 2026.11.12"


def test_own_release_does_not_count_as_already_released():
    """Given a ticket already in this run's own release from an earlier attempt,
    When the plan is built for a re-run,
    Then the ticket stays in that release."""
    t = ticket(
        "ENG-11", "immediate", "bug", state="Done",
        completed_releases=(ReleaseRef("own", "Astra 2026.11.13"),),
    )
    plan = build_plan([t], {}, CFG, own_release_ids=frozenset({"own"}))
    assert ids(plan.releases["astra"]) == ["ENG-11"]


def test_sub_issue_is_done_not_released_and_parent_with_open_child_stays_out():
    """Given a shipped sub-issue whose parent still has another open sub-issue,
    When the plan is built,
    Then the sub-issue is finished, and neither it nor the parent is released."""
    parent = ticket(
        "ENG-20", "immediate", "story", state="In Progress",
        children=(child("ENG-21", "Ready for Deployment"), child("ENG-22", "Todo", "unstarted")),
    )
    plan = build_plan([ticket("ENG-21", "immediate", parent="ENG-20")], {"ENG-20": parent}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {"ENG-21": "Done"}
    assert note(plan, "ENG-21").reason == "sub-issue of ENG-20"
    assert note(plan, "ENG-20").reason == "still has open sub-issues: ENG-22"


def test_last_sub_issue_releases_its_parent():
    """Given the last open sub-issue of an immediate story ships,
    When the plan is built,
    Then the parent story is released and waits at Deployed while the sub-issue is Done."""
    parent = ticket(
        "ENG-30", "immediate", "story",
        children=(child("ENG-31", "Ready for Deployment"), child("ENG-32", "Done", "completed")),
    )
    plan = build_plan([ticket("ENG-31", "immediate", parent="ENG-30")], {"ENG-30": parent}, CFG)
    assert ids(plan.releases["astra"]) == ["ENG-30"]
    assert moves(plan) == {"ENG-31": "Done", "ENG-30": "Deployed"}


def test_unfinished_parent_is_left_out_when_its_last_sub_issue_ships():
    """Given a story still In Review with no Release Method, whose last open sub-issue ships,
    When the plan is built,
    Then the story is not released, not moved, and not flagged, since its own status says it is unfinished."""
    parent = ticket(
        "ENG-35", "story", state="In Review",
        children=(child("ENG-36", "Ready for Deployment"), child("ENG-37", "Done", "completed")),
    )
    plan = build_plan([ticket("ENG-36", parent="ENG-35")], {"ENG-35": parent}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {"ENG-36": "Done"}
    assert brief(note(plan, "ENG-35")) == ("In Review, not finished", False)


def test_closed_parent_is_never_flagged():
    """Given a parent someone already moved to Done with no type or Release Method label,
    When its last open sub-issue ships,
    Then it is left out without a flag, since a person already closed it."""
    parent = ticket(
        "ENG-38", "dual-sponsor", state="Done", state_type="completed",
        children=(child("ENG-39", "Ready for Deployment"),),
    )
    plan = build_plan([ticket("ENG-39", "immediate", parent="ENG-38")], {"ENG-38": parent}, CFG)
    assert plan.releases == {}
    assert "ENG-38" not in moves(plan)
    assert brief(note(plan, "ENG-38")) == ("no type or Release Method label", False)


def test_gated_parent_is_not_released_when_complete():
    """Given the last sub-issue of a gated story ships,
    When the plan is built,
    Then the parent waits for its gate and its status is untouched."""
    parent = ticket(
        "ENG-40", "gated", "story",
        children=(child("ENG-41", "Ready for Deployment"),),
    )
    plan = build_plan([ticket("ENG-41", parent="ENG-40")], {"ENG-40": parent}, CFG)
    assert plan.releases == {}
    assert "ENG-40" not in moves(plan)
    assert note(plan, "ENG-40").reason == "gated"


def test_shipped_ticket_with_open_sub_issues_stops_at_deployed():
    """Given an immediate story shipped directly while one of its sub-issues is open,
    When the plan is built,
    Then it is not released, stops at Deployed, and nobody is asked to fix it."""
    t = ticket(
        "ENG-50", "immediate", "story",
        children=(child("ENG-51", "In Progress"),),
    )
    plan = build_plan([t], {}, CFG)
    assert plan.releases == {}
    assert moves(plan) == {"ENG-50": "Deployed"}
    assert brief(note(plan, "ENG-50")) == ("still has open sub-issues: ENG-51", False)


def test_open_sub_issues_hide_missing_labels():
    """Given a story with no Release Method shipped directly while one of its sub-issues is open,
    When the plan is built,
    Then it stops at Deployed and is not flagged yet, since it is unfinished."""
    t = ticket("ENG-52", "story", children=(child("ENG-53", "In Progress"),))
    plan = build_plan([t], {}, CFG)
    assert moves(plan) == {"ENG-52": "Deployed"}
    assert brief(note(plan, "ENG-52")) == ("still has open sub-issues: ENG-53", False)


def test_parent_and_its_last_child_shipped_together_releases_the_parent():
    """Given a story and its only open sub-issue both ship in one deploy,
    When the plan is built,
    Then the sub-issue's move counts and the story is released."""
    parent = ticket(
        "ENG-60", "immediate", "story",
        children=(child("ENG-61", "Ready for Deployment"),),
    )
    sub = ticket("ENG-61", "immediate", parent="ENG-60")
    plan = build_plan([sub, parent], {"ENG-60": parent}, CFG)
    assert ids(plan.releases["astra"]) == ["ENG-60"]
    assert moves(plan) == {"ENG-60": "Deployed", "ENG-61": "Done"}


def test_releases_and_moves_are_ordered_by_ticket_number():
    """Given tickets found out of numeric order,
    When the plan is built,
    Then release lists and moves follow ticket number."""
    plan = build_plan(
        [ticket("ENG-100", "immediate", "bug"), ticket("ENG-9", "immediate", "bug")], {}, CFG
    )
    assert ids(plan.releases["astra"]) == ["ENG-9", "ENG-100"]
    assert [m.ticket.identifier for m in plan.moves] == ["ENG-9", "ENG-100"]


def test_canceled_parent_is_not_released_when_its_last_sub_issue_ships():
    """Given a canceled story whose last open sub-issue ships,
    When the plan is built,
    Then the story is neither released nor moved, and is flagged."""
    parent = ticket(
        "ENG-70", "immediate", "story", state="Canceled", state_type="canceled",
        children=(child("ENG-71", "Ready for Deployment"),),
    )
    plan = build_plan([ticket("ENG-71", "immediate", parent="ENG-70")], {"ENG-70": parent}, CFG)
    assert plan.releases == {}
    assert "ENG-70" not in moves(plan)
    assert brief(note(plan, "ENG-70")) == ("Canceled, so not released", True)
