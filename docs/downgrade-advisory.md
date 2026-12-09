# Downgrade Advisory Tool

`tools/downgrade-advisory.py` converts a GitHub security advisory into a public
bug report. It fetches the advisory by GHSA ID, removes some reporter details,
files a public issue with the title and remaining description, and attempts to
close the original advisory with a link to the issue.

Use it only for reports ready for immediate public disclosure and closure.
For confirmed vulnerabilities in the [public fix
workflow](../security-response.md#public-fixes-for-confirmed-vulnerabilities),
track the fix manually and keep the private report open through release.

## Prerequisites

The tool needs the `gh` CLI authenticated with a token that has the `repo`
scope. The `security_events` scope is not required, since it governs code
scanning and secret scanning rather than repository advisories.

Previewing requires read access to the advisory. Using `--apply` also requires
permission to create issues in the target repository and to [edit and close
the advisory](https://docs.github.com/en/rest/security-advisories/repository-advisories#update-a-repository-security-advisory).

## Usage

```bash
python3 tools/downgrade-advisory.py GHSA-xxxx-xxxx-xxxx            # preview
python3 tools/downgrade-advisory.py GHSA-xxxx-xxxx-xxxx --apply    # create issue
```

The positional argument may be a bare GHSA ID or a full advisory URL such as
`https://github.com/<owner>/<repo>/security/advisories/GHSA-xxxx-xxxx-xxxx`. When
a URL is given, the repository it points at is used as the source.

## Flags

| Flag | Description |
| ---- | ----------- |
| `--apply` | Create the issue and close the advisory. Without it the script prints a dry-run preview. |
| `--repo OWNER/REPO` | Source repository. Defaults to the `$REPO` environment variable, then to `open-telemetry/opentelemetry-collector-contrib`. |
| `--target-repo OWNER/REPO` | Repository to create the issue in. Defaults to the source repository. |
| `--label LABEL` | Label to add to the issue, repeatable. Defaults to `bug`. |

## Emergency: copy a private fix to a public PR

`tools/copy-advisory-fix.py` is for **blocked releasers** when GitHub's
advisory workflow cannot deliver a fix. Use it only after the release and
security maintainers have approved public disclosure at this point in the
release. Unlike downgrading an advisory, this leaves the advisory, its private
fork, and its CVE and release process intact.

The public PR opens at the **original private head commit**. Every original
commit keeps its SHA, parents, authorship, message, and any signature. After
opening the public PR, the tool posts its URL as a comment on the advisory.
The advisory description and state stay unchanged. No advisory link is added
to the public PR.

**The push publishes the full commit history reachable from that head.**
Author and committer emails, co-author trailers, commit messages, and changes
later removed can all be visible, even with a neutral PR title and body.
Review every outgoing commit privately. If any part of that history cannot
be disclosed, stop; redacting it would change the original commit IDs.

### Prepare the PR with an agent

In an approved private Copilot CLI session in this repository, run:

```text
/copy-advisory-fix https://github.com/OWNER/REPO/security/advisories/GHSA-xxxx-xxxx-xxxx
```

The [skill](../.github/skills/copy-advisory-fix/SKILL.md) runs a preview and
helps name the component and behavior being fixed without discussing security
impact. It drafts the title and body where the target allows it. Some projects
require a human-written description: the agent asks for those sections and
uses your words verbatim. You see the proposed public text and destination
before deciding whether to publish. The Python tool itself calls no model.

### Preview

Use Python 3, Git 2.43 or newer, and `gh` authenticated on `github.com` with
read access to the private fork. The tool uses the same `gh` credentials for
Git over HTTPS, works in a temporary bare repository, and leaves your checkout
alone.

```bash
advisory=https://github.com/OWNER/REPO/security/advisories/GHSA-xxxx-xxxx-xxxx
python3 tools/copy-advisory-fix.py "$advisory" --show-patch
```

By default the tool selects the only open PR in the private fork and targets
its base branch upstream. Use `--pr NUMBER` to choose among several PRs. If
the advisory service is unavailable, supply the known private fork directly:

```bash
python3 tools/copy-advisory-fix.py "$advisory" \
  --private-fork OWNER/PRIVATE-FORK --source-branch FIX-BRANCH --show-patch
```

In PR mode, the tool checks that the public PR would contain exactly the
selected private PR's commits. It stops if, for example, the fix depends on
another private branch whose commits would also become public. In branch mode
you select **every commit reachable from that branch outside the public base**,
including merged branches. The base defaults to the upstream default branch;
use `--base BRANCH` for a release branch.

The preview shows the destination, original head SHA, each outgoing commit's
metadata and message, the overall diffstat, any changelog entries to fill
after publication, and a review ID. `--show-patch`
also shows intermediate patches, even for changes absent from the final diff.
Resolve conflicts privately and preview again if needed.

### Publish

**The operator is responsible for checking CLA coverage for every original
contributor**, including co-authors. Record the source head SHA, contributors,
CLA verification, and approval to disclose the commits in the private release
record.
`--confirm-cla` is the operator's attestation; the tool cannot do this check.
If you cannot verify coverage or disclosure approval, stop before pushing.

Use an existing, writable public fork (default: `YOUR-LOGIN/REPO`; override
with `--push-repo OWNER/FORK`). Run a final preview with the exact branch,
title, and body. Use `--body-file -` for stdin, or give a file path. Include
`--draft` if a human must complete the template before requesting review.
Repeat the source and base options from the patch preview:

```bash
pr=(--branch fix-validation --title "Fix input validation" --body-file pr-body.txt)
python3 tools/copy-advisory-fix.py "$advisory" "${pr[@]}"
python3 tools/copy-advisory-fix.py "$advisory" "${pr[@]}" --apply REVIEW_ID --confirm-cla
```

The review ID covers the original head and its history, public base,
destination, title, body, draft status, advisory to comment on, and planned
changelog update.
**The push makes the commits public before the PR opens, even for draft PRs.**
The tool creates a new branch and leaves existing branches alone. If opening
the PR fails after the push, use that public branch to finish opening it.
The public PR goes through the repository's normal review, CLA, and CI checks.

When a changed `.chloggen` entry has the template's empty `issues: []` list,
the tool fills it with the **public PR's own number** after the PR opens, for
example `issues: [12345]`. One new commit updates all entries listed in the
preview. Existing issue numbers and the PR body stay as they are. If someone
has already advanced the branch, inspect its current changelog and finish
any missing entries in a normal follow-up commit; do not re-run publication.

Posting the link requires permission to comment on the original advisory. If
the advisory service is unavailable after the PR opens, the tool reports the
public PR URL and exits with an error. When access is restored, use the public
PR number to retry **only the advisory comment**:

```bash
python3 tools/copy-advisory-fix.py "$advisory" --record-pr NUMBER
```

This command writes immediately. It checks the advisory comments for the URL
before posting, so a retry leaves an existing link alone.
