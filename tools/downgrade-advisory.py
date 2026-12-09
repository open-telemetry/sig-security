#!/usr/bin/env python3
"""downgrade-advisory.py -- Convert a security advisory into a public bug report

Fetches a repository security advisory by GHSA ID, scrubs reporter
identity and sensitive metadata, and creates a public GitHub issue
with the technical description preserved.

This is a "downgrade" operation: the maintainer decides the report
does not warrant a CVE and instead publishes it as a regular issue.

Prerequisites: (1) gh CLI authenticated with a token that has the repo
scope; (2) Security manager or admin of the source repo, or a
collaborator on the advisory.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import textwrap

DEFAULT_REPO = "open-telemetry/opentelemetry-collector-contrib"

# Matches a GitHub security-advisory URL, capturing "owner/repo" and the GHSA ID.
ADVISORY_URL_RE = re.compile(
    r"github\.com/(?P<repo>[^/\s]+/[^/\s]+)/security/advisories/"
    r"(?P<ghsa>GHSA-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{4})",
    re.IGNORECASE,
)

# An @mention of a GitHub user. The lookbehind keeps it from matching the
# "@" inside an email address.
MENTION_RE = re.compile(r"(?<![\w.+-])@[A-Za-z0-9][A-Za-z0-9-]{0,38}\b")


def names_a_user(text, reporter_login):
    """True if text @mentions anyone or names the reporter's bare handle.

    The handle is matched with or without a leading "@" because reporters
    usually write it bare, as in "Credit: alice".
    """
    if MENTION_RE.search(text):
        return True
    if not reporter_login:
        return False
    return re.search(
        rf"(?<![A-Za-z0-9_-])@?{re.escape(reporter_login)}(?![A-Za-z0-9_-])",
        text,
        flags=re.IGNORECASE,
    ) is not None


def parse_advisory_arg(value):
    """Resolve the positional arg into (repo_or_None, ghsa_id).

    Accepts either a bare GHSA ID or a full advisory URL such as
    https://github.com/<owner>/<repo>/security/advisories/GHSA-xxxx-xxxx-xxxx.
    When a URL is given, the repo it points at is returned so it can override
    the default; for a bare GHSA ID the repo is None.
    """
    m = ADVISORY_URL_RE.search(value)
    if m:
        return m.group("repo"), m.group("ghsa")
    return None, value


def gh_api(endpoint, method="GET", input_data=None):
    """Call the GitHub API via the gh CLI."""
    cmd = ["gh", "api"]
    if method != "GET":
        cmd += ["--method", method]
    cmd.append(endpoint)
    if input_data is not None:
        cmd += ["--input", "-"]
    result = subprocess.run(
        cmd, input=input_data, capture_output=True, text=True
    )
    if result.returncode != 0:
        return None, result.stderr.strip()[:300]
    return json.loads(result.stdout), None


def fetch_advisory(repo, ghsa_id):
    """Fetch a single advisory by GHSA ID."""
    data, err = gh_api(f"/repos/{repo}/security-advisories/{ghsa_id}")
    if err:
        print(f"ERROR: Failed to fetch {ghsa_id} from {repo}: {err}", file=sys.stderr)
        if "Not Found" in err or "404" in err:
            print(
                "HINT: The advisory may live in a different repository. Pass "
                "--repo <owner>/<repo> or the full advisory URL to point at "
                "the repo that owns it.",
                file=sys.stderr,
            )
        sys.exit(1)
    return data


def scrub_description(description, reporter_login):
    """Remove reporter identity and sensitive metadata from description.

    Strips: whole paragraphs that name a GitHub user, plus "Reported by",
    "Discovered by", "Submitted by", "Assisted-by" lines.

    A paragraph is removed entirely rather than having the handle replaced,
    because a handle rarely appears alone: "### Credit: alice (Alice Smith)"
    also carries a real name that appears nowhere in the advisory metadata,
    so redacting only the handle would still publish the name.

    This is deliberately conservative and not exhaustive. A "## Credits"
    heading with handles in later paragraphs loses those paragraphs but may
    keep the heading. Always review the dry-run output before applying.
    """
    # Paragraphs are blank-line separated.
    paragraphs = [
        para
        for para in re.split(r"\n\s*\n", description)
        if not names_a_user(para, reporter_login)
    ]
    lines = "\n\n".join(paragraphs).splitlines()
    scrubbed = []
    for line in lines:
        # Skip lines that attribute the report to someone.
        stripped = line.strip().lower()
        if any(
            stripped.startswith(prefix)
            for prefix in [
                "reported by",
                "reported-by:",
                "discovered by",
                "submitted by",
                "assisted-by:",
                "assisted by",
                "credit:",
                "credits:",
            ]
        ):
            continue

        scrubbed.append(line)

    return "\n".join(scrubbed).strip()


def format_issue_body(adv, scrubbed_desc, author):
    """Build the issue body from the advisory data."""
    parts = []

    # Origin note.
    parts.append(
        f"> Downgraded from security advisory {adv['ghsa_id']}. Identifying "
        f"details have been removed. @{author} reviewed the original issue "
        f"and [determined that a security response is not required](https://github.com/open-telemetry/sig-security/blob/main/security-response.md)."
    )
    parts.append("")

    parts.append("")

    # Main description.
    parts.append(scrubbed_desc)

    return "\n".join(parts)


def create_issue(repo, title, body, labels, dry_run):
    """Create a GitHub issue via gh CLI."""
    cmd = [
        "gh", "issue", "create",
        "--repo", repo,
        "--title", title,
        "--body-file", "-",
    ]
    for label in labels:
        cmd += ["--label", label]

    if dry_run:
        print("Would create issue:")
        print(f"  Repo:   {repo}")
        print(f"  Title:  {title}")
        print(f"  Labels: {', '.join(labels) if labels else '(none)'}")
        print(f"  Body length: {len(body)} chars")
        print()
        print("--- Issue body preview ---")
        print(body)
        print("--- End preview ---")
        return None

    result = subprocess.run(cmd, input=body, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"ERROR: Failed to create issue: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)
    issue_url = result.stdout.strip()
    return issue_url


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "ghsa_id",
        help="GHSA ID (e.g. GHSA-xxxx-xxxx-xxxx) or full advisory URL",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help=f"Source repository; overrides the repo in a URL "
        f"(default: $REPO or {DEFAULT_REPO})",
    )
    parser.add_argument(
        "--target-repo",
        default=None,
        help="Repository to create the issue in (defaults to --repo)",
    )
    parser.add_argument(
        "--title",
        help="Public issue title (defaults to the advisory summary)",
    )
    parser.add_argument(
        "--label",
        action="append",
        default=[],
        help="Labels to add to the issue (can be repeated)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually create the issue (default is dry-run / preview)",
    )
    args = parser.parse_args()
    if args.title is not None:
        args.title = args.title.strip()
        if len(args.title.splitlines()) != 1:
            parser.error("--title must be a non-empty single line")

    # The positional arg may be a bare GHSA ID or a full advisory URL.
    url_repo, ghsa_id = parse_advisory_arg(args.ghsa_id)
    # Precedence for the source repo: explicit --repo > URL > $REPO > default.
    source_repo = (
        args.repo or url_repo or os.environ.get("REPO", DEFAULT_REPO)
    )
    target_repo = args.target_repo or source_repo

    # Fetch the advisory.
    print(f"Fetching {ghsa_id} from {source_repo}...")
    adv = fetch_advisory(source_repo, ghsa_id)

    summary = adv["summary"]
    title = args.title or summary
    reporter = adv.get("author", {}).get("login", "unknown")
    description = adv.get("description", "")
    severity = adv.get("severity") or "unset"
    state = adv["state"]

    print(f"  Summary:  {title[:80]}")
    print(f"  Severity: {severity}")
    print(f"  State:    {state}")
    print(f"  Reporter: [REDACTED]")
    print()

    # Scrub and build the issue.
    scrubbed = scrub_description(description, reporter)
    if args.title is not None:
        # Scanner banners can repeat the advisory summary on its own line.
        scrubbed = "\n".join(
            title if line.strip() == summary else line for line in scrubbed.splitlines()
        )
    author, err = gh_api("/user")
    if err or not author:
        print("ERROR: Could not determine authenticated user.", file=sys.stderr)
        sys.exit(1)
    author_login = author["login"]
    body = format_issue_body(adv, scrubbed, author_login)

    # Create or preview.
    labels = args.label or ["bug"]
    issue_url = create_issue(target_repo, title, body, labels, dry_run=not args.apply)

    if issue_url:
        print(f"\nIssue created: {issue_url}")

        # Close the advisory and append a note linking to the issue.
        close_note = (
            f"{description}\n\n---\n\n"
            f"Reviewed and converted to a public issue: {issue_url}"
        )
        payload = json.dumps({"state": "closed", "description": close_note})
        _, err = gh_api(
            f"/repos/{source_repo}/security-advisories/{ghsa_id}",
            method="PATCH",
            input_data=payload,
        )
        if err:
            print(f"\nWARNING: Failed to close advisory: {err}", file=sys.stderr)
            print(f"Manually close {ghsa_id}.")
        else:
            print(f"Advisory {ghsa_id} closed.")


if __name__ == "__main__":
    main()
