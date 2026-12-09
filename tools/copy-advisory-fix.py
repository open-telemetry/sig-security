#!/usr/bin/env python3
"""Preview a private fix or open a public PR with its original commits unchanged."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


DEFAULT_REPO = "open-telemetry/opentelemetry-collector-contrib"
REPO = r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+"
ADVISORY = re.compile(
    rf"(?:https://github\.com/(?P<repo>{REPO})/security/advisories/)?"
    r"(?P<id>GHSA-(?:[a-z0-9]{4}-){2}[a-z0-9]{4})/?", re.I
)
EMPTY_ISSUES = re.compile(rb"^(issues:[ \t]*)\[[ \t]*\](?=[ \t]*(?:#[^\r\n]*)?\r?$)", re.M)


def api(endpoint, payload=None):
    cmd = ["gh", "api", "--hostname", "github.com", endpoint]
    if payload is not None:
        cmd += ["--method", "POST", "--input", "-"]
    result = subprocess.run(
        cmd, input=json.dumps(payload) if payload is not None else None,
        text=True, stdout=subprocess.PIPE, check=True,
    )
    return json.loads(result.stdout)


def git(directory, *args, display=False, raw=False):
    cmd = [
        "git", "--no-pager", "-c", "core.hooksPath=/dev/null",
        "-c", "credential.https://github.com.helper=",
        "-c", "credential.https://github.com.helper=!gh auth git-credential",
    ]
    if args[0] != "clone":
        cmd += [f"--git-dir={directory}"]
    result = subprocess.run(
        [*cmd, *args],
        cwd=directory, stdout=None if display else subprocess.PIPE, check=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if not display:
        return result.stdout if raw else result.stdout.decode().strip()


def url(repo):
    return f"https://github.com/{repo}.git"


def select_pr(fork, number):
    endpoint = f"repos/{fork}/pulls"
    if number is not None:
        return api(f"{endpoint}/{number}")
    pulls = api(f"{endpoint}?state=open&per_page=2")
    if len(pulls) != 1:
        raise ValueError(
            f"Expected one open fix PR. See https://github.com/{fork}/pulls "
            "and specify --pr NUMBER or --source-branch BRANCH."
        )
    return pulls[0]


def record_pr(repo, ghsa_id, pr_url):
    endpoint = f"repos/{repo}/security-advisories/{ghsa_id}/comments"
    link = re.compile(re.escape(pr_url) + r"\b")
    try:
        page = 1
        while True:
            comments = api(f"{endpoint}?per_page=100&page={page}")
            for comment in comments:
                if link.search(comment["body"]):
                    print(f"PR already linked on the advisory: {comment['html_url']}")
                    return
            if len(comments) < 100:
                break
            page += 1
        comment = api(endpoint, {"body": pr_url})
        print(f"PR linked on the advisory: {comment['html_url']}")
    except (OSError, ValueError, subprocess.CalledProcessError):
        number = pr_url.rsplit("/", 1)[-1]
        print(
            f"The public PR exists: {pr_url}. Could not confirm its advisory link.\n"
            f"Retry just the link: python3 tools/copy-advisory-fix.py "
            f"https://github.com/{repo}/security/advisories/{ghsa_id} --record-pr {number}",
            file=sys.stderr,
        )
        raise


def pending_changelogs(directory, public, head):
    diff = git(
        directory, "diff", "--raw", "-z", "--no-abbrev", "--no-renames", "--diff-filter=AM",
        f"{public}...{head}", "--", ":(glob).chloggen/*.yaml", ":(glob).chloggen/*.yml", raw=True,
    )
    # --raw -z pairs each mode/blob record with its unquoted path.
    records = iter(diff.split(b"\0")[:-1])
    entries = {}
    for metadata, name in zip(records, records):
        _, mode, _, blob, _ = metadata.split()
        path = name.decode()
        if mode != b"100644" or Path(path).stem.lower() in {"config", "template"}:
            continue
        contents = git(directory, "cat-file", "blob", blob.decode(), raw=True)
        if EMPTY_ISSUES.search(contents):
            entries[path] = contents
    return entries


def fill_changelogs(pr, head, entries):
    number = pr["number"]
    additions = []
    for path, contents in entries.items():
        updated = EMPTY_ISSUES.sub(rb"\g<1>[" + str(number).encode() + b"]", contents, count=1)
        additions.append({"path": path, "contents": base64.b64encode(updated).decode("ascii")})
    try:
        result = api("graphql", {
            "query": (
                "mutation($input: CreateCommitOnBranchInput!) { "
                "createCommitOnBranch(input: $input) { commit { oid } } }"
            ),
            "variables": {"input": {
                "branch": {
                    "repositoryNameWithOwner": pr["head"]["repo"]["full_name"],
                    "branchName": pr["head"]["ref"],
                },
                "expectedHeadOid": head,
                "message": {"headline": f"Record PR {number} in the changelog"},
                "fileChanges": {"additions": additions},
            }},
        })
        commit = result["data"]["createCommitOnBranch"]["commit"]["oid"]
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        raise ValueError(
            f"The public PR is open: {pr['html_url']}. Check {', '.join(entries)} on its branch; "
            f"if still empty, set issues: [{number}] in a follow-up commit. Do not republish. {error}"
        ) from error
    print(f"Recorded issues: [{number}] in {', '.join(entries)} (commit {commit}).")


def copy_fix(args, upstream, fork, ghsa_id, directory):
    pr = None if args.source_branch else select_pr(fork, args.pr)
    if pr:
        head_repo = (pr["head"]["repo"] or {}).get("full_name", "")
        base_repo = pr["base"]["repo"]["full_name"]
        if head_repo.lower() != fork.lower() or base_repo.lower() not in {
            upstream["full_name"].lower(), fork.lower()
        }:
            raise ValueError("The selected PR does not connect the expected repositories.")
        source_ref = pr["head"]["sha"]
        print(f"Private source: {pr['html_url']} ({pr['head']['ref']})")
    else:
        git(directory, "check-ref-format", f"refs/heads/{args.source_branch}")
        source_ref = f"refs/heads/{args.source_branch}"
        print(f"Private source: {fork}:{args.source_branch}")

    repo = upstream["full_name"]
    base = args.base or (pr["base"]["ref"] if pr else upstream["default_branch"])
    git(directory, "check-ref-format", f"refs/heads/{base}")
    push_repo = args.push_repo or f"{api('user')['login']}/{upstream['name']}"
    kind = "Public draft PR" if args.draft else "Public PR"
    print(f"{kind}: {push_repo}:{args.branch or '(set --branch)'} -> {repo}:{base}")
    print(f"After opening the PR, link it on https://github.com/{repo}/security/advisories/{ghsa_id}")
    print(f"Public title: {args.title or '(set --title)'}")
    if args.body_file == Path("-"):
        body = sys.stdin.read()
    else:
        body = args.body_file.read_text(encoding="utf-8") if args.body_file else ""
    if body:
        print(f"Public body:\n{body}")

    git(
        directory, "clone", "--quiet", "--bare", "--filter=blob:none", "--no-tags",
        "--single-branch", "--branch", base, "--", url(repo), ".",
    )
    public = git(directory, "rev-parse", "--verify", f"refs/heads/{base}^{{commit}}")
    git(directory, "fetch", "--quiet", "--no-tags", url(fork), source_ref)
    head = git(directory, "rev-parse", "FETCH_HEAD")
    commits = f"{public}..{head}"
    if pr:
        comparison = pr["base"]["sha"]
        git(directory, "fetch", "--quiet", "--no-tags", url(base_repo), comparison)
        # Every parent of the published head travels with it, including merge parents.
        selected = set(git(directory, "rev-list", f"{comparison}..{head}").splitlines())
        outgoing = set(git(directory, "rev-list", commits).splitlines())
        if outgoing != selected:
            raise ValueError(
                f"The original head would put a different set of commits in the PR to {repo}:{base} "
                f"({len(outgoing - selected)} outside the selected PR, "
                f"{len(selected - outgoing)} already in the public base). Stopping before publication."
            )

    # Check mergeability locally. Only the original head is eligible for the push.
    try:
        merged_tree = git(directory, "merge-tree", "--write-tree", public, head)
    except subprocess.CalledProcessError as error:
        if error.returncode == 1:
            details = error.stdout.decode(errors="replace").strip()
            raise ValueError(
                f"Fix conflicts with {repo}:{base}. Resolve privately:\n{details}"
            ) from error
        raise
    if merged_tree == git(directory, "rev-parse", f"{public}^{{tree}}"):
        raise ValueError(f"The selected fix makes no change to {repo}:{base}.")
    print(f"Public PR will open at original head: {head}")
    print("Commits to publish, including original identities and messages:", flush=True)
    log = [
        "log", "--reverse", "--topo-order", "--format=raw", "--no-color",
        "--no-notes", "--no-decorate", "--no-ext-diff", "--no-textconv",
    ]
    if args.show_patch:
        log += ["--patch", "--binary", "--diff-merges=first-parent"]
    git(directory, *log, commits, "--", display=True)
    git(
        directory, "diff", "--no-ext-diff", "--no-textconv", "--stat",
        f"{public}...{head}", "--", display=True,
    )
    changelogs = pending_changelogs(directory, public, head)
    if changelogs:
        print("After the PR opens, one follow-up commit will set issues: [<public PR number>] in:")
        for path in changelogs:
            print(f"  {path}")
    publication = [
        "original-commits", repo, ghsa_id, base, public, head, push_repo, args.branch, args.title, body, args.draft,
        sorted(changelogs),
    ]
    review = hashlib.sha256(json.dumps(publication).encode()).hexdigest()
    if not args.apply:
        print(f"\nPreview only. Review ID: {review}")
        print("For help preparing the public title and body, use /copy-advisory-fix in this repository.")
        return
    if args.apply != review:
        raise ValueError("Review ID differs. Preview the original commits and public PR details again.")

    dest = api(f"repos/{push_repo}")
    root = upstream.get("source", upstream)["full_name"]
    if (
        dest["visibility"] != "public" or dest["full_name"].lower() == repo.lower()
        or dest.get("source", {}).get("full_name", "").lower() != root.lower()
        or not dest["permissions"]["push"]
    ):
        raise ValueError(f"{push_repo} must be a writable public fork of {repo}.")
    ref = f"refs/heads/{args.branch}"
    git(directory, "check-ref-format", ref)
    # An empty expected value makes this a create-only push, even in a race.
    git(
        directory, "push", "--no-follow-tags", "--recurse-submodules=no",
        f"--force-with-lease={ref}:", url(dest["full_name"]), f"{head}:{ref}",
    )
    head_label = f"{dest['owner']['login']}:{args.branch}"
    print(f"Branch is public: {dest['full_name']}:{args.branch} at {head}", flush=True)
    try:
        result = api(f"repos/{repo}/pulls", {
            "base": base, "head": head_label, "head_repo": dest["name"],
            "title": args.title, "body": body, "draft": args.draft,
        })
    except (OSError, ValueError, subprocess.CalledProcessError):
        print(
            f"Check https://github.com/{repo}/pulls for the PR. If absent, "
            f"open it from {head_label} into {base}; the branch is already public.",
            file=sys.stderr,
        )
        raise
    if result["head"]["sha"] != head:
        raise ValueError(
            f"{result['html_url']} opened at {result['head']['sha']} instead of {head}. "
            "Inspect the public branch before requesting review."
        )
    print(result["html_url"], flush=True)
    try:
        record_pr(repo, ghsa_id, result["html_url"])
    finally:
        if changelogs:
            fill_changelogs(result, head, changelogs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("advisory", help="GHSA ID or full GitHub advisory URL")
    parser.add_argument("--repo", help=f"upstream for a bare ID (default: $REPO or {DEFAULT_REPO})")
    parser.add_argument("--private-fork", help="known OWNER/REPO; skip advisory API lookup")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--pr", type=int, help="private PR number (default: the only open PR)")
    source.add_argument("--source-branch", help="select every commit on this branch outside the public base")
    parser.add_argument("--base", help="public base branch (default: PR base or upstream default)")
    parser.add_argument("--push-repo", help="existing public fork (default: your fork of the same name)")
    parser.add_argument("--branch", help="new, public-safe branch name in the public fork")
    parser.add_argument("--title", help="public PR title; the original commit messages stay unchanged")
    parser.add_argument("--body-file", type=Path, help="public PR body; - reads stdin (default: empty)")
    parser.add_argument("--draft", action="store_true", help="open a draft PR (the commits are still public)")
    parser.add_argument("--show-patch", action="store_true", help="show each original commit's patch")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", metavar="REVIEW_ID", help="publish the previewed change and link the PR on the advisory")
    action.add_argument(
        "--record-pr", type=int, metavar="NUMBER",
        help="only link an existing public PR from this repository on the advisory (writes immediately)",
    )
    parser.add_argument(
        "--confirm-cla", action="store_true",
        help="attest that the full history is approved for disclosure and every contributor's CLA was checked",
    )
    args = parser.parse_args()
    advisory = ADVISORY.fullmatch(args.advisory)
    if not advisory:
        parser.error("expected a GHSA ID or a https://github.com advisory URL")
    if args.repo and advisory["repo"] and args.repo.lower() != advisory["repo"].lower():
        parser.error("--repo conflicts with the advisory URL")
    repo = advisory["repo"] or args.repo or os.environ.get("REPO") or DEFAULT_REPO
    for name in (repo, args.private_fork, args.push_repo):
        if name is not None and not re.fullmatch(REPO, name):
            parser.error(f"expected OWNER/REPO, got {name!r}")
    if args.apply is not None and not (args.apply and args.confirm_cla and args.branch and args.title):
        parser.error("publication requires --apply REVIEW_ID, --confirm-cla, --branch and --title")
    if args.record_pr is not None and args.record_pr < 1:
        parser.error("--record-pr requires a positive PR number")

    upstream = api(f"repos/{repo}")
    if upstream["visibility"] != "public":
        raise ValueError("The PR base repository must be public.")
    if args.record_pr is not None:
        pr = api(f"repos/{repo}/pulls/{args.record_pr}")
        record_pr(upstream["full_name"], advisory["id"], pr["html_url"])
        return
    fork = args.private_fork
    if not fork:
        advisory_data = api(f"repos/{repo}/security-advisories/{advisory['id']}")
        fork = (advisory_data.get("private_fork") or {}).get("full_name")
        if not fork:
            raise ValueError("No accessible private fork on this advisory. Check the fork and your access.")
    if not api(f"repos/{fork}")["private"]:
        raise ValueError(f"The selected source {fork} is not private.")
    with tempfile.TemporaryDirectory(prefix="copy-advisory-fix-") as directory:
        copy_fix(args, upstream, fork, advisory["id"], directory)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"ERROR: {error}")
