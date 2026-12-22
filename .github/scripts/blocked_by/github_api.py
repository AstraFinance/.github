import json
import urllib.error
import urllib.request
from typing import TypedDict, cast

from .rules import Blocker, BlockerState, PullReference

API_URL = "https://api.github.com"
PAGE_SIZE = 100


class Label(TypedDict):
    name: str


class Head(TypedDict):
    sha: str


class Pull(TypedDict):
    number: int
    state: str
    merged_at: str | None
    head: Head
    labels: list[Label]


class User(TypedDict):
    type: str


class Comment(TypedDict):
    body: str
    user: User | None


class Event(TypedDict):
    event: str
    created_at: str
    label: Label


class Status(TypedDict):
    context: str
    state: str
    description: str | None


class CombinedStatus(TypedDict):
    statuses: list[Status]


class GitHubClient:
    def __init__(self, repository: str, token: str, blocker_read_token: str) -> None:
        self.repository = repository
        self._token = token
        self._blocker_read_token = blocker_read_token

    def open_pulls(self) -> list[Pull]:
        return cast(list[Pull], self._read_pages("pulls?state=open&"))

    def pull(self, number: int) -> Pull:
        return cast(Pull, self._request("GET", f"{self.repository}/pulls/{number}", self._token))

    def human_comments(self, number: int) -> list[str]:
        comments = cast(list[Comment], self._read_pages(f"issues/{number}/comments?"))
        return [
            comment["body"]
            for comment in comments
            if comment["user"] is None or comment["user"]["type"] != "Bot"
        ]

    def labeled_at(self, number: int, label: str) -> str:
        events = cast(list[Event], self._read_pages(f"issues/{number}/events?"))
        return max(
            (
                event["created_at"]
                for event in events
                if event["event"] == "labeled" and event["label"]["name"] == label
            ),
            default="",
        )

    def blocker(self, reference: PullReference) -> Blocker:
        is_same_repository = reference.repository.lower() == self.repository.lower()
        token = self._token if is_same_repository else self._blocker_read_token
        path = f"{reference.repository}/pulls/{reference.number}"
        try:
            pull = cast(Pull, self._request("GET", path, token))
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 404):
                return Blocker(reference, BlockerState.UNREADABLE)
            raise
        if pull["merged_at"]:
            return Blocker(reference, BlockerState.MERGED, pull["merged_at"])
        state = BlockerState.OPEN if pull["state"] == "open" else BlockerState.CLOSED
        return Blocker(reference, state)

    def status(self, sha: str, context: str) -> tuple[str, str] | None:
        path = f"{self.repository}/commits/{sha}/status?per_page={PAGE_SIZE}"
        combined = cast(CombinedStatus, self._request("GET", path, self._token))
        for status in combined["statuses"]:
            if status["context"] == context:
                return status["state"], status["description"] or ""
        return None

    def set_status(self, sha: str, context: str, state: str, description: str) -> None:
        body = {"context": context, "state": state, "description": description}
        self._request("POST", f"{self.repository}/statuses/{sha}", self._token, body)

    def remove_label(self, number: int, label: str) -> None:
        self._request("DELETE", f"{self.repository}/issues/{number}/labels/{label}", self._token)

    def _read_pages(self, path: str) -> list[object]:
        items: list[object] = []
        page = 1
        while True:
            page_path = f"{self.repository}/{path}per_page={PAGE_SIZE}&page={page}"
            batch = cast(list[object], self._request("GET", page_path, self._token))
            items.extend(batch)
            if len(batch) < PAGE_SIZE:
                return items
            page += 1

    def _request(self, method: str, path: str, token: str, body: dict[str, str] | None = None) -> object:
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode() if body else None
        request = urllib.request.Request(f"{API_URL}/repos/{path}", data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=30) as response:
            return cast(object, json.load(response))
