import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Sequence

BLOCKED_BY_LINE = re.compile(r"^[ \t]*blocked by\b(.*)$", re.IGNORECASE | re.MULTILINE)
REFERENCE = re.compile(
    r"https://github\.com/(?P<url_repository>[\w.-]+/[\w.-]+)/pull/(?P<url_number>\d+)"
    r"|(?P<repository>[\w.-]+(?:/[\w.-]+)?)?#(?P<number>\d+)"
)
MAX_DESCRIPTION_LENGTH = 140


@dataclass(frozen=True)
class PullReference:
    repository: str
    number: int

    def __str__(self) -> str:
        return f"{self.repository.split('/')[-1]}#{self.number}"


class BlockerState(StrEnum):
    OPEN = "open"
    CLOSED = "closed without merging"
    MERGED = "merged"
    UNREADABLE = "can't be read"


@dataclass(frozen=True)
class Blocker:
    reference: PullReference
    state: BlockerState
    merged_at: str = ""


@dataclass(frozen=True)
class Verdict:
    is_blocked: bool
    description: str


def parse_blockers(comment_bodies: Sequence[str], repository: str) -> list[PullReference]:
    owner = repository.split("/")[0]
    references: dict[PullReference, None] = {}
    for body in comment_bodies:
        for line in BLOCKED_BY_LINE.findall(body):
            for match in REFERENCE.finditer(line):
                named_repository = match["url_repository"] or match["repository"] or repository
                if "/" not in named_repository:
                    named_repository = f"{owner}/{named_repository}"
                number = int(match["url_number"] or match["number"])
                references[PullReference(named_repository, number)] = None
    return list(references)


def decide(blockers: Sequence[Blocker], labeled_at: str) -> Verdict:
    current = [
        blocker
        for blocker in blockers
        if blocker.state is not BlockerState.MERGED or blocker.merged_at >= labeled_at
    ]
    if not current:
        return Verdict(True, 'Comment "Blocked by #123", or remove the blocked label')
    waiting = [blocker for blocker in current if blocker.state is not BlockerState.MERGED]
    if not waiting:
        return Verdict(False, "Every blocker has merged")
    names = ", ".join(f"{blocker.reference} ({blocker.state})" for blocker in waiting)
    return Verdict(True, f"Blocked by {names}"[:MAX_DESCRIPTION_LENGTH])
