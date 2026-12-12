# MediNexus AI - AI Engineering Playbook

## Governance

Follow root AGENTS.md and docs/STATUS.md.
Human approval defines the permitted task scope.
Privacy and security requirements apply to every workflow.

## Workflow 1 - PLAN

Purpose: Prepare a technical implementation plan.

- Inspect relevant non-sensitive files.
- Identify requirements, constraints and dependencies.
- Evaluate implementation alternatives.
- Identify security risks and acceptance criteria.
- List expected file changes.
- Do not modify files.
- Stop for human approval.

## Workflow 2 - IMPLEMENT

Purpose: Execute an approved implementation task.

- Confirm the approved task ID and scope.
- Follow existing architecture and engineering standards.
- Implement the smallest complete solution.
- Preserve unrelated changes.
- Add appropriate regression tests.
- Run relevant verification.
- Report modified files, results and limitations.
- Do not begin another task.

## Workflow 3 - REVIEW

Purpose: Independently assess an implementation.

Review for:

- Functional correctness.
- Security vulnerabilities.
- Privacy violations.
- Architecture consistency.
- Type safety and maintainability.
- Error handling and edge cases.
- Test quality and regression risks.
- Dependency and performance implications.

Prioritize findings by severity.
Provide file references and recommended corrections.
Do not modify files without authorization.

## Workflow 4 - VERIFY

Purpose: Establish evidence-based acceptance.

Select checks appropriate to the approved task:

- UV locked dependency consistency.
- Ruff lint and formatting checks.
- MyPy static type checking.
- Targeted pytest regression tests.
- Full regression suite for integration checkpoints.
- Repository security checks.
- Coverage and evidence integrity checks.

Use synthetic data only.
Avoid unnecessary repeated verification.
Do not modify tests merely to obtain passing results.
Preserve historical evidence.

Report actual executed checks, exit status,
test counts, failures, limitations and blockers.

## Workflow 5 - CHECKPOINT

Purpose: Record an approved engineering milestone.

- Confirm human approval.
- Review permitted changed files.
- Verify staged-content security.
- Execute applicable quality gates.
- Use meaningful Conventional Commit messages.
- Update development status.
- Preserve evidence references.
- Push only when separately authorized.

Never bypass Git hooks or expose confidential content.

## Agent configuration strategy

- Single implementation agent by default.
- Light reasoning for simple documentation.
- Medium reasoning for routine implementation.
- High reasoning for complex architecture and security.
- Plan mode for complex planning.
- Goal mode only for explicitly bounded tasks.
- Fast mode disabled by default.
- External integrations require approval.

## Standard task input

- Task ID
- Workflow
- Objective
- Approved scope
- Acceptance criteria
- Task-specific restrictions

## Standard completion report

- Task ID and status
- Summary of changes
- Modified files
- Verification results
- Security findings
- Remaining risks and blockers
- Approval required for subsequent actions

## Privacy boundaries

Never expose real credentials, secret environment files,
private keys, patient information or authentication data.

Do not perform unauthorized network operations,
external uploads or dependency changes.

Agent instructions do not replace filesystem isolation
or technical access controls.

## Execution environments

VS Code is the primary application development environment.
Google Colab is reserved for approved heavy AI experiments.

Use only synthetic or approved non-confidential data.

## Workflow 6 - CONSULT

Purpose: Obtain independent advice for consequential
architecture, research or security decisions.

- Define the technical question and approved scope.
- Select appropriate external AI or research sources.
- Prepare sanitized context for owner-approved consultation.
- Never share credentials, patient data or confidential files.
- Treat external AI output as advisory material.
- Validate important claims against primary sources.
- Compare conflicting recommendations using project evidence.
- Record accepted, rejected and deferred recommendations.
- Obtain owner approval before implementation.
- Avoid unnecessary consultation for routine tasks.

The project owner retains responsibility for engineering
decisions. Development assistants provide supplementary advice.

## Documentation continuity

Before beginning approved work:

1. Read the authoritative current checkpoint in docs/STATUS.md.
2. Read relevant product requirements and accepted ADRs.
3. Review applicable architecture and security documents.
4. Identify implementation status and outstanding limitations.
5. Resolve material inconsistencies before implementation.

After each accepted milestone:

- Update the applicable documentation.
- Record actual verification evidence.
- Preserve historical records.
- Distinguish planned capabilities from verified results.
- Record the next approved task.
- Avoid redundant documentation.

Use repository documentation as the authoritative project
reference rather than relying exclusively on AI conversation history.

## Engineering ownership and technical competency

The project owner retains responsibility for technical
decisions, implementation acceptance and release approval.

Development tools support engineering work but do not
replace technical understanding or independent verification.

For major implementation milestones:

- Understand the underlying technical concepts.
- Explain architecture choices and trade-offs.
- Review important implementation paths.
- Understand security boundaries and failure behavior.
- Reproduce relevant verification results.
- Demonstrate the ability to debug and maintain the system.

Product documentation must focus on requirements,
architecture, implementation and measurable evidence.

Describe AI-assisted development accurately where relevant.
Do not misrepresent authorship, verification or professional
qualifications.
