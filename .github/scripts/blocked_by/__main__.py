import os

from .github_api import GitHubClient, Pull
from .rules import Verdict, decide, parse_blockers

LABEL = "blocked"
CONTEXT = "blocked-by"


def check_pull(client: GitHubClient, pull: Pull) -> None:
    number = pull["number"]
    has_label = any(label["name"] == LABEL for label in pull["labels"])
    verdict = Verdict(False, "Not blocked")
    if has_label:
        references = parse_blockers(client.human_comments(number), client.repository)
        blockers = [client.blocker(reference) for reference in references]
        verdict = decide(blockers, client.labeled_at(number, LABEL))

    state = "failure" if verdict.is_blocked else "success"
    sha = pull["head"]["sha"]
    if client.status(sha, CONTEXT) != (state, verdict.description):
        client.set_status(sha, CONTEXT, state, verdict.description)
    if has_label and not verdict.is_blocked:
        client.remove_label(number, LABEL)
    print(f"#{number}: {state}: {verdict.description}")


def main() -> None:
    client = GitHubClient(
        os.environ["GITHUB_REPOSITORY"],
        os.environ["GITHUB_TOKEN"],
        os.environ.get("BLOCKER_READ_TOKEN", ""),
    )
    number = os.environ.get("PR_NUMBER")
    pulls = [client.pull(int(number))] if number else client.open_pulls()
    for pull in pulls:
        check_pull(client, pull)


if __name__ == "__main__":
    main()
