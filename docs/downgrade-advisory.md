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
| `--title TITLE` | Public issue title. Defaults to the advisory summary. Also replaces standalone copies of that summary in the public issue body; the advisory title is unchanged. |
| `--label LABEL` | Label to add to the issue, repeatable. Defaults to `bug`. |
