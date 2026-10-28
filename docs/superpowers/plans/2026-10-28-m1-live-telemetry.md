# M1 — القياس الحي ولوحة النظرة العامة: خطة التنفيذ

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** تطبيق ويندوز يعرض حيًّا (عيّنة/ثانية) أداء كرت الشاشة والمعالج والرام وخادم llama-server الخارجي على 8080 مع سبب الاختناق، بواجهة عربية RTL وإنجليزية LTR — قراءة فقط.

**Architecture:** مصادر قراءة (NVML، psutil، HTTP) خلف واجهات في `domain/ports.py` → `TelemetryHub` يجمع عيّنة كل ثانية في ذاكرة دائرية ويبثها → FastAPI (REST + WebSocket، 127.0.0.1، رمز لكل تشغيل) → React داخل نافذة pywebview. لا تشغيل/إيقاف خوادم في M1.

**Tech Stack:** Python 3.13 (uv)، fastapi، uvicorn، httpx، nvidia-ml-py، psutil، pywebview، pystray، pillow؛ pytest، pytest-asyncio، pytest-cov، ruff. الواجهة: React 18، TypeScript، Vite، react-i18next، uPlot، @fontsource/ibm-plex-sans-arabic، @fontsource/ibm-plex-sans، Vitest، @testing-library/react، Playwright، eslint-plugin-i18next، stylelint-use-logical.

**Spec:** `docs/superpowers/specs/2026-10-28-llm-performance-studio-design.md` (الأقسام 2، 3، 5-الأمان، 7، 8، 9-M1)

**الخطط اللاحقة:** M2 وM3 وM4 تُكتب كل واحدة بعد تسليم ما قبلها، فكل مرحلة تنتج برنامجًا يعمل وحده. مؤجَّل صراحةً إلى M2: كتالوج إشعارات الـbackend (`llmperf/i18n/{ar,en}.toml`) وإشعارات ويندوز وصفحات النماذج والسجلات والإعدادات الكاملة.

## Global Constraints

- Python `>=3.13,<3.14`؛ الحزمة `llmperf/` في جذر المستودع.
- طبقات: `domain` بلا IO ولا يستورد من `adapters/services/api/shell`؛ `services` تعتمد على `domain` فقط.
- لا ملف يتجاوز ~300 سطر.
- الـAPI على `127.0.0.1` فقط؛ رمز `secrets.token_urlsafe(32)` لكل تشغيل؛ ترويسة `X-LLMPerf-Token`.
- الـbackend لا يُرجع نصوصًا للمستخدم: الأخطاء بالشكل `{"error": {"code": "<ns.name>", "params": {...}}}`.
- الخادم على `http://127.0.0.1:8080` يُعامل `external` ولا يُرسل له أي طلب غير GET.
- الكتابة فقط في `%LOCALAPPDATA%\LLMPerf`.
- الذاكرة الدائرية 900 عيّنة (15 دقيقة)؛ الرسوم تعرض آخر 300 (5 دقائق).
- العربية افتراضية `ar`/`rtl`، والإنجليزية `en`/`ltr`؛ الأرقام لاتينية افتراضيًا (`latn`) مع خيار `arab`.
- CSS بخصائص منطقية فقط؛ محور الزمن في الرسوم LTR دائمًا.
- كل نص واجهة من `ui/src/i18n/{ar,en}.json`.
- تعليقات الكود الجديدة بالعربية؛ المعرّفات بالإنجليزية.
- الاختبارات الافتراضية لا تلمس GPU: `addopts = "-m 'not hardware'"`.
- تغطية `llmperf.domain` و`llmperf.services` ≥ 90%.
- كل commit على `develop` وينتهي بـ `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **الخادم الخارجي متوقف عند الإقلاع ثم يبدأ لاحقًا** → الحالة `down` بلا انهيار، ثم `ready` تلقائيًا في العيّنة التالية. الاختبار: Task 6 `test_server_appears_later`.
2. **NVML يفشل أثناء الجلسة (إعادة ضبط التعريف)** → `gpu=None` وتعرض الواجهة "غير متاح"، ويتعافى عند عودته. الاختبار: Task 3 `test_read_recovers_after_failure`.
3. **إعادة تشغيل الخادم أو بدء مهمة جديدة في الـslot ينقص `n_decoded`** → السرعة لا تصبح سالبة أبدًا. الاختبار: Task 5 `test_new_task_resets_without_negative_rate`.
4. **عميل WebSocket بطيء أو منقطع** → الـhub لا يتوقف؛ الطابور محدود ويُسقط الأقدم. الاختبار: Task 6 `test_slow_subscriber_drops_oldest`.
5. **تشغيل نسخة ثانية من التطبيق** → النسخة الثانية تخرج برمز 0 دون فتح منفذ جديد. الاختبار: Task 11 `test_second_instance_rejected`.

---

### Task 1: هيكل المشروع والتحقق من التبعيات

**Files:**
- Create: `pyproject.toml`, `llmperf/__init__.py`, `llmperf/{domain,adapters,services,api,shell,dev}/__init__.py`, `tests/conftest.py`, `tests/test_smoke.py`, `README.md`

**Interfaces:**
- Produces: `llmperf.__version__ = "0.1.0"`؛ أوامر `uv run pytest` و`uv run ruff check`.

- [ ] **Step 1:** `uv init --package --python 3.13` ثم `uv add fastapi "uvicorn[standard]" httpx nvidia-ml-py psutil pywebview pystray pillow` و`uv add --dev pytest pytest-asyncio pytest-cov ruff`. **تحقق:** `uv run python -c "import webview, clr; print('ok')"` يطبع `ok`. إن فشل `pythonnet` على 3.13 → غيّر `requires-python` إلى `>=3.12,<3.13` وسجّل القرار في README (هذا ما تنص عليه المواصفات القسم 6).
- [ ] **Step 2:** في `pyproject.toml`: `[tool.pytest.ini_options] asyncio_mode = "auto"`, `markers = ["hardware: needs real GPU, manual only"]`, `addopts = "-m 'not hardware'"`؛ `[tool.ruff] line-length = 100`.
- [ ] **Step 3: اختبار فاشل** `tests/test_smoke.py`:
```python
import llmperf


def test_version():
    assert llmperf.__version__ == "0.1.0"
```
- [ ] **Step 4:** `uv run pytest -q` → FAIL (`AttributeError`)؛ أضف `__version__`؛ → PASS. `uv run ruff check .` → لا أخطاء.
- [ ] **Step 5: Commit** `chore: scaffold llmperf package and toolchain`

---

### Task 2: نموذج القياس في المجال وفك أسباب الاختناق

**Files:**
- Create: `llmperf/domain/telemetry.py`, `llmperf/domain/ports.py`
- Test: `tests/domain/test_telemetry.py`

**Interfaces:**
- Produces (`telemetry.py`):
  - `class ThrottleReason(StrEnum)`: `GPU_IDLE="gpu_idle"`, `APP_CLOCKS="app_clocks"`, `SW_POWER_CAP="sw_power_cap"`, `HW_SLOWDOWN="hw_slowdown"`, `SYNC_BOOST="sync_boost"`, `SW_THERMAL="sw_thermal"`, `HW_THERMAL="hw_thermal"`, `HW_POWER_BRAKE="hw_power_brake"`
  - `THROTTLE_BITS: dict[int, ThrottleReason]` = `{0x1: GPU_IDLE, 0x2: APP_CLOCKS, 0x4: SW_POWER_CAP, 0x8: HW_SLOWDOWN, 0x10: SYNC_BOOST, 0x20: SW_THERMAL, 0x40: HW_THERMAL, 0x80: HW_POWER_BRAKE}`
  - `decode_throttle_reasons(mask: int) -> frozenset[ThrottleReason]`
  - `primary_bottleneck(reasons: frozenset[ThrottleReason]) -> ThrottleReason | None` — الأولوية: `HW_THERMAL > SW_THERMAL > HW_POWER_BRAKE > HW_SLOWDOWN > SW_POWER_CAP > APP_CLOCKS > SYNC_BOOST`؛ `GPU_IDLE` وحده → `None`.
  - `@dataclass(frozen=True) GpuReading(name: str, util_pct: int, vram_used_mb: int, vram_total_mb: int, temp_c: int, power_w: float, power_limit_w: float, clock_gr_mhz: int, clock_mem_mhz: int, fan_pct: int | None, throttle: frozenset[ThrottleReason])`
  - `@dataclass(frozen=True) HostReading(cpu_pct: float, cpu_per_core: tuple[float, ...], ram_used_mb: int, ram_total_mb: int, swap_used_mb: int)`
  - `class ServerStatus(StrEnum)`: `DOWN="down"`, `LOADING="loading"`, `READY="ready"`, `ERROR="error"`
  - `class Ownership(StrEnum)`: `EXTERNAL="external"`, `OWNED="owned"`
  - `@dataclass(frozen=True) SlotInfo(id: int, id_task: int, n_ctx: int, is_processing: bool, n_decoded: int)`
  - `@dataclass(frozen=True) ServerReading(status: ServerStatus, ownership: Ownership, base_url: str, build: str | None, model_alias: str | None, n_ctx: int | None, slots_busy: int | None, gen_tok_s: float | None, prompt_tok_s_avg: float | None, n_tokens_max: int | None, metrics_enabled: bool)`
  - `@dataclass(frozen=True) TelemetrySample(t: float, gpu: GpuReading | None, host: HostReading, server: ServerReading)`
  - `sample_to_dict(s: TelemetrySample) -> dict` — قابل لـJSON؛ `throttle` قائمة نصوص مرتبة؛ يضيف `gpu.bottleneck` = قيمة `primary_bottleneck` أو `None`.
- Produces (`ports.py`): `GpuSource.read() -> GpuReading | None`، `HostSource.read() -> HostReading`، `ServerProbe.read() -> Awaitable[ServerReading]` (Protocols).

- [ ] **Step 1: اختبارات فاشلة:**
```python
def test_decode_power_cap_and_idle():
    assert decode_throttle_reasons(0x5) == {ThrottleReason.GPU_IDLE, ThrottleReason.SW_POWER_CAP}


def test_decode_ignores_unknown_bits():
    assert decode_throttle_reasons(0x100) == frozenset()


def test_thermal_beats_power_cap():
    assert (
        primary_bottleneck(frozenset({ThrottleReason.SW_POWER_CAP, ThrottleReason.HW_THERMAL}))
        == ThrottleReason.HW_THERMAL
    )


def test_idle_only_is_not_a_bottleneck():
    assert primary_bottleneck(frozenset({ThrottleReason.GPU_IDLE})) is None


def test_sample_to_dict_is_json_ready():
    d = sample_to_dict(make_sample(throttle=0x4))  # make_sample helper في الاختبار
    json.dumps(d)
    assert d["gpu"]["throttle"] == ["sw_power_cap"] and d["gpu"]["bottleneck"] == "sw_power_cap"


def test_sample_to_dict_without_gpu():
    assert sample_to_dict(make_sample(gpu=None))["gpu"] is None
```
- [ ] **Step 2:** `uv run pytest tests/domain -q` → FAIL (ImportError).
- [ ] **Step 3:** نفّذ الملفين بالتواقيع أعلاه.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5: Commit** `feat(domain): telemetry model and throttle decoding`

---

### Task 3: محوّل NVML

**Files:**
- Create: `llmperf/adapters/nvml_gpu.py`
- Test: `tests/adapters/test_nvml_gpu.py`, `tests/hardware/test_nvml_real.py`

**Interfaces:**
- Consumes: `GpuReading`, `decode_throttle_reasons` (Task 2).
- Produces: `class NvmlGpu(GpuSource)`: `__init__(self, nvml=pynvml, index: int = 0)`؛ `read() -> GpuReading | None`.

السلوك: تهيئة كسولة (`nvmlInit` عند أول قراءة أو بعد فشل)؛ أي `NVMLError` → `None` مع إعادة ضبط حالة التهيئة؛ أسباب الاختناق عبر `nvmlDeviceGetCurrentClocksEventReasons` وإن لم تتوفر `nvmlDeviceGetCurrentClocksThrottleReasons`؛ `fan_pct=None` إن رُفع `NVMLError_NotSupported`؛ الطاقة بالمللي واط ÷ 1000.

- [ ] **Step 1: اختبارات فاشلة** مع `FakeNvml` (كائن يحاكي دوال pynvml المستخدمة، وقابل للبرمجة ليرفع `NVMLError`):
  - `test_read_maps_fields`: `memory.used=7400*2**20` → `vram_used_mb == 7400`؛ `power=156240` → `power_w == 156.24`؛ `reasons=0x4` → `throttle == {SW_POWER_CAP}`.
  - `test_read_returns_none_when_init_fails`.
  - `test_read_recovers_after_failure`: القراءة 1 ترفع → `None`؛ القراءة 2 تنجح → `GpuReading`؛ و`nvmlInit` استُدعيت مرتين.
  - `test_fan_not_supported_gives_none`.
  - `test_falls_back_to_legacy_throttle_api`.
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS.
- [ ] **Step 5: اختبار العتاد** (`@pytest.mark.hardware`): `NvmlGpu().read()` → `"NVIDIA" in name` و`vram_total_mb > 15000`. يُشغَّل يدويًا فقط والكرت خامل: `uv run pytest -m hardware tests/hardware -q`.
- [ ] **Step 6: Commit** `feat(adapters): NVML GPU source with recovery`

---

### Task 4: محوّل المضيف وعميل llama HTTP

**Files:**
- Create: `llmperf/adapters/host_metrics.py`, `llmperf/adapters/llama_http.py`
- Test: `tests/adapters/test_host_metrics.py`, `tests/adapters/test_llama_http.py`, `tests/fixtures/metrics.txt`, `tests/fixtures/slots.json`

**Interfaces:**
- Produces:
  - `class PsutilHost(HostSource)`: `__init__(self, ps=psutil)`؛ `read() -> HostReading` (`cpu_percent(interval=None, percpu=True)`، المتوسط = `cpu_pct`).
  - `parse_prometheus(text: str) -> dict[str, float]` — يحذف البادئة `llamacpp:`، ويتجاهل التعليقات والسلاسل ذات الوسوم `{...}`.
  - `class LlamaHttp`: `__init__(self, base_url: str, client: httpx.AsyncClient)`؛
    - `async health() -> ServerStatus`: 200→`READY`، 503→`LOADING`، `httpx.ConnectError`/`TimeoutException`→`DOWN`، غير ذلك→`ERROR`.
    - `async slots() -> list[SlotInfo] | None`: 404/501/خطأ→`None`؛ يقرأ `id`, `id_task`, `n_ctx`, `is_processing`, `next_token.n_decoded` (الغائب→0).
    - `async metrics() -> dict[str, float] | None`: 501/404/خطأ→`None`.
    - `async props() -> dict | None`.
  - كل الطلبات `GET` بمهلة 1.0 ثانية.

- [ ] **Step 1: اختبارات فاشلة** (httpx `MockTransport`):
  - `test_parse_prometheus_strips_prefix_and_labels`: من `tests/fixtures/metrics.txt` (منسوخ من شكل التوثيق، فيه سطر `spec_decode_num_accepted_tokens_per_pos_total{position="0"} 3`) → `m["tokens_predicted_total"] == 1234.0` ولا مفتاح يحوي `{`.
  - `test_health_maps_status`: مُعلمَن على (200, READY), (503, LOADING), (500, ERROR).
  - `test_health_connection_refused_is_down`.
  - `test_metrics_501_returns_none` (الحالة المقاسة على الخادم الحالي بلا `--metrics`).
  - `test_slots_parses_fixture`: slot 1 → `n_decoded == 136`, `is_processing is True`, `n_ctx == 65536`.
  - `test_psutil_host_maps_fields` مع `FakePsutil`.
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS.
- [ ] **Step 5: Commit** `feat(adapters): psutil host source and llama-server HTTP client`

---

### Task 5: حساب سرعة التوليد الحية + مسبار الخادم

**Files:**
- Create: `llmperf/domain/rate.py`, `llmperf/adapters/llama_probe.py`
- Test: `tests/domain/test_rate.py`, `tests/adapters/test_llama_probe.py`

**Interfaces:**
- Consumes: `SlotInfo`, `ServerReading`, `ServerStatus`, `Ownership` (Task 2)؛ `LlamaHttp` (Task 4).
- Produces:
  - `class GenerationRateTracker`: `update(self, t: float, slots: list[SlotInfo] | None, tokens_predicted_total: float | None) -> float | None`
  - `class LlamaServerProbe(ServerProbe)`: `__init__(self, http: LlamaHttp, base_url: str, ownership: Ownership, tracker: GenerationRateTracker, now: Callable[[], float])`؛ `async read() -> ServerReading`.

خوارزمية `update` (لا تحددها التواقيع):
```
أول استدعاء → يحفظ الحالة ويُرجع None
dt = t - t_prev (≤0 → None)
إن وُجدت slots: لكل slot معالِج الآن وكان معالجًا سابقًا بنفس id_task:
    delta += max(0, n_decoded - n_decoded_prev)
  لا slot معالِج → 0.0
وإلا إن وُجد العداد: max(0, total - total_prev) / dt
وإلا None
```
`read()`: `health` أولًا؛ إن لم تكن `READY` → قراءة بحالتها وكل الحقول الاختيارية `None`. عند `READY`: `props` (يُخزَّن `build_info` و`model_alias` حتى تتغير الحالة عن READY)، و`slots`، و`metrics`؛ `metrics_enabled = metrics is not None`؛ `n_ctx` من أول slot؛ `slots_busy` = عدد المعالِجة.

- [ ] **Step 1: اختبارات فاشلة:**
  - `test_first_update_returns_none`
  - `test_rate_from_n_decoded_delta`: (t=0, n=100) ثم (t=2, n=180) → `40.0`
  - `test_new_task_resets_without_negative_rate`: id_task 5 بقيمة n=500 ثم id_task 6 بقيمة n=10 → `0.0`
  - `test_idle_slots_give_zero`
  - `test_counter_fallback_when_slots_missing`: (0, 1000) ثم (1, 1035) → `35.0`
  - `test_probe_down_has_no_optional_fields`
  - `test_probe_ready_without_metrics`: metrics 501 → `metrics_enabled is False`، و`gen_tok_s` محسوب من slots
  - `test_probe_caches_props_until_restart`: props تُطلب مرة واحدة عبر قراءتين READY، ثم مرة أخرى بعد DOWN→READY.
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS.
- [ ] **Step 5: Commit** `feat: live generation rate tracker and llama-server probe`

---

### Task 6: TelemetryHub

**Files:**
- Create: `llmperf/services/telemetry_hub.py`
- Test: `tests/services/test_telemetry_hub.py`

**Interfaces:**
- Consumes: Ports (Task 2).
- Produces: `class TelemetryHub`:
  - `__init__(self, gpu: GpuSource, host: HostSource, server: ServerProbe, now: Callable[[], float], capacity: int = 900)`
  - `async tick() -> TelemetrySample`
  - `async run(self, interval_s: float = 1.0, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None`
  - `latest() -> TelemetrySample | None`؛ `history(seconds: float) -> list[TelemetrySample]`
  - `subscribe() -> asyncio.Queue[TelemetrySample]` (`maxsize=10`)؛ `unsubscribe(q) -> None`
  - `export_csv(fp: TextIO) -> int` — عدد الصفوف؛ الأعمدة: `t, gpu_util_pct, vram_used_mb, gpu_temp_c, power_w, bottleneck, cpu_pct, ram_used_mb, swap_used_mb, server_status, gen_tok_s`.

السلوك: استثناء من أي مصدر داخل `tick` يُسجَّل في السجل ولا يوقف الحلقة (gpu→`None`؛ host/server→ تُستخدم القراءة السابقة إن وُجدت، وإلا تُتخطى العيّنة). عند امتلاء طابور مشترك: احذف الأقدم ثم أضف.

- [ ] **Step 1: اختبارات فاشلة** (مصادر وهمية، ساعة وهمية):
  - `test_ring_buffer_caps_at_capacity`: capacity=3، 5 ticks → `len(history(1e9)) == 3`، والأقدم `t == 2`.
  - `test_history_window`: ticks عند t=0..10 → `history(3)` يُرجع t ∈ {7,8,9,10}.
  - `test_gpu_exception_yields_none_gpu`.
  - `test_server_appears_later`: المسبار يُرجع DOWN ثم READY → العيّنتان بالحالتين، دون استثناء.
  - `test_slow_subscriber_drops_oldest`: 15 tick دون قراءة → `q.qsize() == 10` وأول عنصر `t == 5`.
  - `test_export_csv_header_and_rows`.
  - `test_run_calls_sleep_with_interval`: `sleep` وهمي يرفع `CancelledError` في الاستدعاء الثالث → tickان، و`sleep` استُدعي بـ`1.0`.
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS؛ ثم `uv run pytest --cov=llmperf.domain --cov=llmperf.services --cov-fail-under=90` → PASS.
- [ ] **Step 5: Commit** `feat(services): telemetry hub with ring buffer and bounded fan-out`

---

### Task 7: مخزن الإعدادات + الـAPI والأمان

**Files:**
- Create: `llmperf/adapters/settings_store.py`, `llmperf/api/security.py`, `llmperf/api/app.py`, `llmperf/api/errors.py`
- Test: `tests/adapters/test_settings_store.py`, `tests/api/test_security.py`, `tests/api/test_app.py`

**Interfaces:**
- Consumes: `TelemetryHub`, `sample_to_dict`.
- Produces:
  - `@dataclass Settings(lang: Literal["ar","en"] = "ar", digits: Literal["latn","arab"] = "latn")`
  - `class SettingsStore`: `__init__(self, path: Path)`؛ `load() -> Settings` (ملف مفقود أو تالف أو قيم غير صالحة → الافتراضي)؛ `save(s: Settings) -> None` (كتابة ذرية: ملف مؤقت ثم `os.replace`).
  - `check_host(host: str | None, port: int) -> bool` — يقبل `127.0.0.1:{port}` و`localhost:{port}` فقط.
  - `check_origin(origin: str | None, port: int) -> bool` — `None` مقبول؛ وإلا `http://127.0.0.1:{port}` أو `http://localhost:{port}`.
  - `error(code: str, status: int, **params) -> JSONResponse`.
  - `create_app(hub: TelemetryHub, settings: SettingsStore, token: str, port: int, static_dir: Path | None) -> FastAPI` — الـlifespan يشغّل `hub.run()` كمهمة ويلغيها عند الإغلاق.

المسارات:
| المسار | الاستجابة |
|---|---|
| `GET /api/telemetry/latest` | `sample_to_dict` أو 204 |
| `GET /api/telemetry/history?seconds=300` | قائمة؛ `seconds` ∈ [1, 900] وإلا 422 `request.invalid_seconds` |
| `GET /api/telemetry/export.csv` | `text/csv` |
| `GET /api/settings` / `PUT /api/settings` | `Settings`؛ قيمة غير صالحة → 422 `settings.invalid` |
| `WS /ws` | أول رسالة يجب أن تكون `{"type":"auth","token":...}` خلال 2 ثانية، وإلا الإغلاق بالرمز `4401`؛ بعدها رسائل `{"type":"telemetry.sample","data":{...}}` |
| `/` وما تحته | ملفات `static_dir` الثابتة (بلا رمز) |

قواعد الوسيط (middleware) على `/api` و`/ws`: Host سيئ → 403 `security.bad_host`؛ Origin سيئ → 403 `security.bad_origin`؛ رمز مفقود أو خاطئ على `/api` → 401 `auth.invalid_token`. المقارنة بـ`secrets.compare_digest`.

- [ ] **Step 1: اختبارات فاشلة:**
  - `test_settings_defaults_when_missing` / `test_settings_corrupt_file_gives_defaults` / `test_settings_roundtrip`
  - `test_check_host` (مُعلمَن: `127.0.0.1:8765` ✓، `localhost:8765` ✓، `evil.com` ✗، `127.0.0.1:9999` ✗، `None` ✗)
  - `test_api_requires_token`: بلا ترويسة → 401 و`body["error"]["code"] == "auth.invalid_token"`
  - `test_api_rejects_bad_host`: `Host: attacker.test` → 403 `security.bad_host`
  - `test_api_rejects_foreign_origin`: `Origin: http://evil.com` → 403
  - `test_latest_returns_sample` / `test_history_rejects_out_of_range` (`seconds=0` و`901` → 422)
  - `test_put_settings_persists`
  - `test_ws_closes_without_auth`: لا رسالة auth → الإغلاق بالرمز `4401`
  - `test_ws_streams_after_auth`: بعد auth صحيح وtick واحد → رسالة `type == "telemetry.sample"`
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS.
- [ ] **Step 5: Commit** `feat(api): local-only FastAPI with token, host/origin checks, settings`

---

### Task 8: هيكل الواجهة + اللغتان والاتجاهان

**Files:**
- Create: `ui/` (Vite React-TS)، `ui/src/i18n/{index.ts,ar.json,en.json}`، `ui/src/lib/format.ts`، `ui/src/lib/api.ts`، `ui/src/lib/token.ts`، `ui/src/components/LangSwitch.tsx`، `ui/src/styles/tokens.css`، `ui/.stylelintrc.json`، `ui/eslint.config.js`
- Test: `ui/src/i18n/parity.test.ts`، `ui/src/lib/format.test.ts`، `ui/src/components/LangSwitch.test.tsx`

**Interfaces:**
- Consumes: `/api/settings` (Task 7).
- Produces:
  - `applyLanguage(lang: "ar" | "en"): void` — يضبط `i18n.changeLanguage`، و`document.documentElement.lang`، و`dir` (`rtl` للعربية و`ltr` للإنجليزية).
  - `formatNumber(value: number, lang: "ar" | "en", digits: "latn" | "arab", fractionDigits?: number): string` — `Intl.NumberFormat` بالـlocale `ar-u-nu-{digits}` أو `en-u-nu-{digits}`.
  - `getToken(): Promise<string>` — `window.pywebview.api.get_token()`؛ وإن لم يوجد يرفض بالخطأ `token.unavailable`.
  - `apiFetch<T>(path: string, init?: RequestInit): Promise<T>` — يضيف `X-LLMPerf-Token`.

- [ ] **Step 1:** `npm create vite@latest ui -- --template react-ts`؛ ثبّت react-i18next وi18next وuplot و@fontsource/ibm-plex-sans-arabic و@fontsource/ibm-plex-sans؛ وللتطوير: vitest وjsdom و@testing-library/react وeslint-plugin-i18next وstylelint وstylelint-use-logical و@playwright/test. Vite: `build.outDir = "dist"`، والـproxy لـ`/api` و`/ws` إلى `http://127.0.0.1:${LLMPERF_PORT}`.
- [ ] **Step 2:** القواعد: `.stylelintrc.json` ← `{"plugins":["stylelint-use-logical"],"rules":{"csstools/use-logical":"always"}}`؛ eslint ← `i18next/no-literal-string: "error"` على `src/**/*.tsx`.
- [ ] **Step 3: اختبارات فاشلة:**
  - `parity.test.ts`: المفاتيح المسطّحة لـ`ar.json` تساوي مفاتيح `en.json`.
  - `format.test.ts`: `formatNumber(1234.5,"ar","latn",1) === "1,234.5"`؛ `formatNumber(12,"ar","arab") === "١٢"`.
  - `LangSwitch.test.tsx`: النقر على "English" → `document.documentElement.dir === "ltr"` و`lang === "en"`، و`PUT /api/settings` استُدعي بـ`{lang:"en",...}`.
- [ ] **Step 4:** `npm test` → FAIL؛ نفّذ؛ → PASS؛ `npm run lint` (eslint + stylelint) → نظيف.
- [ ] **Step 5:** الخطوط تُستورد محليًا من `@fontsource` في `main.tsx` (بلا CDN)؛ `tokens.css` يعرّف الألوان كمتغيرات مع وضع داكن، والصنف `.icon-directional` يُعكس بـ`transform: scaleX(-1)` تحت `[dir="rtl"]` (الأيقونات غير الاتجاهية لا تحمله).
- [ ] **Step 6: Commit** `feat(ui): scaffold with ar/en, rtl/ltr and logical-CSS lint`

---

### Task 9: طبقة البيانات الحية في الواجهة

**Files:**
- Create: `ui/src/lib/telemetry.ts`، `ui/src/hooks/useTelemetry.ts`
- Test: `ui/src/lib/telemetry.test.ts`

**Interfaces:**
- Consumes: رسائل WS (Task 7)، `getToken` (Task 8).
- Produces:
  - أنواع `Sample` و`Gpu` و`Host` و`Server` تطابق `sample_to_dict` حرفيًا (`snake_case`).
  - `connectTelemetry(opts: { url: string; token: string; onSample: (s: Sample) => void; onStatus: (s: "connecting" | "open" | "closed") => void; WebSocketImpl?: typeof WebSocket }): () => void` — يرسل رسالة auth عند الفتح؛ إعادة اتصال بتأخير 1، 2، 4، 8 ثوانٍ (حد أقصى 8)؛ الإغلاق بالرمز 4401 → لا إعادة اتصال، والحالة `closed`.
  - `useTelemetry(): { samples: Sample[]; latest: Sample | null; status }` — يحتفظ بآخر 300 عيّنة؛ يبدأ بتعبئة من `GET /api/telemetry/history?seconds=300`.

- [ ] **Step 1: اختبارات فاشلة** مع `FakeWebSocket`:
  - `sends auth on open`
  - `reconnects with backoff 1,2,4,8,8` (مؤقتات وهمية)
  - `does not reconnect after 4401`
  - `keeps only last 300 samples` (اختبار الـhook بـ`renderHook`)
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS.
- [ ] **Step 5: Commit** `feat(ui): telemetry websocket client with backoff`

---

### Task 10: صفحة النظرة العامة

**Files:**
- Create: `ui/src/pages/Overview.tsx`، `ui/src/components/{KpiTile,LiveChart,BottleneckBanner,ServerCard,Unavailable}.tsx`، و`ui/src/App.tsx` (تعديل)
- Test: `ui/src/pages/Overview.test.tsx`

**Interfaces:**
- Consumes: `useTelemetry`، `formatNumber`، `applyLanguage`.
- Produces: `<Overview />`؛ مفاتيح i18n: `kpi.{gen_tok_s,vram,gpu_temp,power,cpu,ram}`، `bottleneck.{sw_power_cap,hw_slowdown,sw_thermal,hw_thermal,hw_power_brake,app_clocks,sync_boost}`، `server.status.{down,loading,ready,error}`، `server.ownership.external`، `server.metrics_disabled`، `common.unavailable`.

المحتوى:
- 6 مربعات أرقام.
- رسمان لآخر 5 دقائق (`gen_tok_s` و`gpu_temp_c` مع `power_w`) — حاوية uPlot بـ`dir="ltr"` دائمًا.
- شريط سبب الاختناق يظهر فقط إن كان `gpu.bottleneck` غير `null`.
- بطاقة الخادم: الحالة، شارة "خارجي — مراقبة فقط"، `build` و`model_alias` و`base_url` داخل `<bdi dir="ltr">`، ورسالة `server.metrics_disabled` حين `metrics_enabled=false`.
- `gpu=null` → كل مربعات الكرت تعرض `<Unavailable />`.

- [ ] **Step 1: اختبارات فاشلة:**
  - `shows power-cap banner in Arabic`: عيّنة `bottleneck="sw_power_cap"` → يظهر نص `ar.json["bottleneck"]["sw_power_cap"]`.
  - `hides banner when no bottleneck`
  - `gpu unavailable shows placeholder`
  - `technical strings are isolated ltr`: العنصر الذي يحوي `b10683-d8f26eec7` داخل `bdi[dir="ltr"]`.
  - `chart container stays ltr in rtl page`
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS؛ `npm run lint` نظيف.
- [ ] **Step 5: Commit** `feat(ui): overview dashboard with bottleneck banner and server card`

---

### Task 11: غلاف ويندوز (نافذة + tray + نسخة واحدة) ووضع البيانات الوهمية

**Files:**
- Create: `llmperf/shell/instance.py`، `llmperf/shell/main.py`، `llmperf/__main__.py`، `llmperf/dev/fake_sources.py`، `llmperf.cmd`، `llmperf/shell/icon.png`
- Test: `tests/shell/test_instance.py`، `tests/shell/test_main.py`، `tests/dev/test_fake_sources.py`

**Interfaces:**
- Consumes: كل ما سبق.
- Produces:
  - `acquire_single_instance(lock_path: Path) -> SingleInstance | None` — قفل `msvcrt.locking` على ملف في `%LOCALAPPDATA%\LLMPerf\app.lock`؛ يتحرر عند الإغلاق.
  - `find_free_port() -> int`.
  - `build_sources(fake: bool) -> tuple[GpuSource, HostSource, ServerProbe]`.
  - `main(argv: list[str] | None = None) -> int` — الخيارات: `--headless` (بلا نافذة ولا tray، يطبع `LLMPERF_PORT=<n>`)، و`--port N`. القيمة `LLMPERF_FAKE=1` → مصادر وهمية؛ والقيمة `LLMPERF_TOKEN` تُقبل **فقط** مع `LLMPERF_FAKE=1`.
  - `class JsApi`: `get_token() -> str` (يمرَّر لـ`webview.create_window(..., js_api=JsApi(token))`).
  - `FakeGpuSource` و`FakeHostSource` و`FakeServerProbe` حتمية: حرارة 60–66°C، الاختناق `SW_POWER_CAP` في الثواني الزوجية، الخادم `READY` بـ`build="b10683-d8f26eec7"`، و`metrics_enabled=False`.

التشغيل: uvicorn في خيط خلفي (`uvicorn.Server(Config(app, host="127.0.0.1", port=port))`)؛ النافذة "LLM Performance Studio" بحجم 1280×800؛ قائمة الـtray: فتح / خروج؛ الخروج يوقف الخادم ويحرر القفل. الملف `llmperf.cmd` ← `uv run --project "%~dp0" python -m llmperf %*`.

- [ ] **Step 1: اختبارات فاشلة:**
  - `test_second_instance_rejected`: القفل الأول ينجح، والثاني يُرجع `None`؛ و`main()` في هذه الحالة يُرجع `0` دون استدعاء uvicorn (مُحقَن).
  - `test_token_env_ignored_without_fake`: `LLMPERF_TOKEN` مضبوط و`LLMPERF_FAKE` غير مضبوط → الرمز المولّد ≠ قيمة البيئة.
  - `test_fake_sources_deterministic`: قراءتان عند t زوجي تحويان `SW_POWER_CAP`.
  - `test_find_free_port_binds`.
- [ ] **Step 2:** → FAIL. **Step 3:** نفّذ. **Step 4:** → PASS.
- [ ] **Step 5: تحقق يدوي:** `cd ui && npm run build` ثم `llmperf.cmd`؛ النافذة تفتح بالعربية RTL، وأيقونة الـtray تظهر، وتشغيل `llmperf.cmd` مرة ثانية يخرج بصمت.
- [ ] **Step 6: Commit** `feat(shell): pywebview window, tray, single instance, fake mode`

---

### Task 12: اختبار E2E للاتجاهين + بوابة الانحدار الكامل

**Files:**
- Create: `ui/playwright.config.ts`، `ui/e2e/overview.spec.ts`
- Modify: `README.md` (التشغيل، الاختبارات، اختبار العتاد اليدوي)

**Interfaces:**
- Consumes: `python -m llmperf --headless --port 8765` مع `LLMPERF_FAKE=1` و`LLMPERF_TOKEN=e2e-token` (`webServer` في Playwright، بعد `npm run build`).

- [ ] **Step 1: اختبارات فاشلة** (`page.addInitScript` يحقن `window.pywebview = {api:{get_token: async () => "e2e-token"}}`):
  - `arabic rtl by default`: `html[dir=rtl][lang=ar]`، والمربعات الستة ظاهرة، وشريط الاختناق يظهر خلال 3 ثوانٍ.
  - `switch to english persists`: النقر على English → `dir=ltr`؛ بعد إعادة التحميل يبقى `ltr`.
  - `visual snapshots`: `toHaveScreenshot("overview-rtl.png")` و`("overview-ltr.png")`.
- [ ] **Step 2:** `npx playwright test` → FAIL ثم PASS بعد إكمال ما يلزم.
- [ ] **Step 3: الانحدار الكامل:**
  - `uv run ruff check . && uv run pytest --cov=llmperf.domain --cov=llmperf.services --cov-fail-under=90`
  - `cd ui && npm run lint && npm test && npx playwright test`
  — كلها PASS.
- [ ] **Step 4: قياس مقارن مع الخادم الحقيقي** (يدوي، عندما يعمل Bonsai على 8080 ولا يوجد استدلال آخر): قارن `gpu_util_pct` و`vram_used_mb` في اللوحة مع `nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv` في نفس الثانية؛ الفرق المقبول ±3% للاستغلال و±50MB للذاكرة. سجّل النتيجة PASS/FAIL في README.
- [ ] **Step 5: Commit** `test(e2e): rtl/ltr overview snapshots and M1 regression gate`
