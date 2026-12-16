# Downgrade Advisory Tool

`tools/downgrade-advisory.py` publishes an ordinary bug report after a
maintainer approves the public wording. Tracking links point from the private
advisory to the public issue.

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

## Prepare the public report

In an approved private agent session in this repository, use the
[`downgrade-advisory` skill](../.github/skills/downgrade-advisory/SKILL.md):

```text
/downgrade-advisory https://github.com/OWNER/REPO/security/advisories/GHSA-xxxx-xxxx-xxxx
```

The skill helps the maintainer read the private discussion, identify any
existing public work, and describe the bug accurately for users. OSS Scanner
reports often put the useful details in a comment rather than the advisory
description. To find the scanner's marked technical comment without an
agent, run this command in a private terminal:

```bash
advisory=https://github.com/OWNER/REPO/security/advisories/GHSA-xxxx-xxxx-xxxx
python3 tools/downgrade-advisory.py "$advisory" --preview-scanner-report
```

This prints a private drafting reference, not a public issue preview. If
the tool cannot identify one non-empty report, review the discussion
manually. Review other comments for qualifications before drafting. Write
a separate public title and body that omit private details and reproducers,
then use those for the public preview.

After closure, the skill puts the numbered public issue link on the first
line of the private advisory and posts the issue URL alone as a closing
comment, so maintainers can find it at either end of the discussion. If
using the script without the skill, finish this private handoff yourself.

For other reports, omit `--title` or `--body-file` to use the advisory summary
or a scrubbed description respectively. The fallback removes attribution
lines and paragraphs naming a GitHub user or the reporter. The tool rejects
empty bodies and recognizable advisory identifiers or scanner markers in the
public wording. Always read the entire preview: these checks cannot decide
what is appropriate to disclose.

## Preview and publish

```bash
advisory=https://github.com/OWNER/REPO/security/advisories/GHSA-xxxx-xxxx-xxxx
public=(--title "Use the configured flush interval" --body-file public-issue.txt)
python3 tools/downgrade-advisory.py "$advisory" "${public[@]}"
# After approving this preview, repeat it with the review ID it printed:
python3 tools/downgrade-advisory.py "$advisory" "${public[@]}" --apply REVIEW_ID
```

The preview shows the public repository, labels, title, and complete issue
body. A different destination, wording, label list, or advisory update
requires a fresh preview. If the issue is created but closing the advisory
fails, use the printed issue URL to finish the private link and closure
manually; do not create a second issue.

The positional argument may be a bare GHSA ID or a full advisory URL such as
`https://github.com/<owner>/<repo>/security/advisories/GHSA-xxxx-xxxx-xxxx`. When
a URL is given, the repository it points at is used as the source.

## Flags

| Flag | Description |
| ---- | ----------- |
| `--apply REVIEW_ID` | Publish the approved preview and close the advisory. Omit for a read-only preview. |
| `--preview-scanner-report` | Show the marked scanner comment in a private terminal. Cannot be combined with `--apply`. |
| `--repo OWNER/REPO` | Source repository. Defaults to the `$REPO` environment variable, then to `open-telemetry/opentelemetry-collector-contrib`. |
| `--target-repo OWNER/REPO` | Repository to create the issue in. Defaults to the source repository. |
| `--title TITLE` | Public issue title. Required for scanner reports. Replaces standalone copies of the original summary in a fallback body. |
| `--body-file FILE` | Public issue body, used as supplied. Use `-` for stdin. Required for scanner reports. |
| `--label LABEL` | Label to add to the issue, repeatable. Defaults to `bug`. |
