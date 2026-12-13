---
name: "security-code-review"
description: "Run a Continuum-style static security review of an application's source code and produce a verified VULN list plus an executive report. Use when asked to security-review, audit or find vulnerabilities in a codebase."
---

# Security Code Review (static, AI-driven)

A repeatable process for finding real, exploitable vulnerabilities in a codebase, including business-logic flaws (missing authz, cross-tenant access, fail-open middleware) that pattern scanners miss, and reporting them with evidence.

## Ground rules (always)

- **Read-only.** Never modify the target repo. Never send requests to production systems. Dynamic reproduction only on a staging URL the user explicitly authorizes in this conversation.
- **Evidence or it didn't happen.** Every finding needs `file:line`, the source -> sink trace, and why existing guards do not stop it.
- **Mask secrets.** When reporting leaked credentials, show only type, location and the first 4 chars (e.g. `AKIA****`). Never copy full secret values into outputs.
- **No inflation.** Do not claim ROI multipliers, "100% confidence" or comparisons with other tools without data. State clearly that the review is static.
- **Data policy.** Before starting, confirm the user is allowed to share this code with Claude (company / client contract).

## Step 0 - Intake (ask once, with AskUserQuestion if available)

1. Repo location (connected folder / git URL) and scope (all modules or a list).
2. Tenancy model (single-tenant / multi-tenant; tenant key name e.g. `company_id`) and user roles (admin, staff, partner, owner, anonymous...).
3. Report audience (engineering / executive / client). **Report language defaults to Vietnamese (vi)** for every deliverable (report, findings text, benchmark, REV items) unless the user explicitly asks for another language (e.g. a Japanese version for a client); in that case produce the requested language in addition to, not instead of, the Vietnamese report unless told otherwise.
4. Staging URL for optional reproduction (or "none").
5. **Benchmark mode?** Always ask whether a reference report exists (e.g. AWS Continuum, pentest). If yes, do NOT open it until Step 5 is finished. Ask only for the reference's scope so this review covers the same scope.
6. **Branch lock:** record branch + commit for every repo (prefer the branch deployed to production; ask if unknown). In benchmark mode ask which branch the reference scanned; reference findings on code that does not exist on your branch are "branch mismatch", not misses.
7. **Scope lock:** list every repo/module found and confirm which are in scope. Any in-scope module not reviewed must appear as "Not reviewed" with a reason in the coverage table. Never drop it silently.
8. **Incremental runs:** if a previous `security-review/` exists and the user asks for an incremental run, keep the previous version's files (rename to `*-vN`), reuse its surface/matrix, run only the requested steps, and write outputs as the next version.

Create a working folder `security-review/` next to (not inside) the repo. Keep intermediate files there and update `security-review/PROGRESS.md` after every step so work survives context compaction.

## Step 1 - Inventory

- Languages, frameworks, versions: read `composer.json/lock`, `package.json/lock`, `requirements*.txt`, `pom.xml`, `go.mod`, `Gemfile.lock`, Dockerfiles.
- Module list with file count and LOC (`cloc` if available, else `find | xargs wc -l`). Save as `inventory.md`.
- EOL runtimes / frameworks become findings in category `dependency`.
- **CVE lookup:** if network is available, run ecosystem auditors (`pip-audit -r requirements.txt`, `npm audit` / `pnpm audit`, `composer audit`, `osv-scanner -r .`) or advisory APIs and include confirmed hits. If not, do NOT guess: list pinned versions of security-sensitive libraries (DB drivers, auth/JWT, parsers, crypto, headless browsers, archive libs) in a REV item "CVE check required". **Unmaintained libraries must become findings** (category `dependency`, own VULN ID; e.g. pyppeteer, archived repos, no release > 2 years), with risk tied to how the app uses them (e.g. headless browser running as root with `--no-sandbox`). Unpinned packages and empty requirements files are also a finding (cannot be audited). Keep the auditor output (e.g. `cve.jsonl`, `pypi-vulns.tsv`) as evidence.
- **Auxiliary services:** list every sub-directory with its own Dockerfile / `app.py` / `main.*` / serverless handler (converters, workers, lambdas, sidecars). They are in scope.

## Step 2 - Attack-surface map (`surface.md`)

Enumerate EVERY entry point into one table:

| # | Module | Method | Path / trigger | Handler (file:line) | Auth required? | Roles allowed | Tenant check? | User inputs |

Include HTTP routes, GraphQL resolvers, webhooks, queue/cron jobs consuming external data, CLI commands exposed via HTTP, file-upload endpoints, websocket events, server-rendered pages, and every auxiliary service.

Framework hints:
- **Laravel:** `routes/*.php`, `RouteServiceProvider`, `app/Http/Kernel.php`, `Policies`, `Gate::define`, `FormRequest::authorize()`.
- **Express / Nest:** `app.use` order, routers, guards, decorators (`@UseGuards`, `@Public`).
- **Django / DRF / FastAPI:** `urls.py`, `permission_classes`, `DEFAULT_PERMISSION_CLASSES`, custom middleware allowlists, `Depends(...)`.
- **Spring:** `SecurityFilterChain`, `@PreAuthorize`, `permitAll()`.
- **Rails:** `routes.rb`, `before_action`, `skip_before_action`.

## Step 3 - Authorization & tenancy matrix (highest-yield step)

From `surface.md`, check each entry point for:

- **Fail-open gatekeepers:** middleware that protects only routes on an allowlist / config map, so unlisted or misspelled routes pass.
- **Unauthenticated admin/auth flows:** create admin, change password, reset, OTP verify, invite.
- **IDOR / cross-tenant:** records loaded by client-supplied id without scoping to the caller's tenant/owner; tenant id taken from request instead of session.
- **Privilege escalation:** mass assignment of `role`, `is_admin`, `user_type`, `company_id`; self-service role change; low roles hitting approval, billing, tax, terms endpoints.
- **Bulk/destructive actions** (delete company, export all) and their checks.

### Step 3b - Per-endpoint verdicts (mandatory, do NOT aggregate)

For EVERY flagged entry point (no auth, outside the permission matrix, no tenant check, tenant id from request):

1. Open the handler and everything it calls up to the data layer.
2. Fill one row in `endpoint-matrix.md`:

| # | Endpoint | Handler (file:line) | Reachable by | Model / data touched | Action (read / write / delete / execute) | Scoped to caller's tenant/owner/project? (+ file:line) | Verdict | Finding ID |

   Verdicts: `EXPLOITABLE`, `SAFE` (cite the guard), `LOW-VALUE`, `UNCLEAR`.
3. Every `EXPLOITABLE` row becomes its own child finding (one per endpoint or per small group sharing a handler), with `parent` = root-cause finding. The row's Finding ID is the finding that best describes THAT endpoint's main impact.
4. For many routes, split into batches of ~25 for parallel subagents; merge into one `endpoint-matrix.md`.
5. No blank rows. Unfinished rows = `NOT CHECKED`, listed in Coverage.
6. **SAFE needs two checks:** (a) who can reach it is correctly limited, AND (b) what it returns/does is acceptable for that caller. Capability-guarded endpoints (uuid, invite/reset token, base64 token) must also check token strength/signature, response leakage (passwords, PII, OTP, other users' data), and whether the flow can act on an already-active account.
7. **Authz-correct is not injection-safe.** Endpoints taking a URL, HTML/template string, file path/name, filter expression or formula must be evaluated for SSRF / SSTI / traversal / injection in the same row.
8. **Chain check before SAFE.** If a row is SAFE only because "only role X" or "only holder of token T" can call it, search your own findings for any path giving an attacker role X or token T (e.g. any tenant user can create a CMS user -> CMS-only endpoints are reachable by any tenant user; a tenant can read invitation tokens -> token-guarded verify endpoint is reachable). If found, verdict = `EXPLOITABLE` via chain, citing both findings.
9. **Project scope.** For every resource bound to a project (`project_id` in path or FK), check project-membership / `project_only` / `branch_only` scoping for low-privilege roles on EVERY such route, not a sample.

### Step 3c - Auth-lifecycle deep dive (mandatory, per service)

List every identity flow in every service (main app, admin app, legacy/core APIs) in `auth-flows.md` and check each. Each failed check is a finding.

| Flow | Checks |
|---|---|
| Login (every endpoint, incl. admin and legacy) | rate limit / lockout on THIS endpoint; uniform errors; no bypass via alternative login route |
| Registration + OTP verify (every implementation) | attempt limit; CSPRNG; OTP not logged; resend cannot target ACTIVE users; verify cannot log in an existing account; verified email cannot be swapped later |
| Registration status / resume | response never contains password, OTP or tokens |
| Invitation create / verify / accept / submit | token required and bound to invitee; cannot target active account; cannot set password of another tenant's user; verify leaks no extra PII |
| Forgot / reset password | link built from config, not Host / X-Forwarded-Host; rate limit not keyed on spoofable X-Forwarded-For; no enumeration; single-use token |
| Change password | old password for self; ownership check; revokes refresh AND access tokens / sessions |
| Logout / blacklist / single-session | blacklist covers access-token jti; session header not optional (fail-open) |
| Token config | TTLs; signing key from env, no hard-coded fallback; algorithm pinned |

## Step 4 - Category sweeps

Run repo-wide on every in-scope directory, including background tasks, management commands and auxiliary services, not only on handlers from `surface.md`. Parallelize by module with subagents. Seeds are starting points only; always trace data flow.

| Category | Grep seeds (examples) | What to confirm |
|---|---|---|
| Code execution | `eval(`, `exec(`, `system(`, `shell_exec`, `proc_open`, `unserialize(`, `new Function(`, `child_process`, formula evaluators | User input reaches it |
| SQL / NoSQL injection | `DB::raw`, `whereRaw`, raw SQL concat, ORM filter kwargs from request (`filter(**request.data)`) | Not parameterized / allowlisted |
| File read / traversal | `file_get_contents`, `open(`, `readfile`, `res.sendFile`, `path.join(req` | Path from input |
| Archive | `zipfile` / `tarfile.extractall` (no `filter=`), `shutil.unpack_archive`, `Path(tmpdir) / file.filename`, names from archives/manifests | Zip/tar-slip, overwrite outside target |
| PDF / HTML render, SSRF | wkhtmltopdf, dompdf, puppeteer/pyppeteer, `requests.get(url`, `urlopen`, `curl` | `file://`, internal URLs, 169.254.169.254 |
| Template injection | `render_to_string(`, `Template(`, `from_string` with strings from request/DB | User-controlled template source (not just template name) |
| XSS | `|safe`, `mark_safe`, `{!! !!}`, `v-html`, `dangerouslySetInnerHTML`, `innerHTML` | Untrusted data rendered raw |
| Public storage sinks (follow every caller) | helpers uploading with `public-read`, public bucket, predictable keys | Once found, grep ALL callers and give each caller its own verdict (exports, backups, reports) |
| Public upload / stored content | upload serializers, client `ContentType`, `.html/.svg/.xml` allowed | Stored XSS / phishing from public bucket/CDN |
| Secrets | committed `.env*`, `AKIA`, `-----BEGIN`, hard-coded fallback keys, git history | Real credential, scope |
| Auth / session | covered by Step 3c | |
| Sensitive data exposure | password hash / OTP in responses, serializers `fields='__all__'`, logs, exports | Who can see it |
| CORS / CSRF | `CORS_ALLOW_ALL_ORIGINS`, `*` with credentials, CSRF exemptions | Applies in prod (not only DEBUG)? |
| Trusted headers | `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Host`, `HTTP_HOST` for rate limit / allowlist / URL building | Spoofable |
| Bulk business mutations | `bulk_update`, `bulk_replace` on prices, estimates, invoices, quotas | Role + tenant/object scope |
| Infra / Docker | root user, secrets in image, debug, exposed ports | Applies in prod? |
| Dependency | see Step 1 | Reachable? |

### Finding schema (one JSON object per finding, appended to `findings-raw.jsonl`)

```json
{
  "id": "TMP-001",
  "title": "Unauthenticated admin account creation",
  "category": "authz",
  "module": "housing-staff-admin",
  "location": ["admin_api/views/user.py:42"],
  "preAuth": "yes | no | conditional",
  "trace": "POST /admin/users -> view.create -> User.objects.create(**data)",
  "whyGuardsFail": "permission_classes commented out; DRF default AllowAny",
  "impact": "Anyone can create a platform admin",
  "reproSteps": "curl -X POST .../admin/users (do not run against prod)",
  "fix": "DEFAULT_PERMISSION_CLASSES + IsPlatformAdmin",
  "rootCause": "RC-1 fail-open",
  "parent": "TMP-000 or null",
  "chain": ["other finding ids this depends on, if any"],
  "endpoints": ["POST /admin/users"],
  "severityDraft": "critical"
}
```

## Step 5 - Verification pass (mandatory)

For every Critical/High finding, including every Critical/High child and chain finding (and a sample of Medium), run an independent check with a fresh subagent:

1. Re-open cited lines; confirm the code exists as described on the locked branch.
2. Walk upstream: global middleware, route groups, validators, policies, framework defaults (e.g. Python `zipfile` strips `..`; DEBUG-only routes).
3. Verdict: `CONFIRMED`, `PLAUSIBLE` (runtime/config dependent), `REJECTED`. Drop REJECTED; record reason in `rejected.md`.
4. If a staging URL was authorized, reproduce non-destructively.

Then dedupe, group by root cause (`RC-n`), assign final IDs `VULN-001...` by severity and `REV-001...` for client decisions. Keep root-cause and child findings as separate IDs.

**Renumbering must be programmatic and single-pass.** Save old->new map to `idmap.json` and apply it once with a script to EVERY artifact (matrix md/json, findings json, xlsx, report). Then run a consistency script: every `EXPLOITABLE` row's VULN exists AND its `endpoints`/`location` contains that row's path or handler; zero orphans. Fix before Step 6.

### Severity rubric

- **Critical:** pre-auth RCE or secret file read; pre-auth admin/account takeover; cross-tenant read/write/delete of bulk data; leaked credentials granting cloud/DB access.
- **High:** authenticated cross-tenant or privilege escalation to platform level; pre-auth exposure of business/PII data; stored XSS in admin; public storage of PII.
- **Medium:** RBAC gaps inside one tenant, reflected XSS, missing rate limit without direct takeover, sensitive data in logs, weak token lifetime.
- **Low:** hardening / defense-in-depth.

State this rubric in the report so readers understand differences vs other tools. Confidence: `High` only for CONFIRMED; PLAUSIBLE = `Medium`; unverified Medium/Low = `Medium`.

## Step 6 - Deliverables

1. **Findings spreadsheet** (`findings.xlsx`) with sheets: **Findings** (ID, Parent, Chain, Severity, Confidence, Pre-auth, Category, Module, Endpoint(s), Location, Title, Impact, Repro, Fix, Root cause, Status=Open, Previous ID), **Endpoint matrix**, **Coverage** (Repo, Module, Branch, Commit, Files, LOC, Entry points, Checked in 3b, Status, Gap), **Decisions (REV)**.
2. **Report** in the requested language and audience. Engineering: markdown. Executive/client: living doc, or HTML/PDF when the user asks or when matching a reference report's format. Structure:
   All sections below are **mandatory** (write "không có phát hiện" instead of dropping a section):
   1. Summary + KPIs (total, Critical, High, Medium, Low, pre-auth, exploitable endpoints) and scope.
   2. Coverage table right after KPIs.
   3. Breakdown by severity and module, plus the full Critical list (ID, short description, login required?).
   4. 3-5 business risks grouping findings (with VULN IDs), each with a plain-language analogy.
   5. Root causes table (count per RC) and why fixing a few root causes closes many findings (incl. which fixes close the chain-exploitable endpoints).
   6. **Outdated / vulnerable libraries**: one row per library (version in use, support status/EOL, CVE/advisory count and key IDs, concrete risk for THIS app incl. whether the code reaches the vulnerable path, VULN ID, recommended target version); include unmaintained and unpinned packages; state the advisory source and date.
   7. **Infrastructure, configuration and secrets**: inventory of leaked secrets (type, where, impact, rotation action; masked values) with the rule "close read paths before rotating"; deployment/config issues (root containers, exposed ports, dev servers, cookie/CORS scope, TLS, IMDS) with recommendations.
   8. Phased roadmap: Phase 1 (24-48h) close pre-auth entry points -> rotate secrets after closing read paths -> check logs/CloudTrail and storage public settings; Phase 2 (1-2 weeks) default-deny, tenant/project isolation, dependency upgrades, remaining High/Medium; Phase 3 CI gates (Semgrep, gitleaks, dependency audit, Trivy) and periodic re-review.
   9. **User impact of remediation** (must be communicated in advance): forced re-login, features temporarily disabled in Phase 1, possible 403s after default-deny and the staging test plan, permission/spec changes for low-privilege roles.
   10. Decisions needed (REV items), followed by a **Next step / approval request** box (what the client should approve now and which REV answers are urgent).
   11. Severity rubric and limitations (static review, PLAUSIBLE items, verification depth of Medium/Low, advisory data date).
   12. **Appendix: full High list** (ID, short description, login required?); Medium/Low may stay in the spreadsheet.
   Before finishing, run a coverage check: every finding category present in the findings JSON (incl. dependency, infrastructure, secrets, transport) must appear in at least one report section, and every cited VULN ID must exist.
3. **Benchmark (only in benchmark mode):** after Step 5, open the reference; classify each reference finding as `matched`, `partial`, `disputed` (judged SAFE: cite guard; apply chain check 3b-8 before disputing), `branch mismatch`, or `missed`. Re-open every disputed item with a fresh subagent. Report recall (strict and incl. partial), extras, and misses grouped by the step that should have caught them. Write `benchmark.md` + `benchmark.csv`. Feed misses back into this skill.

## Final self-check

- Every entry point in `surface.md` has auth/role/tenant columns filled.
- Every flagged entry point has a verdict row; `NOT CHECKED` rows listed in Coverage.
- Consistency script passed: every `EXPLOITABLE` row maps to a VULN that describes it; zero orphans; primary ID is the best-fitting finding.
- Every SAFE verdict relying on a role or token was chain-checked (3b-8); project-bound routes checked for project scope (3b-9).
- `auth-flows.md` covers every identity flow in every service.
- Auxiliary services and background tasks were included in Step 4.
- Every public storage sink has all callers assessed.
- Dependency CVEs checked with a tool/API or listed as REV, never asserted from memory; unmaintained libraries have their own finding.
- Report contains all mandatory sections (libraries, infra/config/secrets, user impact, next step, High appendix) and the category coverage check passed.
- Coverage lists every in-scope repo/module; benchmark scope and branch match the reference where possible.
- Every finding has location, trace and verification verdict; no full secret values anywhere.
- KPI numbers in the report equal spreadsheet counts (recount programmatically).