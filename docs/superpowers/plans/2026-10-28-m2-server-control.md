# M2 — ملفات الإعدادات والتشغيل والحماية الحرارية: خطة التنفيذ

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** تشغيل llama-server وإيقافه من ملفات إعدادات TOML بنقرة، مع قفل "نموذج كبير واحد"، وتقدير VRAM قبل التشغيل، وحماية حرارية تلقائية، وإشعارات بالعربية/الإنجليزية، وصفحات النماذج والسجلات والإعدادات.

**Architecture:** المجال يضيف `ModelProfile` و`CommandBuilder` و`VramFitEstimator` و`ThermalPolicy` (نقية). المحوّلات تضيف قارئ GGUF للبيانات الوصفية فقط، ومخزن ملفات TOML بإصدارات، وتشغيل العمليات داخل Windows Job Object، ومسح عمليات llama-server الجارية، ومُشعِر. الخدمات تضيف `ServerSupervisor` و`ThermalGuard`. المسبار يصبح قابلًا للتحويل بين الخادم الخارجي والمملوك.

**Tech Stack:** كما في M1 + `pywin32` (Job Object) + `tomli-w` (كتابة TOML)؛ `tomllib` من المكتبة القياسية للقراءة.

**Spec:** `docs/superpowers/specs/2026-10-28-llm-performance-studio-design.md` (الأقسام 2، 3-أوامر التحكم، 5، 7، 9-M2)

## Global Constraints

- كل قيود M1 سارية (الطبقات، التعليقات بالعربية، الأمان، العزل، TDD، التغطية ≥ 90% للمجال والخدمات).
- الأداة **لا توقف ولا تعدّل خادمًا لم تشغّله**؛ ولا تعدّل ملفات Bonsai.
- ملفات الإعدادات في `%LOCALAPPDATA%\LLMPerf\profiles\<id>\v<N>.toml`؛ لا تُحذف نسخة قديمة أبدًا.
- مفاتيح `[flags]` هي الخيارات حرفيًا مع الشرطات (`"-ngl" = 99`، `"--cache-type-k" = "q4_0"`)؛ `true` = خيار بلا قيمة؛ `false` = يُحذف.
- عتبات الحرارة: تحذير 75°C، إيقاف 80°C، 5 عيّنات متتالية؛ أعلى قيمة مسموحة للإيقاف 85°C.
- هامش VRAM: 1024 MB.
- الإيقاف: `TerminateProcess` عبر Job Object ثم انتظار حتى 10 ثوانٍ (انظر Ruling R1).

## Rulings مسبقة (تخالف نص المواصفات حرفيًا)

- **R1:** المواصفات تقول "إيقاف لطيف ثم قسري بعد 10 ثوانٍ". إرسال CTRL_BREAK لعملية بلا كونسول غير ممكن على ويندوز، وllama-server لا يملك نقطة إيقاف HTTP ولا حالة يحتاج حفظها. القرار: إنهاء مباشر + انتظار الخروج حتى 10 ثوانٍ. التكلفة إن كان خطأ: لا شيء ملموس.
- **R2:** قارئ GGUF مكتوب يدويًا (الرأس + البيانات الوصفية فقط) بدل مكتبة `gguf`، لأن مكتبة `gguf` تفشل على أنواع التكميم المخصصة مثل `PQ2_0` عند قراءة معلومات الموترات.
- **R3:** مفاتيح `[flags]` بالشرطات حرفيًا (تعديل على مثال المواصفات) لأن llama-server يخلط بين `-c` و`--ctx-size`، والحرفية تمنع أي غموض في التحويل.

## Review Focus

1. **أمر Bonsai فيه قيمة نصية بمسافات وعلامات** (`--reasoning-budget-message "Finish this deliberation. ..."`) → يُستورد ويُعاد بناؤه حرفيًا. Task 1 `test_roundtrip_bonsai_command`.
2. **قيمة سالبة لخيار** (`--seed -1`) → تُعامل قيمة لا خيارًا. Task 1 `test_negative_value_is_value`.
3. **خادم خارجي يعمل والمستخدم يضغط تشغيل** → رفض برمز `server.busy_external` دون لمس الخارجي. Task 6 `test_start_refused_when_external_running`.
4. **الخادم المملوك يتعطل أثناء التحميل** → حالة `error` + آخر 200 سطر، وتحرير القفل. Task 6 `test_crash_during_loading_releases_lock`.
5. **قراءة NVML تفشل بينما الخادم المملوك يعمل** → ThermalGuard لا يوقف الخادم (لا دليل على حرارة)، لكنه يمنع تشغيلًا جديدًا ويُصدر تنبيه `thermal.sensor_lost`. Task 7 `test_sensor_loss_alerts_without_stopping`.

---

### Task 1: ModelProfile + CommandBuilder + استيراد أمر قائم

**Files:** Create `llmperf/domain/profile.py`؛ Test `tests/domain/test_profile.py`

**Interfaces — Produces:**
- `FlagValue = bool | int | float | str`
- `@dataclass(frozen=True) ModelProfile(id: str, version: int, binary: Path, model: Path, mmproj: Path | None, host: str, port: int, load_timeout_s: int, flags: Mapping[str, FlagValue])`
- `build_argv(p: ModelProfile) -> list[str]` — الترتيب: `binary, -m model, [--mmproj mmproj], --host, host, --port, port`، ثم الخيارات بترتيب إدخالها.
- `parse_command(argv: Sequence[str], profile_id: str) -> ModelProfile` — يستخرج `-m/--model`، `--mmproj`، `--host` (افتراضي `127.0.0.1`)، `--port` (افتراضي 8080)؛ الباقي إلى `flags`. الرمز الذي يبدأ بـ`-` ويليه رمز لا يبدأ بـ`-` أو يبدأ بـ`-` وهو رقم → زوج قيمة؛ وإلا علم منطقي `True`. القيم: `int` ثم `float` ثم `str`.
- `with_flag(p, key, value | None) -> ModelProfile` (None يحذف المفتاح، والإصدار لا يتغير هنا).
- `profile_hash(p) -> str` — sha256 مختصر (12 حرفًا) على argv؛ يُستخدم في بصمة القياس (M3).

- [ ] اختبارات فاشلة: `test_roundtrip_bonsai_command` (أمر Bonsai الكامل من فحص 2026-10-28 → `build_argv(parse_command(argv)) == argv` بعد إضافة `--host/--port` في موضعيهما الأصليين حرفيًا كما هما)، `test_negative_value_is_value`، `test_boolean_flag`، `test_false_flag_omitted`، `test_profile_hash_stable_and_sensitive`.
- [ ] تنفيذ → نجاح → commit `feat(domain): model profile, argv builder and command import`

### Task 2: قارئ GGUF + VramFitEstimator

**Files:** Create `llmperf/adapters/gguf_reader.py`، `llmperf/domain/vram.py`؛ Test `tests/adapters/test_gguf_reader.py` (ملف GGUF صغير يُبنى في الاختبار)، `tests/domain/test_vram.py`

**Interfaces — Produces:**
- `read_gguf_metadata(path: Path) -> dict[str, object]` — يقرأ الرأس (`GGUF`، الإصدار 3) وأزواج المفتاح/القيمة فقط؛ يدعم أنواع القيم 0–12 والمصفوفات (يتخطى عناصر المصفوفات الكبيرة > 64 بقراءتها دون تخزين). خطأ في التنسيق → `GgufError`.
- `@dataclass(frozen=True) ModelGeometry(n_layers: int, n_kv_heads: int, head_dim_k: int, head_dim_v: int, n_attention_layers: int)` و`geometry_from_metadata(meta) -> ModelGeometry` — يقرأ `<arch>.block_count`، `<arch>.attention.head_count_kv` (رقم أو مصفوفة → الحد الأقصى، وعدد غير الأصفار = طبقات الانتباه)، `<arch>.attention.key_length`/`value_length` وإلا `embedding_length / head_count`؛ و`<arch>.full_attention_interval` إن وُجد يقسم الطبقات.
- `KV_BYTES = {"f16": 2.0, "q8_0": 34/32, "q4_0": 18/32}`
- `@dataclass(frozen=True) VramEstimate(weights_mb: int, mmproj_mb: int, kv_mb: int, overhead_mb: int, total_mb: int)`
- `estimate_vram(geo, model_bytes, mmproj_bytes, n_ctx, n_parallel, kv_k, kv_v, mmproj_on_gpu) -> VramEstimate` — `kv = n_attention_layers * n_ctx * n_kv_heads * (head_dim_k*b(kv_k) + head_dim_v*b(kv_v))`؛ `overhead_mb = 512`.
- `fits(estimate, total_mb, other_used_mb, headroom_mb=1024) -> bool`

- [ ] اختبارات: رأس خاطئ → `GgufError`؛ قراءة مفتاحين ومصفوفة؛ `test_kv_size_q4_vs_q8` (قيمة محسوبة يدويًا)؛ `test_hybrid_interval_reduces_kv`؛ `test_fits_respects_headroom`.
- [ ] اختبار عتاد يدوي (`hardware`): قراءة بيانات `Ternary-Bonsai-2-27B-PQ2_0.gguf` دون استثناء.
- [ ] commit `feat: GGUF metadata reader and VRAM fit estimator`

### Task 3: مخزن ملفات الإعدادات + الإعدادات الموسعة

**Files:** Create `llmperf/adapters/profile_store.py`؛ Modify `llmperf/adapters/settings_store.py`؛ Tests.

**Interfaces — Produces:**
- `ProfileStore(root: Path)`: `list_latest() -> list[ModelProfile]`، `get(id, version: int | None = None) -> ModelProfile`، `save_new_version(p) -> ModelProfile` (الإصدار = الأعلى + 1)، `versions(id) -> list[int]`. معرّف غير صالح (ليس `[a-z0-9-]{1,48}`) → `ValueError`. مسار نموذج غير موجود عند الحفظ → `ProfileError("profile.model_missing")`.
- `Settings` تضيف `warn_temp_c: int = 75`، `stop_temp_c: int = 80`، `allow_without_sensor: bool = False`؛ `stop_temp_c` ∈ [60, 85] و`warn_temp_c < stop_temp_c` وإلا `ValueError`.

- [ ] اختبارات: حفظ نسختين → `versions == [1, 2]` ولا تُمحى الأولى؛ معرّف `../x` مرفوض؛ مسار نموذج مفقود مرفوض؛ `stop_temp_c=90` مرفوض.
- [ ] commit `feat(adapters): versioned TOML profile store and thermal settings`

### Task 4: تشغيل العمليات (Job Object) + مسح العمليات الجارية

**Files:** Create `llmperf/adapters/llama_process.py`، `llmperf/adapters/process_scan.py`؛ Tests (عملية Python صغيرة بدل llama-server).

**Interfaces — Produces:**
- `ManagedProcess` (Protocol): `pid: int`، `poll() -> int | None`، `terminate_and_wait(timeout_s: float) -> int`، `lines() -> Iterator[str]` (يُستهلك في خيط قراءة).
- `JobProcessLauncher.launch(argv: list[str], log_sink: Callable[[str], None]) -> ManagedProcess` — `CREATE_NO_WINDOW`، stdout+stderr مدمجان، خيط يقرأ الأسطر إلى `log_sink`، والعملية داخل Job Object بـ`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.
- `find_llama_servers(exclude_pids: set[int]) -> list[RunningServer(pid: int, argv: list[str])]` عبر psutil (اسم العملية يبدأ بـ`llama-server`).
- `port_owner(port: int) -> str | None` — اسم العملية التي تستمع على المنفذ.

- [ ] اختبارات: تشغيل `python -c "print('hi'); import time; time.sleep(30)"` → السطر يصل إلى sink؛ `terminate_and_wait` يعيد رمزًا خلال 10 ثوانٍ؛ **إغلاق مقبض الـJob يقتل العملية** (`test_job_close_kills_child`)؛ `port_owner` لمنفذ مفتوح باختبار يرجع `python`.
- [ ] commit `feat(adapters): job-object process launcher and process scan`

### Task 5: المسبار القابل للتحويل + سجل الأسطر

**Files:** Create `llmperf/adapters/switchable_probe.py`، `llmperf/services/log_buffer.py`.

**Interfaces — Produces:**
- `SwitchableServerProbe(factory: Callable[[str, Ownership], ServerProbe], default_url: str)`: `read()`، `target(url: str, ownership: Ownership) -> None`، `reset() -> None` (عودة للخارجي الافتراضي).
- `LogBuffer(capacity=2000)`: `append(line)`، `tail(n) -> list[str]`، `subscribe()/unsubscribe()` بنفس نمط TelemetryHub (طابور 200 يسقط الأقدم).

- [ ] اختبارات: بعد `target` تُوجَّه القراءة للعنوان الجديد بملكية `owned`؛ `reset` يعيد الخارجي؛ LogBuffer يحتفظ بآخر 2000 ويسقط الأقدم للمشترك البطيء.
- [ ] commit `feat: switchable server probe and log ring buffer`

### Task 6: ServerSupervisor

**Files:** Create `llmperf/services/server_supervisor.py`؛ Test `tests/services/test_server_supervisor.py`

**Interfaces — Produces:**
- `SupervisorState(StrEnum)`: `stopped, starting, loading, ready, stopping, error`
- `@dataclass(frozen=True) SupervisorSnapshot(state, profile_id: str | None, version: int | None, pid: int | None, error_code: str | None, error_params: dict, log_tail: list[str])`
- `class StartRefused(Exception)`: `code: str`, `params: dict` — الرموز: `server.already_running`، `server.busy_external`، `server.port_in_use`، `vram.insufficient` (params: `need_mb`, `free_mb`)، `thermal.sensor_unavailable`.
- `ServerSupervisor(launcher, scan, port_owner, http_factory, probe: SwitchableServerProbe, logs: LogBuffer, fit_check: Callable[[ModelProfile], tuple[bool, int, int]], sensor_ok: Callable[[], bool], allow_without_sensor: Callable[[], bool], now, sleep)`:
  - `async start(p: ModelProfile) -> SupervisorSnapshot` — التسلسل: القفل ← لا خادم خارجي ← المنفذ حر ← المستشعر يعمل (أو تجاوز) ← الذاكرة تكفي ← تشغيل ← `loading` ← انتظار `/health=200` حتى `load_timeout_s` ← `ready` ← `probe.target(url, OWNED)`.
  - `async stop() -> SupervisorSnapshot`؛ `snapshot()`؛ `subscribe()` لأحداث الحالة.
  - مراقبة الخروج غير المتوقع: `error` برمز `server.crashed` أو `vram.out_of_memory` إن احتوى السجل `out of memory` أو `cudaMalloc failed`؛ `log_tail` = آخر 200 سطر؛ تحرير القفل و`probe.reset()`.
  - مهلة التحميل → إنهاء + `error` برمز `server.load_timeout`.

- [ ] اختبارات (fakes لكل التبعيات): `test_start_reaches_ready_and_targets_probe`، `test_start_refused_when_external_running`، `test_second_start_refused_while_running`، `test_port_in_use_names_owner`، `test_vram_refusal_carries_numbers`، `test_sensor_missing_blocks_unless_override`، `test_crash_during_loading_releases_lock`، `test_oom_in_log_maps_to_vram_code`، `test_load_timeout_terminates`، `test_stop_returns_to_external_probe`.
- [ ] commit `feat(services): server supervisor with single-model lock`

### Task 7: ThermalPolicy + ThermalGuard + المُشعِر

**Files:** Create `llmperf/domain/thermal.py`، `llmperf/services/thermal_guard.py`، `llmperf/adapters/notifier.py`، `llmperf/i18n/{ar,en}.toml`، `llmperf/i18n/catalog.py`.

**Interfaces — Produces:**
- `ThermalEvent(StrEnum)`: `NONE, WARN, STOP, SENSOR_LOST, RECOVERED`
- `ThermalPolicy(warn_c, stop_c, consecutive=5)`: `observe(temp_c: int | None) -> ThermalEvent` — يُصدر WARN/STOP مرة عند الوصول (حافة)، وRECOVERED عند النزول تحت `warn_c` لـ5 عيّنات، وSENSOR_LOST عند أول `None` بعد قراءات صالحة.
- `ThermalGuard(policy_factory, supervisor, notifier, cancel_jobs: Callable[[], Awaitable[None]])`: `async on_sample(sample)` — STOP → `cancel_jobs()` ثم `supervisor.stop()` إن كان الخادم مملوكًا، وإشعار في الحالتين؛ WARN/SENSOR_LOST → إشعار فقط.
- `Notifier` (Protocol) `notify(key: str, **params)`؛ `TrayNotifier(icon, catalog, lang_provider)` و`LogNotifier`.
- `Catalog.translate(lang, key, **params) -> str`؛ اختبار تطابق مفاتيح `ar.toml`/`en.toml`.

- [ ] اختبارات: 4 عيّنات ≥80 ثم واحدة <80 → لا STOP؛ 5 متتالية → STOP مرة واحدة فقط؛ `test_sensor_loss_alerts_without_stopping`؛ خادم خارجي + STOP → إشعار بلا `stop()`؛ تطابق الكتالوجين.
- [ ] commit `feat: thermal policy, guard and localized notifications`

### Task 8: الـAPI للتحكم + أحداث WebSocket

**Files:** Create `llmperf/api/routes_profiles.py`، `llmperf/api/routes_servers.py`؛ Modify `llmperf/api/app.py` (تقسيم: كل مجموعة مسارات في ملف)، `llmperf/shell/composition.py`.

**Interfaces — Produces:**
| المسار | الاستجابة |
|---|---|
| `GET /api/profiles` | آخر نسخة من كل ملف |
| `GET /api/profiles/{id}?version=` | ملف + `argv` + `fit` (`VramEstimate` + `free_mb` + `fits`) |
| `POST /api/profiles` | إنشاء من JSON (`id`, `binary`, `model`, `mmproj`, `port`, `flags`)؛ 409 `profile.exists` |
| `PUT /api/profiles/{id}` | نسخة جديدة |
| `POST /api/profiles/import-running` | يستورد كل llama-server جارٍ لا تملكه الأداة ويضيف `--metrics`؛ يرجع المعرّفات |
| `POST /api/servers/start` `{id, version?}` | `SupervisorSnapshot` أو 409 مع `code/params` من `StartRefused` |
| `POST /api/servers/stop` | `SupervisorSnapshot` |
| `GET /api/servers/state` | `SupervisorSnapshot` |
| `GET /api/logs?lines=200` | آخر الأسطر (1–2000) |
| WS | أنواع جديدة: `server.state`، `server.log`، `thermal.alert` (`{event, temp_c}`) |

- [ ] اختبارات TestClient لكل مسار ولرموز الرفض؛ رسالة `server.state` تصل بعد `start`.
- [ ] commit `feat(api): profiles, server control and live events`

### Task 9: الواجهة — التنقل + صفحة النماذج

**Files:** Create `ui/src/components/NavTabs.tsx`، `ui/src/pages/Models.tsx`، `ui/src/components/{ProfileEditor,CommandPreview,FitMeter,ServerControls}.tsx`، `ui/src/lib/profiles.ts`؛ Modify `App.tsx`، `useTelemetry` → `useLiveEvents` (يوزع أنواع الرسائل).

السلوك: تبويبات (نظرة عامة، النماذج، السجلات، الإعدادات) — أيقونات اتجاهية تحمل `.icon-directional`. المحرر يعرض حقولًا للخيارات الشائعة (`-c`، `-ngl`، `--cache-type-k/v`، `-fa`، `-np`، `--metrics`، `--no-mmproj-offload`) وجدولًا لباقي الخيارات؛ "حفظ" ينشئ نسخة جديدة؛ معاينة الأمر داخل `<pre dir="ltr">`؛ مقياس VRAM يعرض التقدير مقابل المتاح بالأرقام؛ زر تشغيل/إيقاف يعرض رسالة الرفض المترجمة مع معاملاتها.

- [ ] اختبارات Vitest: رفض `vram.insufficient` يظهر بالأرقام المترجمة؛ حفظ يرسل PUT؛ معاينة الأمر LTR؛ زر التشغيل معطل أثناء `starting/loading/stopping`.
- [ ] commit `feat(ui): navigation and models page with fit meter and server controls`

### Task 10: الواجهة — السجلات والإعدادات والتنبيه الحراري

**Files:** Create `ui/src/pages/{Logs,Settings}.tsx`، `ui/src/components/ThermalAlert.tsx`.

- السجلات: آخر 2000 سطر، تمرير تلقائي يتوقف عند التمرير اليدوي، خط ثابت LTR.
- الإعدادات: اللغة، نوع الأرقام، عتبتا الحرارة (تحقق محلي مطابق للخلفية)، تجاوز المستشعر مع تحذير واضح.
- التنبيه الحراري: شريط أحمر ثابت عند `STOP`، أصفر عند `WARN`، يختفي عند `RECOVERED`.

- [ ] اختبارات Vitest للتحقق من العتبات، ولظهور/اختفاء التنبيه، وللتمرير التلقائي.
- [ ] commit `feat(ui): logs, settings and thermal alert`

### Task 11: E2E + انحدار كامل + تحقق حقيقي

- [ ] Playwright (وضع وهمي): تبويب النماذج يعرض ملف `bonsai2-27b` الوهمي؛ تشغيل وهمي يصل `ready`؛ لقطات RTL/LTR لصفحة النماذج.
- [ ] الانحدار الكامل (ruff + pytest مع التغطية + lint + vitest + playwright).
- [ ] تحقق حقيقي يدوي **عندما لا يعمل أي استدلال**: استيراد أمر Bonsai الجاري (إن كان يعمل) أو إنشاء الملف من الأمر الموثق، تقدير VRAM مقارنةً بالمقاس بعد التحميل، تشغيل/إيقاف حقيقي، التحقق من عدم بقاء عملية يتيمة بعد إغلاق الأداة قسريًا.
- [ ] commit `test(e2e): models page and M2 regression gate`
