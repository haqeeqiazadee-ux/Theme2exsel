> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Packet B: LLM translation stack for envision-connect.com, EN to nl-NL (and later every EU language)

Lane: R&D T2 sweep (Opus). Checked on: 2026-09-25. Labels: **[V]** = verified this session (URL read, checked 2026-09-25). **[R]** = reported (secondary source, search snippet, or prior knowledge; verify before relying on it). **[E]** = my estimate or arithmetic, with its inputs shown.

---

## 0. Decision summary

1. **Honest verdict: at this volume, translation cost is not the constraint. Quality control is.** Translating all 1.1M words costs under about $200 with any paid option (DeepL, Claude, GPT, Google) and under about $50 of GPU time. What separates the options is how well each one follows a Dutch style guide, a termbase and one register ("u"). Claude does this best. DeepL can do only part of it for Dutch.
2. **Recommended primary translator: Claude Sonnet 5 through the Batch API with prompt caching**, with **Claude Opus 5.5** used to revise segments that score low. Estimated cost is about $17 to $45 for the full 1.1M words and about $10 to $25 for the 600k free-text words **[E, §3]**.
3. **What the RunPod GPU is for:** a single **H100 PCIe 80 GB ($1.99/hr community, $2.89/hr secure) [V]** or **A100 80 GB ($1.19 to $1.59/hr) [V]** running vLLM. It runs:
   - **MetricX-24-hybrid-XXL**, a reference-free quality-estimation model (Apache-2.0) **[V]**;
   - **TranslateGemma-27B** as an independent second draft, used to flag segments where the two drafts disagree. It is the best open-weight model measured for en to nl.
   GPU cost is about $10 to $35 per language run, including setup and retries **[E]**. If the founder wants the GPU to be the *primary* translator, use TranslateGemma-27B. Its limits are a 2K-token input and no system prompt or glossary slot **[V]**, so terms must be enforced after translation.
4. **Paid fallback: DeepL API**, used with a Dutch glossary (supported for nl **[V]**), `formality=prefer_more` (Dutch formality support **[R]**) and a Dutch style-rules list (supported for nl **[V]**). DeepL's `custom_instructions` do **not** support nl **[V]**. Cost is about $170 to $190 for 1.1M words (about 6.8M characters) **[E, pricing R]**.
5. **Quality estimation stack:** MetricX-24 QE (Apache-2.0) as the gate. CometKiwi and xCOMET are **CC-BY-NC-SA, so they need a licence check before commercial use [V]**. On top of that, a Claude LLM-as-judge using a 12-point Dutch nativeness rubric, a glossary and do-not-translate (DNT) regex post-check, and a back-translation spot check.
6. **Human review:**
   - One native nl-NL reviewer reviews 100% of pages/legal, category names and descriptions, templates and UI strings (about 25k words).
   - The same reviewer reviews a stratified sample of about 300 product segments, which gives about ±5.7% at 95% confidence on the defect rate **[E]**.
   - Budget about $2.5k to $4.5k at $0.06 to $0.12 per word for full MT post-editing (MTPE) **[R]**.
   - Run the review in **Weblate** (PO-native; hosted from €114/mo for 160k strings, or free self-hosted **[V]**) or Crowdin (Team plan about $50/mo annual **[R]**).
7. **Biggest lever: translate templates, not instances.** Descriptions are templated. Translate each template skeleton once, with its slots, and each attribute-value vocabulary item once. Then fill the slots. This cuts the roughly 890k words of templated description to perhaps 20k to 60k unique words **[E]**, and it removes inconsistency across products by construction.

---

## 1. Open-weight models for EN to NL (as of September 2026)

### 1.1 What evidence exists for Dutch
- **WMT25 General MT does not include English to Dutch.** The pairs are en-cs, en-et, en-is, en-it, en-ja, en-ko, en-ru, en-bho and others **[V: https://arxiv.org/html/2508.14909v2]**. WMT24 did not include en-nl either **[R]**. So **there is no human (ESA/MQM) evaluation for en to nl.** All Dutch evidence below is automatic metrics on **FLORES-200** and **WMT24++** (WMT24++ includes nl_NL).
- WMT25 overall: Gemini 2.5 Pro was in the top cluster for 14 of 15 human-evaluated pairs **[R: search summary of aclanthology 2025.wmt-1.22]**. Hunyuan-MT-7B won 30 of 31 categories it entered **[R]**. That covers languages other than Dutch.

### 1.2 Head-to-head en to nl numbers from one paper and one harness
Source: EuroLLM-22B Technical Report, Tables 14 and 17, COMET-22, en to xx **[V: https://arxiv.org/pdf/2602.05879, PDF text extracted and nl column read 2026-09-25]**. Higher is better.

| Model (params) | FLORES en to nl | WMT24++ en to nl | Licence | Ollama | Notes |
|---|---|---|---|---|---|
| EuroLLM-22B-Instruct-2512 | **88.8** | **84.4** | Apache-2.0 **[R: HF README]** | No official tag; community has 9B only **[V: ollama.com/search?q=eurollm]** | Needs vLLM. 32K context **[V: HF blog]** |
| Gemma-3-27B-it | 88.7 | **84.4** | Gemma terms | `gemma3:27b` **[R]** | Tied best general model |
| EuroLLM-9B (new) | 88.7 | 84.3 | Apache-2.0 **[R]** | Community only | Very cheap to run |
| Gemma-3-12B | 88.3 | 83.7 | Gemma terms | yes **[R]** | |
| Llama-3.3-70B | 88.2 | 83.5 | Llama community licence | yes **[R]** | 2.6× the size of Gemma-27B and worse. **Reject** |
| Qwen3-30B-A3B | 87.3 | 83.4 | Apache-2.0 | yes **[R]** | |
| Qwen3-32B | 86.9 | 82.5 | Apache-2.0 | yes **[R]** | Qwen is weaker on Dutch. **Reject** as primary |
| Mistral-Small-3.2-24B | 86.9 | 78.8 | Apache-2.0 **[R]** | yes **[R]** | Weakest on WMT24++ nl. **Reject** |

TranslateGemma (Google, released January 2026, built on Gemma 3) **[V: https://arxiv.org/pdf/2601.09012, Table 4; https://huggingface.co/google/translategemma-27b-it]**. Scores are MetricX-24 on WMT24++ en to nl_NL, where **lower is better**:

| Size | TranslateGemma | Gemma 3 baseline |
|---|---|---|
| 27B | **1.67** | 2.48 |
| 12B | 2.01 | 2.82 |
| 4B | 2.84 | 3.87 |

- Average over 55 languages for the 27B model: MetricX 3.09 and COMET 84.4 **[V]**.
- Official Ollama library model `translategemma` (2.4M pulls, 13 tags) **[V: https://ollama.com/search?q=translategemma]**.
- **Limits [V, HF card]:** input context is 2K tokens in total. There is no system role. Content must be exactly one entry with `source_lang_code` and `target_lang_code` (nl-NL is accepted). There is no official glossary or instruction slot. So it cannot take a style guide, few-shot examples or a termbase. All of that has to be enforced after translation.
- Licence: Gemma terms, gated **[V]**.

Tower+ (Unbabel) **[V: https://arxiv.org/html/2506.17080v1; https://huggingface.co/Unbabel/Tower-Plus-72B]**:
- Dutch is supported.
- Tower+ 72B scores WMT24++ xCOMET-XXL **0.8996 for en to nl**, and averages 0.8668 across all pairs. For comparison, GPT-4o-1120 averages 0.8669 and Claude-Sonnet-3.7 averages 0.8641.
- **Licence CC-BY-NC-SA-4.0 [V]**, which is non-commercial, so **it cannot be used for a commercial storefront.** Tower+ 9B is based on Gemma 2 and is probably also NC **[R]**. **Exclude.**

Other models, with little or no Dutch evidence found:
- **Gemma 4:** released 2026-04-02 in E2B, E4B, 26B and 31B sizes, Apache-2.0, 256K context **[R: search summary; ai.google.dev model card not read]**. No en to nl figures found. **Worth a 200-segment bake-off against TranslateGemma-27B.**
- **Aya Expanse 32B:** CC-BY-NC **[R]**. Exclude on licence.
- **Mistral Large 2.x:** Mistral Research Licence **[R]**. Exclude.
- **GPT-OSS-120B/20B:** Apache-2.0 **[R]**. **No en to nl benchmark found.** Do not choose it on reputation alone.
- **Llama 4:** no en to nl figures found.
- **Salamandra (BSC, 2B/7B, Apache-2.0) [R]:** smaller than EuroLLM and no advantage found.
- **Hunyuan-MT-7B / HY-MT1.5-7B (Tencent):** supports 33 languages including Dutch **[R]**. No en to nl figure read.
- **MiLMMT-46 (arXiv 2608.10812, August 2026):** claims better reference-free scores than Seed-X, HY-MT2 and TranslateGemma **[V: abstract only]**. Too new and unaudited. Watch it.

### 1.3 Ranking for this job
1. **TranslateGemma-27B**: best measured en to nl. Use it for raw drafts and as the disagreement detector. It cannot take instructions.
2. **EuroLLM-22B-Instruct** or **Gemma-3-27B / Gemma-4-31B**: best open models that *can* take a system prompt, termbase and few-shot examples. Use one of them if a fully self-hosted, instruction-following primary is required. EuroLLM needs vLLM. Gemma runs under Ollama.
3. Everything else: rejected on Dutch scores or licence.

**Ollama or vLLM:**
- Ollama is fine for interactive testing.
- For batch runs, **use vLLM**: continuous batching, prefix caching for the repeated system prompt, and an OpenAI-compatible API. vLLM 0.30.0 is on PyPI **[V: pip index 2026-09-25]**. Ollama batches poorly: parallelism is capped by `OLLAMA_NUM_PARALLEL` **[R]**.

---

## 2. GPU sizing and cost on RunPod

RunPod on-demand prices **[V: https://www.runpod.io/pricing, 2026-09-25]**:

| GPU | VRAM | Community $/hr | Secure $/hr |
|---|---|---|---|
| H100 PCIe | 80 GB | 1.99 | 2.89 |
| H100 SXM | 80 GB | 2.69 | 3.49 |
| A100 PCIe / SXM | 80 GB | 1.19 / 1.39 | 1.59 |
| RTX Pro 6000 | 96 GB | 1.69 | 2.09 |
| L40S | 48 GB | 0.79 | 1.09 |
| RTX 6000 Ada | 48 GB | 0.74 | 0.84 |
| RTX A6000 | 48 GB | 0.33 | 0.53 |
| RTX 5090 | 32 GB | 0.69 | 0.99 |
| RTX 4090 | 24 GB | 0.34 | 0.74 |

Throughput is **[E]**. Anchor: Gemma 3 27B peaked at 1,490 output tok/s on 2×H100 at 512 input / 256 output tokens **[R: https://medium.com/google-cloud/optimize-gemma-3-inference-vllm-on-gke-...]**. I use conservative single-GPU aggregate batched output rates.

| Setup | Quant / VRAM | GPU | Aggregate output tok/s [E] | Hours for 1.8M output tokens [E] | Hours for 0.98M (600k words) [E] |
|---|---|---|---|---|---|
| A: TranslateGemma-27B (vLLM) | BF16 ~55 GB weights | H100 PCIe 80 GB | ~800 to 1,200 | 0.4 to 0.6 | 0.25 to 0.35 |
| A': TranslateGemma-27B | FP8 ~28 GB | L40S 48 GB | ~300 to 500 | 1.0 to 1.7 | 0.55 to 0.9 |
| B: EuroLLM-22B-Instruct (vLLM) | BF16 ~45 GB | A100 80 GB | ~500 to 800 | 0.6 to 1.0 | 0.35 to 0.55 |
| C: MetricX-24-hybrid-XXL QE (13B, mT5-XXL) | BF16 ~26 GB [R] | shares the H100 / A100 | scoring pass | ~0.5 to 1 | ~0.3 to 0.6 |

**Cost per language [E].** Prompt overhead of about 1.5k tokens × about 15k requests is roughly 22M input tokens. With vLLM prefix caching this is almost free in compute, so wall-clock time is dominated by pod start, the model download (about 55 GB), warm-up, the QE pass and retries. Budget **6 to 12 GPU-hours per full language run**:

| Scope | H100 PCIe community | H100 PCIe secure | A100 80 GB | L40S community |
|---|---|---|---|---|
| 1.1M words | ~$12 to $24 | ~$17 to $35 | ~$7 to $19 | ~$5 to $10 (slower; FP8 only) |
| 600k free-text words | ~$8 to $16 | ~$12 to $23 | ~$5 to $12 | ~$4 to $8 |

- Pure generation for 1.8M tokens is under 1 GPU-hour on an H100. Everything else is overhead.
- Add a RunPod network volume so the model downloads once. Its price was not read this session **[unverified]**.
- If run on Ollama instead of vLLM, aggregate throughput is about 100 to 250 tok/s **[E]**, so 1.8M tokens takes 2 to 5 hours. That is still cheap, but slower.

---

## 3. Paid API alternatives

Assumptions **[E]**:
- 1.1M words ≈ 6.8M source characters (about 6.2 characters per word including spaces).
- The Dutch output is about 7.5M characters.
- Token figures come from the controller: 1.5M input, 1.8M output. Claude 4.7+ tokenizers produce about 30% more tokens **[V: Claude pricing page]**, so I apply ×1.3 for Claude.
- Prompt overhead is about 22M input tokens (static prefix of about 1.5k tokens × about 15k requests). It is cached where the provider supports caching.

| Provider / model | Price basis | 1.1M words [E] | 600k words [E] | Dutch quality reputation |
|---|---|---|---|---|
| **Claude Sonnet 5, Batch + cache** | $1 in / $5 out per MTok (batch); cache read 0.1× **[V: platform.claude.com/docs/en/about-claude/pricing]** | **~$17** with cache, ~$43 without | ~$10 / ~$24 | Strong with a style guide; localises register **[R]** |
| Claude Opus 5.5, Batch + cache | $2 in / $10 out (batch); cache hit 0.05× **[V]** | ~$30 with cache, ~$85 without | ~$17 / ~$47 | Best for revising escalated segments **[R]** |
| GPT-5.5, Batch | $2.50 / $15 per MTok **[V: developers.openai.com/api/docs/pricing]** | ~$87 (no caching assumed) | ~$48 | Strong **[R]** |
| GPT-5.4-mini, Batch | $0.375 / $2.25 **[V]** | ~$13 | ~$7 | Adequate for drafts **[R]** |
| **DeepL API** | Legacy Pro $25/M characters plus a base fee. **Free and Pro can no longer be bought (July 2026).** New plans are Developer (1M characters total, one-off) and Growth (1M/month or 12M/year) **[R: langbly.com, support.deepl.com via search; the DeepL page itself returned 403 / no prices]**. Growth overage about $27.50/M **[R]** | ~$170 to $190 plus plan fee | ~$93 to $102 | Most natural pure-MT engine for European languages **[R]** |
| Google Translate v3 NMT | $20/M characters **[R]** | ~$136 | ~$74 | Fine but literal |
| Google Translation LLM | $10 in + $10 out per M characters **[R]** | ~$143 | ~$78 | |
| Google Adaptive Translation | $25 in + $25 out per M characters **[R]** | ~$358 | ~$195 | Adapts to about 5 to 30k example pairs **[R]** |

**DeepL features for Dutch:**
- Glossary: yes **[V: developers.deepl.com/docs/getting-started/supported-languages]**.
- Style rules: yes **[V]**.
- Single `NL` code with **no nl-NL / nl-BE split** **[V]**.
- `formality` (`more` / `less` / `prefer_*`): Dutch is listed as supported **[R: support.deepl.com formality article, via search snippet; the docs page did not enumerate languages]**. Use `prefer_more` so the request cannot fail.
- `custom_instructions`: **not available for nl**. Only de, en, es, fr, it, ja, ko and zh are supported **[V: developers.deepl.com/docs/api-reference/translate]**.
- `model_type=quality_optimized` exists **[V]**.

**Recommended stack:**
- **Primary:** Claude Sonnet 5 (Batch API, cached system prompt holding the style guide, termbase and few-shot examples). Escalate to Opus 5.5 below the QE threshold.
- **Second draft and QE (GPU):** TranslateGemma-27B plus MetricX-24-XXL on one H100 or A100 pod.
- **Fallback:** DeepL (glossary, `prefer_more`, style rules). Use it if Claude is unavailable, or as a third opinion on segments that are still disputed.
- **Is the GPU worth it?** Not as the main translator at this volume. Claude costs less than $50 per language and follows instructions far better than any open model we can host. The GPU earns its keep in three places:
  1. **Unlimited QE scoring and re-scoring** after every prompt or termbase change, with no per-call cost.
  2. **An independent second draft** from a different model family, used for disagreement detection.
  3. **Bulk regeneration for the next 20+ EU languages.** TranslateGemma covers 55 languages and EuroLLM covers all 24 official EU languages **[V]**.

  One large, cheap bulk use is **re-scoring every re-run with no API cost**. Data residency is not a factor here, because the product data is public.

---

## 4. Quality gates (so the Dutch does not read like machine translation)

### 4a. Automatic quality estimation (reference-free)

| Model | HF id | Licence | Params / VRAM | Use |
|---|---|---|---|---|
| **MetricX-24 hybrid XXL** | `google/metricx-24-hybrid-xxl-v2p6` (also `-bfloat16`) | **Apache-2.0** **[V: github.com/google-research/metricx]** | 13B (mT5-XXL) ~26 GB bf16 **[R]** | **Primary gate.** QE mode supported. Scores 0 to 25, **lower is better** **[V]** |
| MetricX-24 hybrid XL / Large | `google/metricx-24-hybrid-xl-v2p6`, `...-large-v2p6` | Apache-2.0 **[V]** | 3.7B / 1.2B **[R]** | Cheaper pre-filter |
| CometKiwi-22 | `Unbabel/wmt22-cometkiwi-da` | **CC-BY-NC-SA-4.0, gated [V]** | InfoXLM-large (~560M) **[R]** | Score 0 to 1. Covers nl **[V]**. **Non-commercial: licence check needed** |
| CometKiwi-23 XL / XXL | `Unbabel/wmt23-cometkiwi-da-xl` / `-xxl` | Gated, NC **[V/R]** | 3.5B / 10.7B **[V]** | Same licence issue |
| xCOMET-XL / XXL | `Unbabel/XCOMET-XL` | **CC-BY-NC-SA-4.0, gated [V]** | 3.5B **[V]** | Error spans. The COMET repo says it can run without a reference **[V]** |

- Tooling: `unbabel-comet` 2.2.7 on PyPI **[V: pip index]**. MetricX is installed from its GitHub repo (it is not on PyPI).
- **Thresholds [E, calibrate on the human-reviewed pilot]:**
  - MetricX-QE ≤ 2.0: pass.
  - 2.0 to 5.0: Opus 5.5 revision, then re-score.
  - Above 5.0, or MetricX disagreeing with the LLM judge: human queue.
  - Also escalate any segment where the TranslateGemma draft and the Claude draft differ by more than 2 MetricX points.
- Caveat: automatic metrics favour systems that re-rank on the same metric **[V: WMT25 prelim]**. **Never select drafts with the same metric you use to report quality.** Hold out an LLM judge and the human sample.

### 4b. LLM-as-judge rubric for Dutch nativeness
Judge model: Claude Opus 5.5 (batch). It must be a different model from the drafter where possible. The judge returns JSON with a severity for each item (0 none, 1 minor, 2 major, 3 critical). The pass rule is: no critical, at most 1 major.

1. **Register consistency:** "u/uw" throughout (the founder must confirm u versus je). Never mix. No "jij/je" in legal text.
2. **Compound words:** "servergeheugen", not "server geheugen". Hyphen with abbreviations and letter-words: "USB-kabel", "SSD-schijf", "HDMI-poort", "RAM-geheugen" (a recognised tautology; prefer "werkgeheugen").
3. **De/het article errors:** "het geheugen", "de processor", "het moederbord", "de voeding".
4. **Word order:** verb-final in subordinate clauses ("…omdat de server snel **opstart**"), and verb-second in main clauses.
5. **Anglicisms and calques:** "komt met" should be "wordt geleverd met"; "is gebouwd voor" should be "is ontworpen voor"; "features" should be "functies/kenmerken"; watch "support" (keep only where it is IT jargon).
6. **False friends:** eventually≠eventueel, actual≠actueel, control≠controle, consequent≠consequent, "technisch" (Dutch sense), "brutto/netto", "Engelse ziekte" (wrongly split compounds).
7. **Number format:** decimal comma ("2,5 GHz"), thousands dot ("1.000 GB"), "€ 12,50" or "€12,50" (choose one), dates dd-mm-jjjj.
8. **Units:** unchanged values. Space between number and unit. No imperial-to-metric conversion unless the source already gives both.
9. **Casing:** Dutch sentence case in headings and category names ("Server-geheugen en opslag", not "Server Geheugen En Opslag").
10. **nl-NL lexicon, not nl-BE:** "winkelwagen", "mobiele telefoon" (not "gsm"), "bestellen", "btw".
11. **Fidelity:** no added claims, no dropped specifications, identical numbers, and all DNT tokens present.
12. **Fluency:** "would a Dutch B2B IT buyer believe a Dutch company wrote this?" Score 1 to 5, and 3 or below fails.

Deterministic companions:
- **LanguageTool** Dutch rules (self-hosted Java server; open source) **[R]**.
- Hunspell with the OpenTaal nl_NL dictionary **[R]**, for spelling and compound checks.

### 4c. Back-translation
- Back-translate a **5 to 10% sample plus every escalated segment** to English with a *different* model (TranslateGemma nl to en, or DeepL).
- Compare the result with the source using chrF (`sacrebleu` 2.6.0 **[V: pip]**). Compare numbers, units and DNT tokens exactly.
- Use back-translation to detect meaning drift or hallucinated specifications, **not** to judge fluency. Fluent Dutch can back-translate differently.

### 4d. Glossary and termbase enforcement (three layers)
1. **Before translation:** a termbase TSV holds `en_term, nl_term, pos, gender(de/het), forbidden_variants, note`. Examples:
   - `server memory → servergeheugen`
   - `hard drive → harde schijf`
   - `power supply → voeding`
   - `rack mount → rackmontage`

   Inject into the Claude system prompt **only the entries that match the segment**, found by string or lemma match. This keeps the cached prefix stable and the dynamic part small.

   DeepL glossary: nl is supported **[V]**. DeepL glossaries work on exact source matches and inflect poorly **[R]**.
2. **During translation:** mask DNT tokens (brands, models, SKUs/MPNs, part numbers, units) as `⟦T17⟧` placeholders so the model cannot alter them.
3. **After translation:** a regex and lemma checker verifies the following. On any violation, send the segment back to Opus 5.5 with the specific violation, then re-check. Never regex-replace inflected Dutch blindly, because that breaks de/het agreement and plurals.
   - Every termbase source hit has its approved target (lemma match via a simple Dutch suffix list or spaCy `nl_core_news_md` **[R]**).
   - No forbidden variant appears.
   - Every placeholder round-trips.
   - Numbers are equal as multisets.

### 4e. Human native review

**Sourcing [R]:**
- ProZ.com: filter EN>NL, IT/computers (hardware) specialisation, native nl-NL, and a CAT-tool skill. ProZ blocked automated reads (403), so no rates were read.
- Upwork (Dutch localisation freelancers).
- Smartcat marketplace: only from the Accelerate plan at $24k/yr **[V]**, which is too expensive for this.

**Rates [R: chatscontrol.com, weglot.com, 2026]:**

| Work | Rate per word |
|---|---|
| Light MT post-editing | $0.03 to $0.08 |
| Full MT post-editing | $0.06 to $0.12 |
| Human translation | $0.10 to $0.25 |

- Monolingual review or proofreading usually runs at about 30 to 50% of the translation rate, or €30 to €50/hr **[E]**. EN>NL generally sits mid-range among EU pairs **[R]**.
- Run a **paid test** first: 500 words, identical for every candidate, scored against the rubric in §4b.

**Sampling plan [E]:**
- **100% review:** pages and legal (~13k words), category names and descriptions (~5.9k), template skeletons (~2 to 10k), UI and email strings not already covered by the official WordPress/WooCommerce nl_NL language packs, plus attribute-value vocabulary. Total about 25 to 35k words, about $2k to $3.5k at full MTPE.
- **Legal pages should be localised, not just translated.** Dutch consumer and B2B law, returns and withdrawal wording, and the Dutch KvK/BTW display need a Dutch legal check. That is outside this packet and should be flagged to the founder.
- **Product free text:** a stratified random sample of **n ≈ 300 segments** (stratified by category group × template × QE band). That gives about ±5.7% at 95% confidence on the defect rate. Cost about $300 to $600.
- **Acceptance:** major-defect rate ≤ 3%. If it fails, find the root cause (prompt, termbase or template), fix it, re-run only the affected cohort, and draw a fresh sample.
- **Plus 100%** of segments in the "human queue" band from 4a. Expect 2 to 5% **[E]**.

**Where reviewers work:** the tool must accept offline LLM output as "translated, needs review" and give reviewers translation memory (TM), a glossary and QA checks.

| Tool | Price | Notes |
|---|---|---|
| **Weblate** | Hosted: €47/mo (10k strings), €114/mo (160k), €193/mo (640k). Self-hosted: free, with support plans €53 or €106/mo **[V: weblate.org/en/hosting]** | PO-native. Supports glossary, TM, a review workflow and "needs editing" flags **[R]**. **Recommended:** cheapest, and it fits .po files and CSV |
| Crowdin | Team plan about $50/mo annual (50k hosted words) or about $179/mo monthly **[R: costbench/search snippet]** | Accepts uploaded existing translations. Proofreading step, TM, glossary **[R]** |
| Lokalise | Explorer $149/mo, Growth $379/mo **[V: lokalise.com/pricing]** | |
| Smartcat | Adapt $1,200/yr (100k Smartwords) **[V]** | TM is free on every tier **[V]** |
| Phrase | Not read | |

- Import format: **XLIFF 1.2 with `state="needs-review-translation"`** or PO with `#, fuzzy` flags. Reviewers then confirm or edit, and the pipeline pulls the approved strings back into its TM.

---

## 5. Pipeline design (re-runnable, Python, files on disk, receipts)

```
envision-i18n/
  config/  style_nl-NL.md  termbase.tsv  dnt_patterns.yaml  fewshot_nl-NL.jsonl  qe_thresholds.yaml
  runs/<lang>/<run_id>/ 01_extract/ 02_segments/ 03_mt/ 04_qe/ 05_review/ 06_assemble/ receipt.json
  tm/tm.sqlite            # key = sha256(norm_source | context | lang | style_ver | termbase_ver)
  scripts/ extract.py segment.py mask.py translate.py qe.py judge.py termcheck.py export_review.py import_review.py assemble.py
```

Stages. Each stage writes one receipt line with counts, hashes, cost and duration.

1. **Extract** (WooCommerce REST API, or a DB dump, read-only):
   - Pages, categories, attribute terms and product fields.
   - Theme and plugin .po/.pot files via `polib` 1.2.0 **[V: pip]**.
   - **Separate the templates:** detect description templates by diffing products, turn them into skeletons with `{slot}` markers, and store slot values separately.
   - Download the official WordPress/WooCommerce nl_NL language packs. Do not re-translate core strings.
2. **Segment:**
   - Sentence split with `sentencex` 1.0.31 **[V: pip]** (supports nl), or keep whole short fields.
   - Parse HTML with `lxml` 6.1.3 **[V]**, translating text nodes only.
   - Protect shortcodes `[...]`, `{{…}}`, `%s`, `%1$s`, `&nbsp;` and URLs.
3. **Mask:**
   - DNT substitution to `⟦Tn⟧`, driven by brand list (192), model/SKU/MPN regex, units, numbers with units, and part numbers.
   - Store the mask map per segment.
4. **Termbase lookup:** attach only the termbase entries that match each segment.
5. **TM lookup:** exact hash hits skip MT. Close matches (≥ 95% fuzzy) are sent as context. **A re-run only translates changed segments. Language N+1 reuses everything except the target-specific config files.**
6. **Translate:**
   - `anthropic` SDK 1.8.0 **[V: pip]**, Message Batches API with `cache_control` on the system prompt (style guide, few-shot examples, output JSON schema).
   - Group about 20 to 40 short segments per request as JSON to amortise overhead. Each response returns `{id: target}`.
   - Second draft: TranslateGemma via the vLLM OpenAI-compatible endpoint (`openai` 3.19.2 client **[V: pip]**).
   - Fallback: `deepl` 1.32.0 **[V: pip]** with `glossary`, `formality="prefer_more"` and `tag_handling="html"`.
7. **Unmask and validate:** every placeholder, HTML tag and printf variable must round-trip exactly (`translate-toolkit` 3.20.0 has pofilter checks for printf, xmltags and numbers **[R]**). A failure is re-translated. It is never patched.
8. **QE:** MetricX-24-XXL QE on the GPU, plus CometKiwi only if its licence is cleared. Then compute the disagreement between the two drafts.
9. **Judge:** the §4b rubric on escalated segments plus a random 5%. Opus 5.5 revises segments that fail. Maximum 2 cycles, then the segment goes to the human queue.
10. **Term check:** the §4d post-check.
11. **Export for review:** XLIFF or PO to Weblate or Crowdin. Import the approved strings and write them to the TM.
12. **Assemble:**
    - `.po` compiled to `.mo` (`polib` `save_as_mofile`).
    - A product CSV or XLIFF in the shape the multilingual plugin expects (WPML XLIFF, or Polylang / TranslatePress CSV or REST; the plugin choice belongs to another packet).
    - Templates filled: translated skeleton plus translated slot values.
    - Enforce length budgets for UI strings, titles and meta descriptions (title ≤ 60 characters, meta ≤ 155, menu labels at most about 1.3× the source).
13. **Import:** first to a staging site, then a link and render check, then production. Receipt: segment counts per state, cost per provider, QE distribution, defect-sample result.

Library versions from `pip index versions` on 2026-09-25 **[V]**:

| Library | Version |
|---|---|
| polib | 1.2.0 |
| translate-toolkit | 3.20.0 |
| unbabel-comet | 2.2.7 |
| sacrebleu | 2.6.0 |
| sacremoses | 0.2.0 (not needed) |
| sentencex | 1.0.31 |
| vllm | 0.30.0 |
| ctranslate2 | 4.8.2 (not needed; it is for encoder-decoder NMT models, not these LLMs) |
| deepl | 1.32.0 |
| anthropic | 1.8.0 |
| openai | 3.19.2 |
| lxml | 6.1.3 |
| sentencepiece | 0.2.2 |

Python interpreter: C:/Python314/python.exe, following the project memory note.

---

## 6. AVOID list (failure modes)

1. **Translating DNT tokens:** brand names (for example "Seagate IronWolf"), model numbers, SKU/MPN/EAN and part codes ("DDR5-4800", "PCIe 4.0 x4", "1U"). Mask them. Do not rely on the prompt.
2. **Unit or number mutation:** converting inches to cm, rounding, changing "1TB" to "1 TB" inconsistently, or GB to GiB. Keep values and add a space only per the style rule. Do a numeric multiset check.
3. **HTML, shortcode or Gutenberg-block corruption:** broken `<!-- wp:... -->` comments, translated `class=` attributes, lost `&nbsp;`, reordered inline tags. Translate text nodes only and validate the DOM.
4. **.po placeholder breakage:** `%s`, `%1$s`, `%d`, `{name}`, plural forms (Dutch has `nplurals=2; plural=(n != 1)`) and `msgctxt`. Run pofilter printf checks.
5. **Length-bound UI strings** breaking the layout (buttons, menus, badges). Dutch runs about 10 to 30% longer than English **[R]**. Set length budgets and render-check on staging.
6. **Hallucinated specifications:** the LLM "improves" the copy with claims not in the source (warranty years, compatibility). Prompt for strict fidelity, plus back-translation and a number check.
7. **nl-NL / nl-BE mixing:** "gsm", "winkelmandje", "gelieve", "u kan" (Belgian) versus "u kunt" (NL). Use the WordPress locale `nl_NL`. DeepL has no variant split **[V]**, so post-check the lexicon.
8. **u/je mixing** across pages, emails and product text. Take one founder decision, apply it everywhere, and let the judge enforce it.
9. **English title case and anglicised compound splitting** ("Engelse ziekte"): the "Server Geheugen" pattern.
10. **Non-commercial licences in production:** Tower+, CometKiwi, xCOMET and Aya are **NC [V/R]**. Clear the licence or use Apache-2.0 alternatives (MetricX-24, EuroLLM, Gemma 4).
11. **Metric overfitting:** choosing drafts by MetricX and then reporting MetricX. Hold out the judge and the human sample.
12. **Re-translating unchanged text on every run**, which creates churn and inconsistency. TM hash keys must include the style and termbase versions, so that a deliberate change re-runs only the affected segments.
13. **Translating per product instance instead of per template:** thousands of slightly different renderings of the same sentence.
14. **TranslateGemma context overflow:** the 2K-token input limit **[V]**. Chunk long descriptions per paragraph. Never send a whole page.
15. **Ollama for a bulk batch run:** it underuses the GPU. Use vLLM. Also make sure the pod stops when the run ends, because an idle H100 costs about $48/day on community pricing.
16. **Trusting DeepL `custom_instructions` for Dutch:** not supported **[V]**. Use style rules and a glossary instead.

---

## Sources (checked 2026-09-25)
- EuroLLM-22B tech report: https://arxiv.org/pdf/2602.05879 (Tables 14 and 17, nl column); https://huggingface.co/blog/eurollm-team/eurollm-22b
- TranslateGemma: https://arxiv.org/pdf/2601.09012 (Table 4, en→nl_NL); https://huggingface.co/google/translategemma-27b-it; https://huggingface.co/google/translategemma-4b-it; https://ollama.com/search?q=translategemma
- Tower+: https://arxiv.org/html/2506.17080v1; https://huggingface.co/Unbabel/Tower-Plus-72B
- WMT25 preliminary ranking: https://arxiv.org/html/2508.14909v2
- MiLMMT-46: https://arxiv.org/abs/2608.10812
- RunPod: https://www.runpod.io/pricing
- Claude: https://platform.claude.com/docs/en/about-claude/pricing
- OpenAI: https://developers.openai.com/api/docs/pricing
- DeepL: https://developers.deepl.com/docs/getting-started/supported-languages; https://developers.deepl.com/docs/api-reference/translate; plan change reported by https://langbly.com/blog/deepl-api-pricing-guide/ and https://www.buildmvpfast.com/api-costs/translation
- Google Translate prices (reported): https://www.buildmvpfast.com/api-costs/translation and search summaries of cloud.google.com/products/translate/pricing
- QE: https://github.com/google-research/metricx; https://huggingface.co/Unbabel/wmt22-cometkiwi-da; https://huggingface.co/Unbabel/XCOMET-XL; https://github.com/Unbabel/COMET
- CAT tools: https://weblate.org/en/hosting/; https://lokalise.com/pricing; https://www.smartcat.com/pricing/; Crowdin (reported) https://costbench.com/software/localization/crowdin/
- MTPE rates (reported): https://chatscontrol.com/blog/mtpe-rates-pricing-models-agencies; https://www.weglot.com/blog/machine-translation-post-editing-rates
- Could not verify: DeepL live price table (403 / not rendered), Google Translate live price page (truncated), ProZ rates (403), RunPod network-volume price, and any en→nl human evaluation (none exists in WMT24/25).
