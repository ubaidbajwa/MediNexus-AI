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
