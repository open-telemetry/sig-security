# Security Response Guidelines

Security vulnerabilities should be handled quickly and sometimes privately. The
primary goal of this process is to reduce the total time users are vulnerable to
publicly known exploits.

The relevant OTel repository maintainers, supported by the Security SIG and
OpenTelemetry Technical Committee (OTel TC), are responsible for responding to
the incident including internal communication and external disclosure.

## Supported Versions

The OTel project provides community support only for the last overall minor
version: bug fixes are released either as part of the next minor version or as
an on-demand patch version. Independent of which version is next, all patch
versions are cumulative, meaning that they represent the state of our `main`
branch at the moment of the release. For instance, if the latest version is
0.10.0, bug fixes are released either as part of 0.11.0 or 0.10.1.

Security fixes are given priority and might be enough to cause a new version to
be released. Each repository is entitled to establish their own complementary
processes. The Security SIG in conjunction with the TC can advise in case
clarifications are required.

## Security model

Repositories may document artifact-specific threat models in `THREAT_MODEL.md`.

If an artifact's `THREAT_MODEL.md` explicitly specifies otherwise, it takes
precedence over this section for that artifact. This section applies wherever
the threat model does not specify otherwise.

When assessing the urgency and importance of a security fix, confidentiality and
integrity are our topmost concerns for all OpenTelemetry software artifacts.

In contrast, we do not consider the default settings of OpenTelemetry software
artifacts to be secure against availability attacks. We highly recommend not
using insecure defaults where feasible. To ensure availability, users must
require authentication for their endpoint communication following the guidance
on the [Security section of our
website](https://opentelemetry.io/docs/security/).

Additionally, the OpenTelemetry project does not consider the following to be
security vulnerabilities:

- a denial of service attack by properly authenticated clients
- availability-related attack to endpoints by properly authenticated clients

These may still be considered bugs, and users can report them as such. When
assessing availability-related impact, maintainers will also take into account
the security policies of other projects (e.g. Prometheus) when assessing
vulnerabilities against components that provide compatibility with those
projects, as well as the level of asymmetry in terms of resource usage leveraged
by the attack.

### Availability assessment

Within the availability scope above, assess impact on the affected OTel
artifact and, for SDKs and instrumentation, the application using it.

- **Software vulnerabilities** let attacker-controlled input degrade or deny
  availability through a design or implementation weakness. Examples include
  crashes caused by faulty input handling, resource leaks, unsafe decompression
  or other asymmetric resource consumption, and bypassed or ineffective
  resource limits.
- **Capacity and deployment issues** occur when telemetry volume or downstream
  failures exceed processing capacity, buffering, or retry budgets without
  exploiting a software weakness. Expected backpressure or telemetry drops
  under these conditions do not, by themselves, establish a vulnerability.

Assess claimed failures of resource limits or tenant isolation against the
artifact's supported use, configuration, and intended protections. Shared
resources, unbounded fields, missing resource limits, linear resource growth
with input size or volume, or missing per-tenant quotas alone do not establish
a vulnerability.

Use the [report requirements](#report-requirements) below to assess the
available evidence and identify gaps.

[MITRE CWE-400](https://cwe.mitre.org/data/definitions/400.html) explains why
resource consumption as an impact must be distinguished from its underlying
weakness.

## Reporting Process - For Vulnerability Reporters

### Report requirements

Assess findings against the [Security model](#security-model). Reports must
include evidence supporting the suspected vulnerability. Provide the following
details to the extent known, and identify any gaps:

1. **Affected component and configuration:** repository, package or artifact,
   affected versions or revisions (including released versions where applicable),
   relevant features, deployment, and required settings.
1. **Attacker capability:** the exact input under attacker control, access and
   privileges required, and any cooperation needed from another party.
1. **Reachable behavior:** the entry point and how that input reaches the
   affected operation. Include relevant code paths, dependency calls, and checks
   where known.
1. **Security consequence:** the missing or ineffective protection and concrete
   confidentiality, integrity, or availability impact. Identify whose data or
   resources are affected and any tenant or privilege boundary crossed.
1. **Evidence and existing protections:** a reproducer or substantiated
   explanation of reachability and impact, supported by code analysis or
   observed behavior. Describe relevant limits and protections and why they
   do not prevent the impact. Include supporting source locations where
   known. State assumptions and unresolved questions.
1. **Severity assessment:** a CVSS v4.0 Base score, `CVSS:4.0` vector, and
   rationale for each Base metric. Follow the [severity guidance](#severity)
   below.

Code references must identify the reviewed revision. Distinguish verified facts
from assumptions.

Do not delay an initial report of a suspected vulnerability while gathering
missing details, especially if it is already public or being actively
exploited. Use the [private reporting methods](#reporting-methods), include the
available evidence, and supplement it during assessment.

Reports without supporting evidence may be closed if the reporter does not
provide it after a request from Maintainers. A closed report may be reopened
if supporting evidence is provided later.

#### Severity

Assess vulnerabilities using only the Base metrics from the [CVSS v4.0
specification](https://www.first.org/cvss/v4.0/specification-document) and
[calculator](https://www.first.org/cvss/calculator/4.0).

For general-purpose libraries, document reasonable worst-case usage
assumptions. A library flaw reachable through network input is not necessarily
a local attack. A required nondefault configuration alone does not justify
`AT:P`. Assess dependencies through their use in OTel rather than copying their
scores.

Define the vulnerable system being scored. An SDK and its host application can
form one vulnerable system; host application impact is not automatically
subsequent-system impact. Distinguish exposure of telemetry from exposure of
credentials or unrelated application data.

### Reporting Methods

In order for the vulnerability reports to reach maintainers as soon as possible,
the preferred way is to use the `Report a vulnerability` button on the
`Security` tab in the respective GitHub repository. It creates a private
communication channel between the reporter and the maintainers.

For reporting security issues against the website, please report them at
<https://github.com/open-telemetry/opentelemetry.io/security/advisories>.

If you are unable to or have strong reasons not to use the GitHub reporting
workflow, please reach out to
[security@opentelemetry.io](mailto:security@opentelemetry.io)
and we will provide instruction on how to report the vulnerability.

Reports should be acknowledged within 3 working days.

**Please avoid reporting any vulnerabilities as a generic public "Issue" in
GitHub.**

Given the public visibility of GitHub issues, reporting a vulnerability as a
GitHub issue would be public disclosure. If this is done accidentally or if you
notice a vulnerability reported this way, please immediately re-report the
vulnerability using "Report a vulnerability" and note the public disclosure as
part of that report. You can ask GitHub to delete the issue but this shouldn't
be considered a sufficient mitigation and the vulnerability should be considered
publicly disclosed.

### Non-Public Vulnerabilities

Keep the report private during assessment. If Maintainers approve the
[public fix workflow](#public-fixes-for-confirmed-vulnerabilities), they will
share the public pull request link in the private report once it is open.

For non-public vulnerabilities handled through the advisory workflow,
repository maintainers will engage with the reporter and ask them to keep the
vulnerability private during the embargo until a fix can be released and
disclosed in an orderly manner. If the reporter has a need to disclose the
vulnerability further, perhaps for a security conference or other obligation,
they are asked to negotiate the disclosure date with the maintainers fixing the
vulnerability. The repository maintainers will in any case do their best to move
swiftly with the fix and release process.

### Publicly Known Vulnerabilities

If you discover an unreported publicly disclosed/known vulnerability please
IMMEDIATELY use the reporting methods above to inform the team about the
vulnerability so they may start the patch, release and communication process.
Please include any relevant information about current public exploitations of
this vulnerability, if known, to help with scoring and prioritization.

## Vulnerability Management - For Maintainers

Maintainers of OTel projects have the role of being the primary responders
and managers of vulnerabilities reported in their respective repos.

Maintainers should familiarize themselves with the above guidance for Reporters
and encourage any potential Reporters to follow that guidance.

### Permissions Model

By default, only GitHub Org Owners, org-wide Security Managers, and Repository
Admins have access to a repository's Security Advisories. Repository
Maintainers do not automatically have access. Security SIG Maintainers have
been granted the org-wide Security Manager role, which gives them full access
to Advisories across OTel repositories.

Automation in the OpenTelemetry [Zapier
account](https://github.com/open-telemetry/community/blob/main/assets.md#zapier-account)
adds Repository Maintainers as Collaborators on each Security Advisory so
they can view the advisory and participate in fixing it.

Collaborator access is sufficient for most day-to-day work on an advisory,
including viewing details, commenting, editing the advisory, and contributing
fixes in the temporary private fork. However, some actions require Repository
Admin permissions, including:

- Publishing the advisory
- Requesting a CVE (via the "Request CVE" button on the advisory form)
- Creating the temporary private fork

Merging the fix through a public pull request, as described below, uses the
repository's normal permissions and does not require an admin to bypass branch
protections.

Please follow [Request Repository Admin
Permissions](https://github.com/open-telemetry/community/blob/main/guides/maintainer/github-admin-processes.md#request-repository-admin-permissions)
if you are a repository maintainer and need admin permissions.

### GitHub Tooling

Vulnerabilities reported via the `Report a vulnerability` button will appear
for Maintainers as a Security Advisory under the `Security` tab under
the `Advisories` side bar option.

Maintainers can also create their own draft Security Advisory here using the
`New draft security advisory` button if they discover an unreported issue or
need to report for someone who is unwilling or unable to use the
`Report a vulnerability` button.

Note that access to Security Advisories is limited; see the [Permissions
Model](#permissions-model) section above for details on who has access by
default and which actions require Repository Admin permissions.

For more detailed GitHub documentation on this feature, see
[this link](https://docs.github.com/code-security/security-advisories/working-with-repository-security-advisories/about-repository-security-advisories)

### Incident Response

Vulnerability reports should be acknowledged by Maintainers within 3 working
days. This acknowledgment should include a brief confirmation that the report
has been received and that Maintainers are evaluating the issue.

Acknowledgment confirms receipt; it does not establish acceptance or severity.
Request any missing [report details](#report-requirements) needed for assessment.

If a report contains no supporting evidence and the reporter does not
provide it after a request, Maintainers may close the report. Record the
reason for closure.

Record whether the report is a confirmed vulnerability, needs more evidence,
is a duplicate, or is a bug, hardening opportunity, or out-of-scope issue, with
the reason. Missing evidence is uncertainty, not a low severity rating. A
dependency advisory alone does not establish exploitability through an OTel
component; apply the reachability and impact criteria in [CVE
Management](#cve-management). When prioritizing the response, record active
exploitation, public disclosure, affected deployments, and available mitigations
separately from severity.

When processing a vulnerability report, Maintainers should:

1. Acknowledge receipt of the report within 3 working days
1. Invite Collaborators as needed
1. Verify if the reported issue is actually a vulnerability
1. Assess the severity and impact of the vulnerability using the
   [severity guidance](#severity)
1. Determine if the vulnerability is already publicly known or disclosed
1. Decide whether to approve the
   [public fix workflow](#public-fixes-for-confirmed-vulnerabilities).
   If approved, follow it for the rest of the response.
   Otherwise, continue with the advisory workflow below
1. Negotiate an embargo period, if needed
1. Request a CVE, if needed _(Admin)_
1. Create a Temporary Private Fork, if needed _(Admin)_
1. Ensure work is progressing on a resolution in accordance with severity and
  embargo timeline
1. Develop, review, and approve the fix in the temporary private fork
1. On the coordinated release day, [open a public pull request for the approved
   fix](#releasing-the-fix-through-a-public-pull-request), complete the normal
   checks and approvals, merge it, and release the fix
1. After a release containing the fix is published, publish the Advisory
  _(Admin)_

Steps marked _(Admin)_ require Repository Admin permissions; see the
[Permissions Model](#permissions-model) section.

### Public Fixes for Confirmed Vulnerabilities

After assessing a confirmed vulnerability using the [severity
guidance](#severity), the affected repository's Maintainers may approve a public
fix if the vulnerability is below High (CVSS Base score below 7.0).
As a rule of thumb, consider the public fix workflow for all confirmed
vulnerabilities below High, including Low severity (0.1-3.9) and Medium severity
(4.0-6.9).

Before starting public work, record the approval in the private report,
honor any applicable embargo, and coordinate disclosure timing with maintainers
of any other affected repositories or projects. The fix may be developed and
reviewed in a public pull request through the repository's regular process for
bug fixes. Once the pull request is open, share its link in the private report
so the reporter can follow or review the fix.

After releasing the fix, record the fixed version in the original private
report. Publishing a Security Advisory is optional. If Maintainers decide
users would benefit from a notice, publish an Advisory. Otherwise, close the
private report. It can be reopened if Maintainers later decide to publish.

### Managing Collaborators

When working on security advisories in GitHub:

1. Repository Maintainers are typically added as Collaborators automatically
   (see the [Permissions Model](#permissions-model) section). To add
   additional Collaborators beyond the default Maintainer set, use the
   "Add users or teams" edit box in the Collaborators section of the
   GitHub Security Advisory interface.
2. Try to keep the number of Collaborators small to limit the exposure of the
   vulnerability details before a fix is available.
3. Only add Collaborators who are necessary for investigating or fixing the
   issue.
4. Consider adding Collaborators who:
   - Understand the affected code
   - Can assist with implementing or reviewing fixes
   - Have expertise in the specific security domain

### Using Temporary Private Forks

GitHub provides temporary private forks as a secure environment to fix
vulnerabilities without exposing them to the public. These forks allow you to
collaborate with others on fixing security issues before making the fixes
public.

#### Creating a Temporary Private Fork

1. Navigate to the main page of the repository
2. Click on the "Security" tab
3. In the left sidebar under "Reporting", click "Advisories"
4. Select the security advisory you're working on
5. Scroll to the bottom of the advisory form and click
  "Start a temporary private fork"

Creating the temporary private fork requires Repository Admin permissions;
see the [Permissions Model](#permissions-model) section above.

The temporary private fork will be created with a name in the format:
`repo-ghsa-xxxx-xxxx-xxxx`, where `repo` is your repository name (truncated to
80 characters if needed) and `xxxx-xxxx-xxxx` is the unique identifier of the
security advisory.

#### Adding Changes to the Fork

You can make changes to the private fork either on GitHub or locally:

- **On GitHub**: Navigate to the temporary private fork from the advisory page,
  create a new branch, and edit the files as needed

- **Locally**: Clone the temporary private fork, create a branch, make your
  changes, and push them back to the fork

#### Creating and Reviewing Private Pull Requests

1. From the security advisory page, click "Compare & pull request" to create a
   pull request for your changes
1. Review and approve the fix in the temporary private fork. Run the available
   build and test commands locally: CI/CD integrations and status checks do not
   run in temporary private forks
1. Keep the fix and its review private until the coordinated release day

#### Releasing the Fix Through a Public Pull Request

On the coordinated release day, transfer the approved fix to a public pull
request instead of using the advisory's "Merge pull request(s)" button.
Publishing a branch or pull request exposes the fix before a release is
available. For embargoed vulnerabilities, agree on this disclosure point with
the reporter and affected maintainers in advance. Allow time for required
checks and approvals so the release can follow promptly.

1. Rebase or cherry-pick the approved fix commits locally onto a branch based
   on the latest upstream target branch. Push that branch to your public fork
   and open a normal public pull request targeting the upstream repository
1. Verify that the public diff contains only the approved fix. Review any
   changes introduced by rebasing or resolving conflicts, and obtain the
   public pull request's required approvals; private approvals do not transfer
1. Let the repository's normal CI, CLA, and other required checks complete
   successfully, then merge the public pull request without relaxing branch
   protections or adding bypass permissions
1. Promptly release a version containing the fix, then publish the advisory
   to alert the community. Record the public pull request in the advisory

This workflow validates the fix against the current upstream code through the
normal build and test pipeline, preserves required checks and reviews, and
avoids privileged changes to branch protections. It also leaves a public
record of the fix, its review, and its check results.

For more details, see the [GitHub documentation on private forks](https://docs.github.com/code-security/security-advisories/working-with-repository-security-advisories/collaborating-in-a-temporary-private-fork-to-resolve-a-repository-security-vulnerability).

### TC Point of Contact

The TC maintains a weekly on-call rotation. When a new security advisory is
opened, the on-call TC member for that week serves as the primary TC point of
contact (POC) for the advisory. They are responsible for self-assigning to the
advisory and helping to progress it to conclusion, even after their rotation ends.

If the assigned TC POC is unavailable and TC assistance is needed, maintainers
should reach out to the current on-call TC member instead. The on-call schedule
can be found in the [TC on-call schedule](https://docs.google.com/spreadsheets/d/1GuhkiK4MjzcFij_KQojiE_2yGsFvPV6wC7fqHULGm98/edit?gid=0#gid=0).

### Getting Assistance

If Maintainers need assistance with how to handle a security vulnerability:

1. For general guidance of a non sensitive nature, Contact the Security SIG
  through the [#otel-sig-security](https://cloud-native.slack.com/archives/C05A85QC281)
  channel in the CNCF Slack workspace.
  Do not expose sensitive information in this channel as it isn't a secure
  communication mechanism.

2. For sensitive guidance specific to an Advisory, reach out to [Security SIG
  Maintainers](https://github.com/open-telemetry/sig-security#maintainers) as
  they have access to all Advisories and can comment directly in
  them. For complex or high impact issues, the Security SIG may also involve
  the TC and/or GC.

3. For TC assistance specific to an Advisory, contact the assigned TC POC
  directly via the advisory. If the assigned TC POC is unavailable, reach out
  to the current on-call TC member instead; see the
  [TC Point of Contact](#tc-point-of-contact) section for the schedule.

### CVE Management

#### When to Request a CVE

Maintainers may proceed without a CVE request for vulnerabilities approved for
the [public fix workflow](#public-fixes-for-confirmed-vulnerabilities). If
Maintainers choose to publish a Security Advisory, including after a public fix
is released, apply the criteria below.

When determining whether to request a CVE identifier, Maintainers should
consider the type of OTel deliverables affected (executable vs. library) and the
source of the vulnerability (direct vs. dependency):

##### For Executables (Collector, Tools, etc.)

1. **Direct Vulnerabilities**: Always request a CVE when a vulnerability exists
   in OTel's own code that could expose users to security risks.

2. **Dependency Vulnerabilities**: Request a CVE if these are all true:
   - The executable uses the vulnerable part of the dependency
   - The vulnerability can be exploited through the executable's usage patterns
   - The vulnerability creates a security impact for users of the executable

   Do not request a CVE if the vulnerability in the dependency cannot be
   triggered through normal usage of the executable.

   Note that the vulnerability impact for the OTel executable may be different
   than for the dependency that caused it, depending on how it is used.  Do not
   assume that the OTel CVE must have the same score as the dependency's CVE.

##### For Libraries

1. **Direct Vulnerabilities**: Request a CVE if the vulnerability exists in
   OTel's own library code.

2. **Dependency References**: Request a CVE if these are all true:
   - The vulnerable dependency is transitively included in the runtime
   environment, even when users of the OTel library do not explicitly include
   the vulnerable dependency themselves (this is likely true in most cases
   for library code)
   - The library uses the vulnerable part of the dependency
   - The vulnerability can be exploited through the library's usage patterns
   - The vulnerability creates a security impact for users of the library

   Note that the vulnerability impact for the OTel library may be different
   than for the dependency that caused it, depending on how it is used.  Do not
   assume that the OTel CVE must have the same score as the dependency's CVE.

#### General criteria for all CVE requests

1. The vulnerability must affect released versions of OTel
2. The vulnerability must have security impact (confidentiality, integrity, or
   availability)
3. The vulnerability must not already have a CVE assigned to the specific OTel
   component

#### How to Request a CVE

GitHub provides a streamlined process for requesting CVE identifiers:

1. Within the Security Advisory interface, scroll to the bottom of the form
2. Click the "Request CVE" button
3. GitHub will review the request (typically within 72 hours)
4. Once approved, GitHub will assign a CVE ID to the advisory

If you already have a CVE ID from another CVE Numbering Authority (CNA), you can
add this to the Security Advisory form instead of requesting a new one through
GitHub.

For more information on requesting CVEs through GitHub, see the
[GitHub documentation on requesting CVE identification numbers](https://docs.github.com/code-security/security-advisories/working-with-repository-security-advisories/publishing-a-repository-security-advisory#requesting-a-cve-identification-number-optional).

### FAQ for Maintainers

#### Q: Should I fix the vulnerability before publishing the advisory?

**A:** Whenever possible, include a fix version in the advisory before
publishing. This allows users to update to a secure version immediately upon
full disclosure. For vulnerabilities that are not publicly known, this is the
entire point of embargo periods before disclosure.

#### Q: When should I involve the Security SIG or Technical Committee?

**A:** Consider involving the Security SIG for critical or high-severity issues
that can't be fixed promptly, vulnerabilities affecting multiple repositories,
or if you need guidance on handling a security related issue. For TC
involvement, contact the assigned [TC Point of Contact](#tc-point-of-contact).
If in doubt, feel free to reach out.  Just be careful to avoid disclosing
non-public vulnerability information in non-secure communication channels.

#### Q: How do I handle embargo periods?

**A:** For non-public vulnerabilities handled through the advisory workflow,
coordinate with the reporter to determine if they have a need for public
disclosure, for example an upcoming security conference at which they want to
present. Politely negotiate a timeline for disclosure as best you can, but
understand that Reporters are under no obligation to OTel. In general, ask that
the Reporter not disclose the vulnerability beyond the conversation in the
Advisory until a fix is made and the Advisory has been published.

#### Q: How do I handle a vulnerability that's already public?

**A:** For publicly known vulnerabilities, prioritize releasing a fix as quickly
as possible. If Maintainers approve the
[public fix workflow](#public-fixes-for-confirmed-vulnerabilities), follow it.

When following the advisory workflow, prioritize creating an advisory and note
that the vulnerability is already publicly known. If there is a known
work-around or mitigation that users can implement, consider publishing an
advisory with the work-around info until a fix can be made. This option should
be balanced with how useful the work-around would be to users vs further
advertising the vulnerability. If a vulnerability is so well known that
multiple reports are being made, it can be advantageous to publish to avoid
the reporting noise.

#### Q: What do I do if a private vulnerability becomes public?

**A:** Similar to a reported vulnerability that was already publicly known:
Continue your efforts to fix the vulnerability with urgency appropriate to its
severity.  Document the change in status in the Advisory so that the
Collaborators and Reporter are aware that the vulnerability is openly known.
However, continue to avoid spreading information about the
vulnerability unless it significantly helps with the speed of the fix or
users need to be informed of a work-around or mitigation steps.

#### Q: What if we can't fix the vulnerability quickly?

**A:** If a fix will take a long time, particularly if the vulnerability is high
or critical severity, you should bring this up with the Security SIG and/or the
assigned TC POC (see [TC Point of Contact](#tc-point-of-contact)) to determine
if there is any public messaging or other actions that need to be taken.
