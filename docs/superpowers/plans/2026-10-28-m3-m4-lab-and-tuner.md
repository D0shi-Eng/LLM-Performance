# M3 + M4 — مختبر الأداء والضبط التلقائي: خطة التنفيذ

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use `- [ ]`.

**Goal:** قياس عادل وقابل للتكرار لسرعة الخادم (TTFT، سرعة الطلب، سرعة التوليد)، حفظ النتائج، مقارنة بحكم صادق، ثم ضبط تلقائي يقترح أسرع إعداد يتسع في الذاكرة.

**Spec:** `docs/superpowers/specs/2026-10-28-llm-performance-studio-design.md` القسم 4.

## Global Constraints
- كل قيود M1/M2 سارية. القياس والضبط لا يعملان أثناء استدلال آخر (الشروط أدناه).
- القياس على خادم خارجي مسموح (طلبات `/completion` و`/tokenize`) لأنه إجراء صريح من المستخدم؛ الضبط يتطلب خادمًا مملوكًا.
- النتائج في `%LOCALAPPDATA%\LLMPerf\results.db` (SQLite).

## Rulings مسبقة
- **R4:** الطلب يُبنى كمصفوفة رموز (token ids) من `/tokenize` لكلمة ثابتة مكررة N مرة، فيكون طوله دقيقًا. `cache_prompt=false`، `temperature=0`، `seed=42`، `ignore_eos=true`.
- **R5:** TTFT = `timings.prompt_ms` من الخادم (زمن معالجة الطلب)، ويُعرض بهذا الاسم الصريح ولا يُدّعى أنه زمن الشبكة.
- **R6:** الحالات التي يتجاوز فيها `prompt + gen` سعة السياق تُستبعد تلقائيًا مع ذكرها في النتيجة.
- **R7:** الضبط يقيس حالة واحدة (طلب 4096، توليد 128، 3 تكرارات) لكل مرشح حتى لا يطول (~40 ث للمرشح).

## Tasks
1. **domain/bench.py** — `BenchCase(prompt_tokens, gen_tokens)`، `DEFAULT_CASES = (512,256),(4096,256),(16384,256)`، `cases_for(n_ctx, cases)`; `IterationMetrics(ttft_ms, prompt_tps, gen_tps)`; `Summary(median, p10, p90)` + `summarize(values)` (استيفاء خطي)؛ `EnvFingerprint(gpu_name, driver, build, profile_hash, ram_mhz, power_plan)` + `fingerprint_mismatches(a, b, varied={"profile_hash"}) -> list[str]`؛ `verdict(before, after, higher_is_better) -> "improved"|"regressed"|"no_difference"` (لا تداخل بين p10–p90).
   اختبارات: الوسيط والمئينات لخمس قيم؛ تداخل → no_difference؛ TTFT أقل = تحسن؛ اختلاف التعريف يظهر في mismatches؛ استبعاد الحالات فوق السياق.
2. **adapters/bench_client.py** — `CompletionClient(base_url, client)`: `token_ids(n) -> list[int]` (via `/tokenize`)، `run(prompt_ids, n_predict) -> IterationMetrics` (via `/completion` + `timings`)؛ أخطاء الشبكة → `BenchError("bench.server_unreachable")`.
3. **adapters/env_probe.py** — `probe_environment(build, profile_hash) -> EnvFingerprint`: NVML (اسم + تعريف)، `Get-CimInstance Win32_PhysicalMemory` (ConfiguredClockSpeed)، `powercfg /getactivescheme` (GUID). كل قراءة تفشل → `"unknown"`.
4. **adapters/results_store.py** — `ResultsStore(path)`: `save(run) -> int`، `list(limit=50) -> list[BenchRun]`، `get(id) -> BenchRun`. `BenchRun` يحمل: الهوية، الحالة، التكرارات، الملخص، البصمة، الحرارة بداية/نهاية، أسباب الخفض، الحالات المستبعدة.
5. **services/bench_lab.py** — `BenchLab(...)`: `async run(request) -> BenchRun` مع: خادم جاهز وخامل، حرارة < 50°C (انتظار حتى 120 ث وإلا `bench.gpu_hot`)، تسخين مُهمل + N تكرار، تجميع أسباب الخفض، إلغاء عبر `cancel()` (يُربط بـ ThermalGuard)، أحداث تقدم `bench.progress`. وظيفة واحدة في كل لحظة (`bench.busy`).
6. **API + WS** — `POST /api/bench/run`، `POST /api/bench/cancel`، `GET /api/bench/runs`، `GET /api/bench/runs/{id}`، `GET /api/bench/compare?a=&b=` (mismatches + حكم لكل مقياس لكل حالة)؛ حدث `bench.progress`.
7. **UI Lab page** — تشغيل (الهدف، التكرارات)، تقدم حي، جدول النتائج، مقارنة نتيجتين بحكم ملوّن وتحذير عدم قابلية المقارنة.
8. **M4 services/tuner.py** — `candidates(base)` (ctx × KV × ub)، تصفية بـ FitService، تجربة أفضل 4 فعليًا (تشغيل مملوك → قياس R7 → قياس VRAM الفعلي → إيقاف)، إلغاء عند تنبيه حراري، ترتيب بسرعة التوليد؛ `apply(candidate)` يحفظ نسخة جديدة. API `POST /api/tune/run`، `GET /api/tune/status`، `POST /api/tune/apply`. واجهة: قسم "الضبط التلقائي" في صفحة المختبر.
9. **تحقق حقيقي** (الكرت خامل): قياس Bonsai بـ q4_0 مقابل q8_0 وحكم المقارنة؛ تشغيل الضبط على Bonsai.
