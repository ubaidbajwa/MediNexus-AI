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

### Three-hospital evaluation with Birch

The [protected Preview](https://medinexus-widget-staging-a52u73ssd-persona-8a22.vercel.app/) includes a third fictional tenant. The active [Birch notice](fixtures/birch-visitor-notice.txt) places its help desk by the garden courtyard and its shuttle pickup at the north gate. The [expired notice](fixtures/birch-archived-notice.txt) contains the cloakroom location. Both plain-text notices use section citations. The notices and [eight bilingual prompts](visitor-birch-phrasing.json) were frozen before the first test using the following SHA-256 hashes.

| File | SHA-256 |
| --- | --- |
| `birch-visitor-notice.txt` | `e80008c791b054a7868cc64e5bf85ead4d3acca7d223398a2f935363bcb3c976` |
| `birch-archived-notice.txt` | `d5e5e85355829108afd0c2ab9281b09f0c032cb98d72bb2fafeded51286fa861` |
| `visitor-birch-phrasing.json` | `198d8b19cab34b42af8da956dbb1ccb2fe26c32f958105edbce3e735215c055a` |

Run `node scripts/vercel-visitor-eval.mjs --birch` to generate the 90-case plan. That option retains the original 66 cases and appends eight questions sent to each of the three tenant widgets.

| Suite | Cited | Unsupported fallback | Tenant-isolation fallback | Total |
| --- | ---: | ---: | ---: | ---: |
| Existing regressions | 30/30 | 20/20 | 16/16 | 66/66 |
| New frozen cases | 5/9 | 9/9 | 6/6 | 20/24 |

The new set passed 12/12 in English and 8/12 in Roman Urdu. “Help desk kidhar milega?” fell back on all three tenants, and “Shuttle pickup kahan se hai?” fell back on Birch. The original expectations were preserved. Two separate Birch control questions returned the approved Roman Urdu wording with the correct notice and section from the same catalog. Cedar’s existing page 2 citation remained intact.

Supabase migration `20261228201535_birch_visitor_fixtures.sql` added the two source versions to the existing restricted search. Search returned each tenant’s own titles only, returned nothing for an unknown tenant, and excluded Birch’s expired cloakroom notice. RPC execution remained service-role only. The browser visitor routes for admin, onboarding, and upload returned Not Found, and the local upload POST check returned 404.

### Multilingual E5 Preview comparison

The [E5 Preview](https://medinexus-widget-staging-kgi2t2w8c-persona-8a22.vercel.app/) compares contextual similarity within the existing bounded tenant-specific Supabase candidate set when concept retrieval abstains. The service retains approved answer wording, original citations, confidence thresholds, and one database search per question. The CPU model runs in-process and no external inference API receives visitor questions.

The deployment uses the official INT8 ONNX model and tokenizer at the [pinned upstream revision](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3/onnx). The isolated Preview build promotes the three existing locked CPU extras to runtime dependencies, selects `staging_e5:app`, and runs `python deploy/visitor/provision_e5.py` through `[tool.vercel.scripts]`. The download and runtime loader both verify the artifact sizes and hashes. The normal application dependency configuration is unchanged.

The [new semantic fixture](visitor-semantic-phrasing.json) was frozen before evaluation (SHA-256 `d036187633281f84a02af2b08a460f61e12405b4ebf1104ce08f3c6ab64b570b`). The same eight prompts were sent to each of three tenants on both protected deployments. `node scripts/vercel-visitor-eval.mjs --semantic` emits the existing and new suites. Full local replay against the known synthetic passages and real INT8 model passed 112/114, including all 66 existing regressions. This local run used a fixture-backed catalog. The hosted comparison below covers the 24 new cases.

| Outcome | Previous hosted Preview | E5 hosted Preview |
| --- | ---: | ---: |
| Exact cited answers | 0/8 | 6/8 |
| Unsupported-question fallback | 12/12 | 12/12 |
| Cross-tenant fallback | 4/4 | 4/4 |
| Total | 16/24 | 22/24 |
| Browser Ask-to-answer p50 | 1.687 s | 1.672 s |
| Browser Ask-to-answer p95 | 1.938 s | 2.126 s |

Both remaining misses came from the same broad English wayfinding question on Maple and Birch. All four answerable Roman Urdu cases passed. The initial unguarded local E5 candidate gave unrelated citations. The final candidate preserves explicit shuttle, archive and clinical scope terms during semantic fallback and retained the existing confidence checks. This is a small synthetic diagnostic set exercised during development. Generalization still requires independent acceptance data. Browser timings are sequential, include automation overhead, and do not establish load capacity. Admin, onboarding and upload returned the application's Not Found response.

### English wayfinding regression rerun

The [updated protected Preview](https://medinexus-widget-staging-er768ylvr-persona-8a22.vercel.app/) passed **24/24 semantic checks** and **66/66 earlier regressions**. The wayfinding question cited the Maple and Birch help desks. All 12 unsupported semantic cases and all four tenant-isolation semantic cases still returned the expected uncited fallback.

If ordinary English retrieval abstains, the existing E5 confidence rules may
rescore the help-desk passage with a reusable visitor-information and
wayfinding description. That text is ranking context. Answers and citations
still come from the original notices. The fallback retains explicit request
scope, including wheelchair services. Confidence thresholds are unchanged.

The real-model local fixture replay passed **114/114** checks. The browser run
covered the requested 90 checks on the protected deployment. Semantic browser
p50/p95 were **1.637/2.416 s**, compared with **1.672/2.126 s** on the prior E5
Preview. The sequential timings do not isolate the cost of rescoring. Admin,
onboarding and upload routes returned the application's Not Found response.

### Bounded concurrent visitor rehearsal

The unchanged [protected E5 Preview](https://medinexus-widget-staging-er768ylvr-persona-8a22.vercel.app/)
was exercised from 2026-12-28 21:34:59 to 21:37:07 UTC using authenticated
Chrome and synthetic prompts. The pre-set cap was 38 submissions, three per
burst, with at least four seconds after each batch. Stop conditions were
an 8-second answer deadline, any browser/API error, or mismatched answer or
citation. Two warm-ups preceded six solo Birch requests and alternating
triplets with two Birch workers or two Cedar workers. The same Birch shuttle
query and approved Roman Urdu wording were used for the target throughout.

| Condition | Birch target samples | Target p50 | Target p95 | All samples | All p50 | All p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Birch alone | 6 | 1.588 s | 2.477 s | 6 | 1.588 s | 2.477 s |
| Birch with two Birch workers | 5 | 2.105 s | 2.334 s | 15 | 2.065 s | 2.419 s |
| Birch with two Cedar workers | 5 | 2.205 s | 2.288 s | 15 | 1.922 s | 2.288 s |

All **38/38** submissions, including warm-ups, rendered the expected
tenant-specific cited answer. There were zero browser timeouts and no observed
429 or 5xx signals in the widget or browser logs. Vercel runtime warning and
error logs returned no entries for the measured window. The request-status
aggregate requires Observability Plus and was unavailable on the existing
plan. Admin, onboarding and upload route probes still returned Not Found.

The mixed burst raised Birch p50 by 617 ms versus solo and by 100 ms versus
same-tenant bursts. All three click acknowledgements preceded the first observed
answer in each burst, with acknowledgement spans of 68–648 ms. This measures
overlap from the browser and does not verify server-side concurrency. p95 uses
nearest rank, which is the maximum for these sample sizes. Browser automation
overhead and the small sample limit conclusions about tenant contention and
production capacity.
