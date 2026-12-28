#!/usr/bin/env python3
"""downgrade-advisory.py -- Convert a security advisory into a public bug report

Preview an ordinary public issue, then publish the reviewed text and link
to the issue from the private advisory. For help drafting from private
comments, use the downgrade-advisory skill in an approved private session.

For OSS Scanner reports, run with just the advisory to read the technical
comment in a private terminal. Supply --title and --body-file to preview
public wording instead.

This is a "downgrade" operation: the maintainer decides the report
does not warrant a CVE and instead publishes it as a regular issue.

Prerequisites: (1) gh CLI authenticated with a token that has the repo
scope; (2) Security manager or admin of the source repo, or a
collaborator on the advisory.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

DEFAULT_REPO = "open-telemetry/opentelemetry-collector-contrib"
SCANNER_LOGIN = "oss-scanner"

# Matches a GitHub security-advisory URL, capturing "owner/repo" and the GHSA ID.
ADVISORY_URL_RE = re.compile(
    r"github\.com/(?P<repo>[^/\s]+/[^/\s]+)/security/advisories/"
    r"(?P<ghsa>GHSA-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{4})",
    re.IGNORECASE,
)

# An @mention of a GitHub user. The lookbehind keeps it from matching the
# "@" inside an email address.
MENTION_RE = re.compile(r"(?<![\w.+-])@[A-Za-z0-9][A-Za-z0-9-]{0,38}\b")
SCANNER_RE = re.compile(r"\b(?:oss[ -]scanner|ANT-\d{4}-[A-Z0-9]{8})\b", re.I)
ADVISORY_METADATA_RE = re.compile(
    r"\b(?:GHSA-|CVE-\d|CWE-\d|CVSS\b)|/security(?:/advisories|-advisories)\b"
    r"|\[(?:critical|high|medium|moderate|low)\]"
    r"|^[ \t#>*_`-]*severity\b[ \t*_`]*(?::|$)", re.I | re.M,
)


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


def fetch_scanner_report(repo, ghsa_id):
    """Find the scanner's marked technical comment for private review."""
    endpoint = f"/repos/{repo}/security-advisories/{ghsa_id}/comments"
    reports = []
    page = 1
    while True:
        comments, err = gh_api(f"{endpoint}?per_page=100&page={page}")
        if err or not isinstance(comments, list):
            sys.exit(
                f"ERROR: Failed to fetch comments for {ghsa_id}: {err or 'invalid response'}"
            )
        for comment in comments:
            login = (comment.get("user") or {}).get("login") or ""
            body = (comment.get("body") or "").lstrip()
            heading, _, report = body.partition("\n")
            if login.lower() == SCANNER_LOGIN and heading.startswith(
                "**Technical details of this report.**"
            ):
                reports.append(report.strip())
        if len(comments) < 100:
            break
        page += 1

    if len(reports) != 1 or not reports[0]:
        sys.exit(
            f"ERROR: Expected exactly one non-empty technical details comment "
            f"from {SCANNER_LOGIN} on {ghsa_id}. Review the advisory manually."
        )
    return reports[0]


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


def create_issue(repo, title, body, labels):
    """Create a GitHub issue via gh CLI."""
    cmd = [
        "gh", "issue", "create",
        "--repo", repo,
        "--title", title,
        "--body-file", "-",
    ]
    for label in labels:
        cmd += ["--label", label]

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
        help="Public issue title (required for public previews of scanner reports)",
    )
    parser.add_argument(
        "--body-file",
        type=argparse.FileType("r", encoding="utf-8"),
        help="Reviewed public issue body; use - for stdin",
    )
    parser.add_argument(
        "--label",
        action="append",
        default=[],
        help="Labels to add to the issue (can be repeated)",
    )
    parser.add_argument(
        "--apply",
        metavar="REVIEW_ID",
        help="Create the issue and close the advisory using the ID from the preview",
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

    if adv["state"] not in {"triage", "draft"}:
        parser.error(f"advisory is {adv['state']}; expected triage or draft")
    summary = adv["summary"]
    description = adv.get("description") or ""
    reporter = (adv.get("author") or {}).get("login", "")
    credits = [c.get("login") for c in adv.get("credits") or []]
    is_scanner_report = (
        any((login or "").lower() == SCANNER_LOGIN for login in [reporter, *credits])
        or SCANNER_RE.search(f"{summary}\n{description}") is not None
    )
    if is_scanner_report and (args.title is None or args.body_file is None):
        if (
            args.title is not None or args.body_file is not None
            or args.target_repo is not None or args.label or args.apply is not None
        ):
            parser.error("scanner report: supply both --title and --body-file for public wording")
        if not sys.stdout.isatty():
            parser.error(
                "scanner report: run in a private terminal to read the comment, "
                "or supply both --title and --body-file for a public preview"
            )
        report = fetch_scanner_report(source_repo, ghsa_id)
        print(
            f"\n--- Private scanner comment; do not publish ---\n{report}\n"
            "--- End private comment ---\n\n"
            "For a public preview, supply a reviewed --title and --body-file."
        )
        return

    title = args.title or summary
    if args.body_file is not None:
        body = args.body_file.read()
    else:
        body = scrub_description(description, reporter)
        if args.title is not None:
            body = "\n".join(
                title if line.strip() == summary else line for line in body.splitlines()
            )
    if not body.strip():
        parser.error("no public issue description remains; supply --body-file")
    labels = args.label or ["bug"]
    public_text = "\n".join([title, body, *labels])
    if (
        ADVISORY_METADATA_RE.search(public_text) or SCANNER_RE.search(public_text)
        or names_a_user(public_text, reporter)
    ):
        parser.error(
            "public wording contains advisory metadata or a user reference; "
            "review the title, body and labels before publishing"
        )

    review = hashlib.sha256(json.dumps([
        source_repo, ghsa_id, adv.get("updated_at"), target_repo, title, body, labels,
    ]).encode()).hexdigest()
    if args.apply is None:
        print(f"Public issue: {target_repo}")
        print(f"Title: {title}")
        print(f"Labels: {', '.join(labels)}")
        print(f"\n--- Public issue body ---\n{body}\n--- End public issue body ---")
        print(f"On apply: create this issue, link it from {ghsa_id}, and close the advisory.")
        print(f"Preview only. Review ID: {review}")
        return
    if args.apply != review:
        parser.error("review ID differs; preview the current wording and destination again")

    issue_url = create_issue(target_repo, title, body, labels)
    if not issue_url:
        sys.exit("ERROR: No issue URL returned; check the target repository before retrying.")
    print(f"\nIssue created: {issue_url}", flush=True)

    close_note = f"{description}\n\n---\n\nReviewed and converted to a public issue: {issue_url}"
    _, err = gh_api(
        f"/repos/{source_repo}/security-advisories/{ghsa_id}",
        method="PATCH",
        input_data=json.dumps({"state": "closed", "description": close_note}),
    )
    if err:
        sys.exit(
            f"ERROR: {issue_url} exists but closing {ghsa_id} failed: {err}\n"
            "Link the existing issue and close the advisory manually; do not publish again."
        )
    print(f"Advisory {ghsa_id} closed.")


if __name__ == "__main__":
    main()
