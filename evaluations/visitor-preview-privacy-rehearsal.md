# Visitor iframe privacy rehearsal

On 2026-12-29 UTC, the [isolated protected pgvector Preview](https://medinexus-publication-preview-1tl0j74qc-persona-8a22.vercel.app/) ran fictional notices and synthetic questions in the Bajwa Chrome profile. The parent page and widgets shared the Preview origin. Hospital-hosted embeds and production privacy sign-off remain outside this rehearsal.

## Observed result

The Cedar iframe rendered the north-gate help-desk answer with `Cedar Visitor Notice v2 · Help desk location`. A second question containing a unique synthetic marker returned the expected fallback and cleared the prior citation. Live GET probes for `/admin`, `/onboarding`, and `/upload` all returned the application's `404 NOT_FOUND` response. The local visitor pilot route regression, including `POST /upload`, passed. Public uploads remain disabled.

## Data flow

1. **Browser to Vercel.** Vercel Authentication protects the Preview. The Preview page embeds same-origin visitor iframes. The widget loads `/widget.js` and posts the question and answer language as JSON over HTTPS to its tenant's `/hospitals/{tenant}/questions` path. The question is in the POST body. The parent and widget markup used only same-origin frames and scripts.
2. **Vercel to Supabase.** FastAPI checks visitor guardrails and derives the search vector on the server. It sends the tenant selector and vector over HTTPS to `/rest/v1/rpc/medinexus_pilot_search` in the isolated Supabase catalog. The RPC receives a vector derived from the question. It does not receive the raw question or answer language. The service credential stays in the server environment. Database grants checked during the rehearsal deny RPC execution to `anon` and `authenticated`, and allow `service_role`. The RPC filters tenant and publication eligibility before ordering candidates by vector distance.
3. **Supabase to browser.** The RPC returns eligible excerpts and citation fields to the function. FastAPI selects the approved wording for the requested language or supplies a fallback, then returns the answer and citation to the iframe. This build uses the local concept encoder. No external model API is called. Provider metadata lists Vercel function region `iad1` and Supabase project region `us-east-1`.

## Cookies, storage and telemetry

- **Cookies.** Vercel Authentication was enabled in project settings. Vercel documents that successful authentication sets an access cookie for the specific deployment URL. The reviewed widget and parent source define no application cookie. Chrome blocked automated site-data inspection. The owner recorded the expiry of one cookie during the follow-up below. [Vercel Authentication](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication)
- **Browser storage.** The reviewed parent and widget source contain no use of local storage, session storage, IndexedDB, Cache Storage, or service workers. The form and rendered answer use page state. Browser automation could not inspect live storage counts. The owner later checked them in Bajwa Chrome, as recorded below.
- **Telemetry.** Vercel project metadata showed Web Analytics had no enablement timestamp and reported zero configured Vercel log drains. The inspected markup loaded only same-origin widgets and the widget script, and the application source defines no analytics or beacon calls. Browser resource timing was unavailable, so this observation does not establish the full network or hosting telemetry inventory.

## Logs, access and retention

| Surface | Observed access and content | Published retention |
|---|---|---|
| Vercel Runtime Logs | The authenticated project-scoped query was available. Team membership metadata showed one Owner. The deployment's recent aggregate query returned no records, including the marker-filtered query. Vercel marker absence is therefore inconclusive. | Hobby: 1 hour. [Runtime Logs](https://vercel.com/docs/logs/runtime#limits) |
| Supabase API and database logs | The authorized project log query counted two edge events matching the pilot RPC and zero matches for the synthetic marker in event text. No log payloads were exported. This verifies access and the sampled event text, with broader field coverage and the actual member roster still pending. | Free: 1 day for API and database logs. [Plan limits](https://supabase.com/pricing#pricing-plan-comparison) · [Access roles](https://supabase.com/docs/guides/platform/access-control) |

Retention figures are provider plan limits. Log expiry and deletion were not exercised. Before visitor pilot sign-off, the project owner should confirm who can read logs, who handles retention, deletion and incidents, and the cookie, storage and telemetry inventory on the approved hospital origin. See the [data governance policy](../docs/security/data-governance-policy.md).

## Follow-up log and browser privacy recheck

On 2026-12-29 at 17:15 UTC, the same protected Preview rendered a fresh Cedar v2 citation in Bajwa Chrome. A second synthetic question returned the uncited fallback and cleared the citation.

- **Vercel Runtime Logs.** The isolated project's authenticated Logs dashboard showed no runtime logs in its 30-minute view. The read-only query for this exact deployment also returned no rows across the 12-minute window, both with and without the synthetic marker filter. With no Vercel entries in the sample, this recheck cannot establish marker absence from all Vercel logs. The documented Hobby runtime-log retention remains one hour.
- **Supabase corroboration.** The isolated catalog's log query counted two edge events for the visitor search RPC and zero marker matches in the sampled event text. This confirms the requests reached the published-catalog search.
- **Owner-observed cookie expiry.** The Expires / Max-Age column showed `2027-03-29T00:25:48.583Z` for one inspected cookie on the protected Preview origin in Bajwa Chrome. This is a persistent browser cookie expiry in UTC. The server-side session lifetime remains unverified. The evidence contains no cookie names or values.
- **Owner-observed browser storage.** The inspected Preview tab and origin had 0 Local Storage entries, 0 Session Storage entries, 0 IndexedDB databases and 0 named caches. The owner reported the empty storage tables and Cache Storage panel. The DevTools screenshot showed “No IndexedDB detected.”
