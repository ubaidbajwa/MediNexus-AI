# Visitor-only pilot go/no-go review

**Decision: No-go for opening a pilot on a hospital website.** Continue the protected, synthetic-only rehearsal. The protected synthetic same-site, cross-origin rehearsal passed 3/3 iframe checks after TLS issuance and widget binding. The actual hospital staging URL and its web and privacy contacts remain pending. Keep public uploads disabled, with admin and onboarding closed on the visitor deployment.

## Ownership

These assignments identify the operating owner and the hospital roles needed for sign-off. Hospital contacts and their acceptance remain pending.

| Control | Acting project owner | Responsibility and hospital handoff |
| --- | --- | --- |
| Log access | Ubaid Bajwa | Approve and review access to the isolated Vercel and Supabase projects. Keep dashboard access to named operators. The hospital IT or security lead nominates any hospital operator who needs access. |
| Retention | Ubaid Bajwa | Document provider retention, approved log content and any export. The current synthetic rehearsal uses the published Vercel Hobby limit of one hour for runtime logs and Supabase Free limit of one day for API and database logs. The hospital privacy lead approves the policy for any actual visitor pilot. |
| Deletion and withdrawal | Ubaid Bajwa | Unpublish withdrawn content promptly, then verify removal from visitor retrieval and applicable source copies, chunks, embeddings and caches. Track backup expiry and any provider-managed limits. The hospital privacy or content owner authorizes the request and confirms closure. |
| Incident response | Ubaid Bajwa | Act as the initial responder. Pause the widget on suspected cross-tenant exposure, unauthorized content or credential compromise. Preserve minimal sanitized evidence, coordinate credential rotation where needed and escalate to the named hospital security and privacy contacts. The hospital website owner controls removing the iframe from the hospital page. |

## Evidence available

- [Automated publication smoke suite](https://github.com/ubaidbajwa/MediNexus-AI/pull/25) passed 7/7 live synthetic widget checks and 3/3 closed-route probes on the protected pgvector Preview.
- The [privacy rehearsal](visitor-preview-privacy-rehearsal.md) verified same-origin cited answer and fallback, recorded one owner-observed Preview authentication cookie expiry and zero Local Storage, Session Storage, IndexedDB and Cache Storage entries for the inspected tab. The isolated Supabase log sample contained two search RPC events and no marker match in sampled event text. The Vercel log sample had no rows. Neither sample establishes how the installed hospital site handles cookies, telemetry or logs.
- Local checks for the standalone iframe policy, configured parent-origin policy and closed admin/upload routes passed (3 passed, 49 deselected). These verify the application contracts locally. The hospital-site checks below require the actual approved test origin.

## Required hospital-origin rehearsal

| Check | Pass criterion | Result |
| --- | --- | --- |
| Exact HTTPS parent and widget origins | Owner-approved staging page and an authorized publisher are recorded. The protected test widget allows the exact parent and required ancestors only. A separate approved negative-test parent is blocked. | Pending approved test URL and test build. |
| Visitor synthetic questions | The installed iframe renders a cited approved answer and an uncited fallback. Admin, onboarding and public uploads remain closed. | Pending hospital-origin run. |
| Cookies and browser storage | Inspect parent and iframe separately. Record cookie purpose, scope and observed expiry, plus counts for Local Storage, Session Storage, IndexedDB and Cache Storage. Capture metadata only. Use current browser privacy settings and record any blocked authentication or storage behavior. | Pending hospital-origin run. |
| Telemetry, network and logs | Inventory browser request destinations and hosting telemetry, correlate a synthetic request with sanitized provider log metadata, and verify authorized access. Keep optional tracking off. | Pending hospital-origin run. |
| Owner and hospital sign-off | Confirm log access, retention/deletion and incident escalation contacts, a privacy notice and any required consent, then record an explicit go/no-go against the test evidence. | Pending named hospital contacts and approval. |

Use only pre-indexed synthetic notices and fictional visitor questions for the rehearsal. Maintain Vercel Authentication. Review [project data governance](../docs/security/data-governance-policy.md) before recording any approval.

## Protected synthetic hospital rehearsal

- [Synthetic hospital parent](https://medinexus-synthetic-hospital-qumertxqc-persona-8a22.vercel.app/) is hosted on a separate Vercel project. Vercel initially assigned a production alias that returned HTTP 200 without sign-in. Protection was changed to All Deployments, and unauthenticated probes then returned HTTP 302 to Vercel sign-in on both that alias and the tested deployment URL. Only fictional static content was deployed to the parent.
- The parent in Bajwa Chrome listed the widget and parent origins in its resource timing sample, with no question requests from the parent. Parent-origin counts were 0 for Local Storage, Session Storage, IndexedDB, and Cache Storage. The parent implements no analytics or cookie writes. Vercel Authentication is active. Cookie expiry and delivery in the embedded context remain unverified.
- The protected widget returned the Cedar v2 north-gate answer and citation when opened directly. Its controls did not render inside the synthetic parent's cross-origin iframe, including after direct widget sign-in. The widget deployment used in this first rehearsal allowed same-origin framing only. Embedded citation, iframe-side storage and cross-origin cookie behavior were unverified in that run.
- Automatic approval review rejected the proposed widget redeploy because its payload included private application source and the lockfile. No widget protection or catalog changes were applied. The hospital pilot decision remains no-go. Public uploads remain disabled.


## Follow-up after the scoped widget redeploy

- The [protected widget staging deployment](https://medinexus-publication-preview-2ijor6tw6-persona-8a22.vercel.app/) adds only the exact protected synthetic parent to the Cedar widget's existing same-origin framing policy. Existing protection stays enabled. The separately protected parent continues to point to the widget staging alias.
- In Bajwa Chrome, the widget opened directly and answered the help-desk question with `Cedar Visitor Notice v2 · Help desk location`. Live GET probes for `/admin`, `/onboarding` and `/upload` returned the application's `404 NOT_FOUND` response. Public uploads remain disabled.
- The approved parent's iframe displayed Vercel Login even after the same profile opened the widget successfully as a top-level page. Deployment Protection intercepted the embedded request before the widget UI loaded. This establishes a difference between top-level and embedded authentication in the tested session. The exact cookie policy or attributes responsible were not observed, and no cookie values were inspected.
- Parent-origin inspection again found zero Local Storage entries, Session Storage entries, IndexedDB databases and named caches. The sampled parent resource origins were the parent and widget alias, with zero question requests in that sample. Widget-side storage, telemetry, cited answer and wrong-parent CSP enforcement could not be validated in the iframe because the application did not load there.
- **Decision remains no-go.** Verify a protected access design that works in the third-party iframe context before repeating the embedded citation and privacy checks.

## Protected cross-origin authentication diagnostic

A fresh Bajwa Chrome reload of the allowlisted synthetic parent again showed Vercel Login inside the iframe. Parent Local Storage, Session Storage, IndexedDB and Cache Storage were all 0. The resource timing sample listed the two expected origins and no question request from the parent. The iframe citation and widget-side cookie, storage and telemetry checks remain blocked at authentication.

At this checkpoint both projects used Vercel-provided hostnames. The proposed protected design used two distinct HTTPS subdomains on one owner-approved registrable domain. This preserves separate origins while testing a same-site cookie context. Keep Vercel Authentication on both projects, protect every test URL, and allow only the exact synthetic parent in the widget policy. That design was then tested in the same-site DNS rehearsal below. [Site and origin semantics](https://developer.mozilla.org/en-US/docs/Glossary/Site) · [Vercel Deployment Protection](https://vercel.com/docs/deployment-protection)

The visitor pilot remains no-go. Public uploads stay disabled.

## Owner-approved same-site DNS rehearsal

- Hostinger confirmed the registered `evgroundtruth.com` domain and authoritative DNS. Only two new CNAME records were added, for [the hospital test page](https://hospital-test.evgroundtruth.com/) and [the widget test origin](https://widget-test.evgroundtruth.com/). Both resolve to their Vercel-recommended targets at the authoritative nameserver. Comparison of names, types, values, TTLs and enabled states verified that the 11 pre-existing DNS record sets were preserved.
- Both isolated Vercel projects use All Deployments protection. The staged hospital build was bound to its custom hostname. Its HTTPS request redirected unauthenticated visitors to sign-in, and the synthetic page opened in Bajwa Chrome. The iframe targets the widget test hostname. All four parent storage counts were zero in the sampled page.
- The new widget Preview build is ready and its policy allows only the approved test parent in addition to its own origin. Vercel recognized the widget CNAME but rejected the custom-hostname assignment with `cert_missing`. HTTPS to the widget hostname failed the TLS handshake. The same-site iframe citation and embedded cookie checks are pending certificate issuance and alias assignment. The visitor pilot remains no-go and public uploads remain disabled.

### TLS recheck on 2026-12-29 at 18:51 UTC

Vercel still reported `widget-test.evgroundtruth.com` as verified with the correct CNAME configuration. An HTTPS request failed during the TLS handshake before any HTTP response. The intended protected widget build `dpl_576vnxADuMw8Eejx5ooGYXfENVA8` remains ready in staging. Custom-hostname binding and the Bajwa Chrome iframe citation test remain pending until the hostname serves a valid certificate. Public uploads remain disabled.

### TLS resolution and protected iframe acceptance

Vercel initially listed only the hospital hostname's certificate. Its Domains dashboard showed that the widget hostname had valid DNS and was configured for Production with no deployment, while the intended widget build was ready in staging. A staging alias assignment had failed with `cert_missing`. During the dashboard check, Vercel generated an automatically renewed certificate for `widget-test.evgroundtruth.com`, listed as expiring March 29, 2027. The approved staging build was then bound directly to the widget hostname. Both custom hostnames returned HTTP 302 to Vercel sign-in over valid HTTPS in unauthenticated probes.

In Bajwa Chrome, the widget first opened as an authenticated top-level page. The same profile then loaded the widget from `widget-test.evgroundtruth.com` inside the protected `hospital-test.evgroundtruth.com` page. All 3/3 synthetic iframe checks passed. The English and Roman Urdu help-desk questions both cited `Cedar Visitor Notice v2 · Help desk location`. The replaced v1 cloakroom request returned an uncited fallback and cleared the citation. Live authenticated GET probes for `/admin`, `/onboarding` and `/upload` returned the application's 404 `NOT_FOUND` response. Parent-origin storage counts were again zero and the sampled parent resource origins were the two approved hosts.

The protected synthetic same-site, cross-origin iframe acceptance check passes. A real hospital-origin pilot remains no-go pending approval and privacy checks on that hospital's actual staging site. Public uploads remain disabled.

## Protected iframe and local admin security follow-up

- The isolated synthetic parent and widget projects retained All Deployments protection. In Bajwa Chrome, the approved parent showed the Cedar north-gate help desk answer and cited Cedar Visitor Notice v2. The separate controlled parent reached the widget's server-side origin denial. The widget retained its exact `frame-ancestors` policy. This rehearsal established server-side rejection for the controlled parent. Independent browser enforcement of the CSP remained inconclusive. The protected visitor build returned the application's `NOT_FOUND` result for admin, onboarding and upload.
- These local admin probes covered the HTTP Basic configuration before the opt-in HTTPS session prototype. HTTP Basic returned 401 without credentials. Successful admin and catalog responses issued no application cookie, and the admin response used `Cache-Control: no-store`. Rotating the synthetic password rejected the old credential and accepted the replacement. The configuration had no application logout or server-side session lifecycle. Vercel Preview authentication was outside the local probe scope.
- In that same HTTP Basic configuration, all three local write routes rejected an explicit unapproved `Origin` with HTTP 403. The staged document remained intact and unpublished. That guard accepted requests with no `Origin` and had no CSRF token check. The later opt-in local HTTPS prototype added session-specific CSRF checks, expiry and logout. Hosted admin acceptance remains open. [Local HTTPS admin sessions](https://github.com/ubaidbajwa/MediNexus-AI/pull/28)
- The local visitor demo and visitor pilot integration suites passed 57 tests. Three opt-in tests for real OCR, local E5 or local generation were skipped in this offline run.
- Before hosted hospital administration, approve the production identity design and verify host-only secure session cookie scope, expiry, logout and revocation, browser CSRF protection and tenant-scoped reads and writes. The visitor-only pilot can continue through its separate release checklist once the hospital test origin, authorized publisher and privacy contacts are approved. Keep the visitor deployment protected, with admin and public uploads closed.

## Next approval and handoff

**Visitor-only rehearsal.** Record the exact approved hospital HTTPS test page and its origin, the authorized website publisher, the hospital privacy or security contact, and the owner-approved test window. Use the protected widget and synthetic notices. Apply the required hospital-origin rehearsal above. Include one approved cited answer, one uncited fallback, one controlled unapproved-parent denial and closed admin, onboarding and upload probes. Record browser privacy observations and the current deployment IDs. The website publisher owns iframe removal. The MediNexus operator owns removing the test origin from the widget allowlist and stopping the protected test if an acceptance check fails.

**Hosted admin proposal for owner review.** Evaluate Supabase Auth as the managed identity provider for an isolated synthetic admin Preview on a dedicated host. Use invited test administrators and server-owned tenant membership. Keep the managed login separate from the visitor widget and enforce tenant and role checks for every administrative operation. Use a host-only secure HTTP-only admin session cookie, enforce server-side session expiry and revocation, and require validated request origin and CSRF tokens for state-changing browser requests. Require fresh authentication for sensitive account changes. Before expanding scope, verify expired and revoked sessions, logout, missing or invalid CSRF protection, cross-tenant reads and writes, and absence of admin routes on the visitor build.

**Free-first feasibility review.** The local synthetic prototype uses an opaque admin session identifier and enforces expiry and revocation in the application session store. For any later hosted evaluation, verify provider plan limits and the lifetime of issued access tokens after sign-out. Keep signup and anonymous login disabled, invite only approved test identities, and keep admin authorization and database keys server-side. Supabase reuse remains on hold pending owner review. [Local HTTPS admin sessions](https://github.com/ubaidbajwa/MediNexus-AI/pull/28) · [Supabase sessions](https://supabase.com/docs/guides/auth/sessions) · [Supabase sign-out](https://supabase.com/docs/guides/auth/signout) · [Supabase Auth settings](https://supabase.com/docs/guides/auth/general-configuration)
