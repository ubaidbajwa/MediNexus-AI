# Hosted bilingual visitor evaluation

The [protected Vercel preview](https://medinexus-widget-staging-l9hqipu5b-persona-8a22.vercel.app/) was evaluated in an authenticated Chrome session. The run sent all 16 prompts from the [offline fixture](multilingual-visitor-retrieval.json) to both tenant widgets. Each cited answer was compared with its hosted synthetic source and citation. The hosted corpus and retrieval modes differ from the earlier offline baseline.

## Results

| Outcome | Hosted staging | Offline sparse | Offline E5 |
| --- | ---: | ---: | ---: |
| English cited answers | 5/8 | 6/8 | 8/8 |
| Roman Urdu cited answers | 0/8 | 0/8 | 8/8 |
| Unsupported-question fallbacks | 8/8 | 8/8 | 8/8 |
| Cross-tenant fallbacks | 8/8 | 8/8 | 8/8 |
| Total against the offline answerability expectations | 21/32 | 22/32 | 32/32 |

Eight hosted answer expectations lacked source coverage. Cedar had no badge passage, and neither tenant had approved Roman Urdu help-desk wording. Restricting the comparison to the remaining 24 cases gave **21/24**. The other three misses were Maple appointment paraphrases (one English and two Roman Urdu). Maple's exact-topic control, “Appointment desk?”, returned the approved Roman Urdu text and the Maple appointment citation. This control was excluded from the 32-case score.

| Offline fixture cases | Cedar staging outcome | Maple staging outcome |
| --- | --- | --- |
| 1–2, English help desk | Two cited answers with Cedar page 2 | Two cited answers with Maple title and section |
| 3–4, Roman Urdu help desk | Two uncited fallbacks, wording unavailable | Two uncited fallbacks, wording unavailable |
| 5–8, badges | Four uncited fallbacks, passage unavailable | Four cross-tenant fallbacks |
| 9–12, appointment desk | Four cross-tenant fallbacks | One cited English answer and three uncited retrieval misses |
| 13–16, unsupported | Four uncited fallbacks | Four uncited fallbacks |

The hosted Cedar source is the revised synthetic notice. The hosted Maple source is a text fixture, so its citations include the document and section. All 27 fallback responses omitted the previous citation. No upload or admin actions were part of the evaluation.

## Browser timing

Question latency starts immediately before Ask and ends after observing the rendered answer and citation state. The measurements include browser automation overhead. Percentiles use the nearest-rank method.

| Browser timing scope | Samples | p50 | p95 | Max |
| --- | ---: | ---: | ---: | ---: |
| Subsequent asks in the same tab | 31 | 1.748 s | 2.407 s | 2.508 s |
| Subsequent English asks | 15 | 1.847 s | 2.508 s | 2.508 s |
| Roman Urdu asks | 16 | 1.708 s | 2.328 s | 2.328 s |

In one fresh authenticated tab, navigation until both inputs were visible took **10.270 s**. The first Ask in that tab took **2.436 s**. These are first-visit browser observations. Vercel runtime cold-start state was unverified. Offline latency measures retrieval over prebuilt chunks and has a different timing boundary.

## Bilingual fixture and paraphrase rerun

The [updated protected preview](https://medinexus-widget-staging-ld4kyjy9d-persona-8a22.vercel.app/) passed **32/32** against the offline answerability expectations. It returned 8/8 English and 8/8 Roman Urdu cited answers, 8/8 unsupported-question fallbacks, and 8/8 cross-tenant fallbacks. Cedar help-desk citations kept page 2. Cedar badges and Maple answers cite their document and heading, as their fixtures have no page numbers.

Seven additional browser checks passed. “Help desk kidhar hai?” returned each hospital’s own location. “Booking counter kis manzil par hai?” cited Maple and fell back on Cedar. “Visitor badge kidhar milega?” cited Cedar and fell back on Maple. Adding “ICU” to the booking question preserved the fallback. Admin, upload, and onboarding pages returned Not Found.

| Browser timing scope | Samples | p50 | p95 | Max |
| --- | ---: | ---: | ---: | ---: |
| Subsequent asks in the same tab | 31 | 1.712 s | 2.025 s | 2.256 s |
| Subsequent English asks | 15 | 1.712 s | 2.256 s | 2.256 s |
| Roman Urdu asks | 16 | 1.686 s | 1.985 s | 1.985 s |

First Ask took **2.421 s**. This was one sequential browser run, with runtime cold-start state unverified. The change rewrites bounded whole-question paraphrases in process before the existing vector search and confidence checks. It uses the same number of Supabase calls and the same thresholds. The new Cedar badge fixture uses the pilot’s 30-day publication window.

## Protected Preview redeploy evaluation

Once the new Preview is ready, run `node scripts/vercel-visitor-eval.mjs` and load its generated JavaScript in an authenticated Computer Use session. Open the exact Preview home in the authorized Chrome profile and use a separate browser tab for the route probes.

```js
const evaluation = await createVisitorEval(previewTab, visitorEvalPlan);
const result = await evaluation.runAll(probeTab);
nodeRepl.write(result);
if (!result.pass) throw new Error('Protected Preview evaluation failed');
```

If the browser session has a shorter call timeout, use `runNext()` in batches, then call `checkPrivateRoutes(probeTab)` and `summary()`. The runner reads the tracked 16-prompt fixture and sends each prompt to both widgets. It keeps the baseline distinct from the holdouts, checks exact answers and citations, and rejects stale citation text on fallback. The runner uses the existing browser session for authenticated Preview access and requires no application credentials. It is invoked after a redeploy from that session.

### Redeploy results

The [new protected Preview](https://medinexus-widget-staging-qfjjyqtqj-persona-8a22.vercel.app/) passed **32/32** baseline checks, including **16/16** cited answers, **8/8** unsupported fallbacks, and **8/8** tenant-isolation checks.

The holdout set passed **10/14**. Both English citation checks, all four unsupported fallbacks, and all four tenant-isolation checks passed. The four Roman Urdu citation misses returned an uncited fallback.

| Roman Urdu holdout | Missed citation |
| --- | --- |
| Help desk location bata dein? | Cedar and Maple help desks |
| Visitor pass kahan? | Cedar badges |
| Booking counter kahan hai? | Maple appointment desk |

| Browser timing scope | Samples | p50 | p95 |
| --- | ---: | ---: | ---: |
| Subsequent baseline asks | 31 | 1.299 s | 1.819 s |
| Subsequent baseline English asks | 15 | 1.310 s | 1.848 s |
| Baseline Roman Urdu asks | 16 | 1.259 s | 1.611 s |
| Holdout asks | 14 | 1.244 s | 1.360 s |

The first Ask took **2.877 s**. Timing starts immediately before Ask and ends after observing the rendered answer and citation together. This run uses a single DOM read for both values, so measurements include different automation overhead from the earlier run. Runtime cold-start state was unverified. Admin, onboarding, and upload GET probes returned the application’s Not Found response. Public uploads remain disabled.

### Roman Urdu citation regression rerun

The [fixed protected Preview](https://medinexus-widget-staging-hesz5t93i-persona-8a22.vercel.app/) passed **32/32 baseline** and **14/14 former holdout** checks. Cedar and Maple both cited their own help desks for “Help desk location bata dein?”. Cedar retained page 2. “Visitor pass kahan?” cited Cedar badges and fell back on Maple. “Booking counter kahan hai?” cited Maple appointments and fell back on Cedar. All unsupported prompts still returned uncited fallbacks. Admin, onboarding, and upload probes returned the application’s Not Found response.

The three phrases are now covered by full-question normalization and count as regression cases. This rerun gives no independent estimate of accuracy for unseen wording. The change uses the existing confidence checks and the same number of database calls.

| Browser timing scope | Samples | Previous p50 | Current p50 | Previous p95 | Current p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Subsequent baseline asks | 31 | 1.299 s | 1.805 s | 1.819 s | 2.055 s |
| Subsequent baseline English asks | 15 | 1.310 s | 1.777 s | 1.848 s | 2.055 s |
| Baseline Roman Urdu asks | 16 | 1.259 s | 1.805 s | 1.611 s | 2.286 s |
| Former holdout asks | 14 | 1.244 s | 1.767 s | 1.360 s | 2.002 s |

First Ask took **2.429 s**, compared with **2.877 s** previously. Both runs used the same browser timing boundary. The subsequent asks were slower in the rerun. One sequential run per deployment does not establish the cause, and server cold-start state was unverified.

### Independent phrasing on the unchanged Preview

The [independent fixture](visitor-independent-phrasing.json) was frozen before the first browser request. It contains five English and five Roman Urdu prompts, each sent to both tenants. Its pre-run and post-run SHA-256 matched (`7385fa3b3e699ec343df5fc15d2e5664eb3ac510bef86b1060af625e98066301`). Run `node scripts/vercel-visitor-eval.mjs --independent` to append these checks to the existing 46-case plan. The test reused the same protected deployment and did not change retrieval or seed data.

| Suite | Cited | Unsupported fallback | Tenant-isolation fallback | Total |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 16/16 | 8/8 | 8/8 | 32/32 |
| Additional regressions | 6/6 | 4/4 | 4/4 | 14/14 |
| Frozen independent set | 0/8 | 8/8 | 4/4 | 12/20 |

Each language passed 6/10 independent checks. All eight expected citations instead produced the correct-language fallback with an empty citation. The misses covered help desk at both hospitals and each tenant’s exclusive topic (Cedar badges and Maple appointment desk). No unsupported or wrong-tenant question received a cited answer. The admin, onboarding, and upload probes all returned the application’s Not Found response.

| Browser timing scope | Samples | Previous p50 | Repeat p50 | Previous p95 | Repeat p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Subsequent baseline asks | 31 | 1.805 s | 1.354 s | 2.055 s | 1.826 s |
| Additional regression asks | 14 | 1.767 s | 1.371 s | 2.002 s | 2.091 s |
| Frozen independent asks | 20 | — | 2.002 s | — | 2.689 s |
| Frozen independent English asks | 10 | — | 1.818 s | — | 2.481 s |
| Frozen independent Roman Urdu asks | 10 | — | 2.289 s | — | 2.917 s |

First Ask was **2.103 s** (previously **2.429 s**). Baseline p95 improved on the unchanged deployment, while additional-regression p95 rose by 89 ms. Browser timings include automation overhead. The independent set ran after the regressions and mixed new phrasing with a different execution position, so the timing difference cannot be attributed to language or retrieval alone.

### Frozen-phrasing citation regression rerun

The [fixed protected Preview](https://medinexus-widget-staging-ctsnx7hjx-persona-8a22.vercel.app/) passed **66/66** checks with the same prompts and expectations. The full-question normalization rules cover the six answerable English and Roman Urdu prompts that produced eight citation misses. The existing confidence thresholds, tenant scoping, and database call count were retained. The frozen prompts now exercise regression coverage for the phrasing used in the fix.

| Suite | Cited | Unsupported fallback | Tenant-isolation fallback | Total |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 16/16 | 8/8 | 8/8 | 32/32 |
| Additional regressions | 6/6 | 4/4 | 4/4 | 14/14 |
| Frozen phrasing | 8/8 | 8/8 | 4/4 | 20/20 |

Frozen-set citations improved from 0/8 to 8/8, with four per language. Cedar help-desk citations retained page 2. All unsupported and wrong-tenant inquiries returned the expected uncited fallback. Admin, onboarding, and upload probes returned the application’s Not Found response.

| Browser timing scope | Samples | Previous p50 | Fixed p50 | Previous p95 | Fixed p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Subsequent baseline asks | 31 | 1.354 s | 1.691 s | 1.826 s | 2.039 s |
| Additional regression asks | 14 | 1.371 s | 1.756 s | 2.091 s | 2.279 s |
| Frozen-phrasing asks | 20 | 2.002 s | 1.555 s | 2.689 s | 2.151 s |
| Frozen-phrasing English asks | 10 | 1.818 s | 1.492 s | 2.481 s | 1.742 s |
| Frozen-phrasing Roman Urdu asks | 10 | 2.289 s | 1.712 s | 2.917 s | 2.430 s |

First Ask took **2.146 s**, previously **2.103 s**. The frozen set was faster in this run and the two earlier groups were slower. The measurements come from sequential browser runs and include browser automation overhead, which limits attribution to the retrieval change.
