# Security

**English** · [العربية](#الأمان)

## Reporting a vulnerability

Please report security issues privately through **GitHub → Security → Report a vulnerability** on this repository. Do not open a public issue. Include the version (commit), the steps to reproduce and the impact you observed. You will get an answer as soon as possible.

## What the studio protects

LLM Performance Studio runs local model servers and, when you enable deep control, changes Windows and GPU settings through an elevated helper. The design goal is that **no other program on the machine, and no web page, can use the studio to do the same.**

| Threat | Protection |
|---|---|
| A web page calls the local API (CSRF, DNS rebinding) | The API binds to `127.0.0.1` only, checks `Host` and `Origin` on every request and on the WebSocket, and requires a per-run random token (32 bytes) that only the app window receives, through the pywebview bridge. |
| Script injection in the UI | React escapes all text; there is no `innerHTML` or `eval`. Every response carries a strict `Content-Security-Policy` (`script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`. |
| Command injection | No shell is ever used. Processes start from argument lists, and system tools (`schtasks`, `powercfg`, `icacls`, PowerShell) are called by their absolute path from `GetSystemDirectoryW`. Paths given to PowerShell travel in environment variables, never inside the script text. |
| A program edits the elevated helper's code (UAC bypass) | The helper is copied to `%ProgramFiles%\LLMPerf\Helper` with an explicit ACL (SYSTEM and Administrators full control, Users read and execute, no inheritance). The scheduled task runs `runtime\pythonw.exe -I -B` from there, and the helper refuses to serve from any other interpreter. |
| PowerShell module hijacking in elevated calls | `PSModulePath` is limited to the System32 modules folder for every PowerShell call. |
| Swapping PresentMon between the check and the launch | The executable is copied into the protected folder, and the copy is signature-checked (valid, signed by Intel Corporation) and launched. |
| Redirecting elevated file writes with junctions | Helper logs and frame-time captures are written only inside the protected folder. |
| Another user on the same PC talks to your helper | The named pipe name includes your SID, its DACL admits only SYSTEM, Administrators and you, and the helper creates the first instance (`FILE_FLAG_FIRST_PIPE_INSTANCE`), so no process can squat the name first. |
| Arbitrary system changes through the helper | Closed list of four operations; every setting, target and value is validated against a fixed catalog (regular expressions anchored with `\Z`) on both sides; messages are limited to 4 KB; priority never uses Realtime; only eight known services can be changed. |
| Tampered model downloads, path traversal | Downloads come only from `https://huggingface.co`; repository and file names must match strict patterns (no `..`, no backslash, no trailing newline); the sha256 from the Hub is verified before the file is accepted. |
| Orphan or runaway processes | `llama-server` runs inside a Job Object that is killed with the studio; the thermal guard stops the managed server at the configured limit. |

## Residual risks and limits

- **Same-user programs can use the closed command list.** The app window runs with normal rights, so the helper pipe admits your own user. A program already running as you could ask the helper for the same limited actions the app can (for example, change a program's CPU priority, the GPU power limit, or the startup type of one of the eight listed services). It cannot run code as administrator, write arbitrary registry keys, or launch arbitrary programs.
- **No code signing yet.** There is no signed installer or signed binary yet; signing is planned together with the installer.
- **Helper upgrade.** If deep control was enabled with a build older than this protection, the old scheduled task still points into the project folder. The studio no longer starts it and shows *Enable deep control* again. Enabling it once more (one UAC prompt) replaces the task with the protected one. Disabling deep control removes the task and the protected folder.

## Audit log (2026-11-29)

| # | Severity | Finding | Status |
|---|---|---|---|
| 1 | High | Elevated scheduled task ran user-writable code (`.venv` and project folder), allowing a silent UAC bypass | Fixed: protected copy in Program Files with explicit ACL, `-I -B`, refusal outside it, legacy task treated as not installed |
| 2 | Medium | System tools started by bare name from an elevated process (search order includes the working directory) | Fixed: absolute System32 paths |
| 3 | Medium | Elevated PowerShell honoured the user's `PSModulePath` | Fixed: System32 modules only |
| 4 | Medium | PresentMon verified and launched from a user-writable folder (time-of-check to time-of-use) | Fixed: protected copy is verified and launched |
| 5 | Low | Elevated helper wrote logs and captures into user-writable folders | Fixed: protected folder only |
| 6 | Low | Validators used `$`, which accepts a trailing newline (`"game.exe\n"`) | Fixed: `\Z`, control characters rejected |
| 7 | Low | Two concurrent download requests could both start | Fixed: slot reserved under the lock |
| 8 | Low | No browser security headers | Fixed: CSP, nosniff, frame and referrer policies |
| 9 | Dependencies | 11 npm advisories (2 critical, dev only; 1 moderate in the shipped bundle) and 1 Python CVE | Fixed: upgrades, 0 known vulnerabilities |
| 10 | Functional | The first protected install ran `icacls /T`, which left every file with an empty access list, so the helper could not start (fails closed, no exposure) | Fixed: ACL on the root only, inherited by the content; verified with Windows `AccessCheck` that a non-admin token is denied write, append, delete and ACL change |

No secrets, tokens, keys or personal data were found in any of the 59 commits of the history (every blob scanned).

---

<div dir="rtl">

# الأمان

## الإبلاغ عن ثغرة

أبلغ عن المشاكل الأمنية بشكل خاص عبر **GitHub ← Security ← Report a vulnerability** في هذا المستودع، ولا تفتح بلاغًا عامًا. اذكر الإصدار (رقم الـ commit) وخطوات إعادة المشكلة وأثرها، وسيصلك رد في أقرب وقت.

## ما الذي يحميه الاستوديو

الاستوديو يشغّل خوادم النماذج المحلية، وعند تفعيل التحكم العميق يغيّر إعدادات ويندوز والكرت عبر مساعد بصلاحيات مرتفعة. هدف التصميم: **لا يستطيع أي برنامج آخر على الجهاز، ولا أي صفحة ويب، استغلال الاستوديو لفعل الشيء نفسه.**

| التهديد | الحماية |
|---|---|
| صفحة ويب تستدعي الـ API المحلي (CSRF أو DNS rebinding) | الربط على `127.0.0.1` فقط، وفحص `Host` و`Origin` لكل طلب وللـ WebSocket، ورمز عشوائي جديد لكل تشغيل (32 بايت) لا تستلمه إلا نافذة التطبيق عبر جسر pywebview. |
| حقن سكربت في الواجهة | React يهرّب كل النصوص، ولا يوجد `innerHTML` ولا `eval`. وكل رد يحمل سياسة `Content-Security-Policy` صارمة مع `nosniff` و`X-Frame-Options: DENY` و`no-referrer`. |
| حقن الأوامر | لا يُستخدم shell أبدًا. العمليات تُشغَّل بقوائم وسائط، وأدوات النظام تُستدعى بمسارها المطلق من `GetSystemDirectoryW`، والمسارات تصل إلى PowerShell عبر متغيرات بيئة لا داخل نص السكربت. |
| برنامج يعدّل كود المساعد المرفوع (تجاوز UAC) | المساعد يُنسخ إلى `%ProgramFiles%\LLMPerf\Helper` بقائمة صلاحيات صريحة: تحكم كامل للنظام والمديرين، وقراءة وتشغيل للمستخدمين، بلا وراثة. المهمة المجدولة تشغّل `runtime\pythonw.exe -I -B` من هناك، والمساعد يرفض العمل من أي مفسّر آخر. |
| اختطاف وحدات PowerShell في الاستدعاءات المرفوعة | `PSModulePath` محصور في مجلد وحدات System32 لكل استدعاء PowerShell. |
| تبديل PresentMon بين الفحص والتشغيل | يُنسخ الملف إلى المجلد المحمي، وتُفحص النسخة (توقيع صالح من Intel Corporation)، ثم تُشغَّل النسخة نفسها. |
| تحويل كتابات المساعد بالروابط (junctions) | سجلات المساعد والتقاطات زمن الإطار تُكتب داخل المجلد المحمي فقط. |
| مستخدم آخر على الجهاز يراسل مساعدك | اسم الأنبوب يتضمن SID حسابك، وصلاحياته للنظام والمديرين ولك فقط، والمساعد ينشئ النسخة الأولى منه، فلا تستطيع أي عملية حجز الاسم قبله. |
| تغييرات عشوائية في النظام عبر المساعد | أربع عمليات فقط، وكل إعداد وهدف وقيمة يُتحقق منه مقابل كتالوج ثابت (بأنماط منتهية بـ `\Z`) على طرفي الأنبوب، والرسالة لا تتجاوز 4 KB، ولا أولوية Realtime، وثماني خدمات معروفة فقط قابلة للتعديل. |
| تنزيل نموذج معدّل أو اجتياز المسارات | التنزيل من `https://huggingface.co` فقط، مع أنماط صارمة لاسم المستودع والملف (لا `..` ولا شرطة عكسية ولا سطر جديد في النهاية)، وفحص sha256 قبل قبول الملف. |
| عمليات يتيمة أو خارجة عن السيطرة | `llama-server` يعمل داخل Job Object يُغلق مع الاستوديو، والحماية الحرارية توقف الخادم المُدار عند الحد المضبوط. |

## مخاطر متبقية وحدود معروفة

- **برامج المستخدم نفسه تستطيع طلب الأوامر المغلقة.** نافذة التطبيق تعمل بصلاحيات عادية، لذلك يسمح الأنبوب لحسابك. أي برنامج يعمل بحسابك يستطيع طلب الإجراءات المحدودة نفسها التي يطلبها التطبيق (مثل أولوية برنامج، أو حد طاقة الكرت، أو نوع تشغيل إحدى الخدمات الثماني). لكنه لا يستطيع تشغيل كود بصلاحيات مدير، ولا كتابة مفاتيح سجل عشوائية، ولا تشغيل برامج عشوائية.
- **لا توقيع رقمي بعد.** لا يوجد مُثبّت أو ملف تنفيذي موقّع حتى الآن، والتوقيع مخطط مع المُثبّت.
- **ترقية المساعد.** إن فُعّل التحكم العميق بنسخة أقدم من هذه الحماية فالمهمة القديمة ما زالت تشير لمجلد المشروع. الاستوديو لم يعد يشغّلها، ويعرض «تفعيل التحكم العميق» من جديد، وتفعيله مرة أخرى (نافذة UAC واحدة) يستبدلها بالمهمة المحمية. وإلغاء التحكم العميق يحذف المهمة والمجلد المحمي.

## سجل الفحص (2026-11-29)

| # | الخطورة | المشكلة | الحالة |
|---|---|---|---|
| 1 | عالية | المهمة المرفوعة كانت تشغّل كودًا يكتبه المستخدم (`.venv` ومجلد المشروع)، فيمكن تجاوز UAC بصمت | أُصلحت: نسخة محمية في Program Files بصلاحيات صريحة، و`-I -B`، ورفض العمل خارجها، واعتبار المهمة القديمة غير مثبتة |
| 2 | متوسطة | أدوات النظام كانت تُشغَّل بالاسم من عملية مرفوعة (ترتيب البحث يشمل مجلد العمل) | أُصلحت: مسارات System32 مطلقة |
| 3 | متوسطة | PowerShell المرفوع كان يقبل `PSModulePath` الخاص بالمستخدم | أُصلحت: وحدات System32 فقط |
| 4 | متوسطة | PresentMon كان يُفحص ويُشغَّل من مجلد يكتبه المستخدم (ثغرة بين الفحص والاستخدام) | أُصلحت: تُفحص النسخة المحمية وتُشغَّل هي |
| 5 | منخفضة | المساعد المرفوع كان يكتب السجلات والالتقاطات في مجلدات يكتبها المستخدم | أُصلحت: المجلد المحمي فقط |
| 6 | منخفضة | أنماط التحقق كانت تستخدم `$` التي تقبل سطرًا جديدًا في النهاية (`"game.exe\n"`) | أُصلحت: `\Z` ورفض محارف التحكم |
| 7 | منخفضة | طلبا تنزيل متزامنان كانا يستطيعان البدء معًا | أُصلحت: حجز الخانة تحت القفل |
| 8 | منخفضة | لا ترويسات أمان للمتصفح | أُصلحت: CSP وnosniff وسياسات الإطار والمُحيل |
| 9 | الاعتماديات | 11 تنبيهًا في npm (2 حرجة لأدوات التطوير فقط، و1 متوسطة في الحزمة المنشورة) وثغرة بايثون واحدة | أُصلحت بالترقية: 0 ثغرات معروفة |
| 10 | وظيفية | التثبيت المحمي الأول استخدم `icacls /T` فترك كل ملف بقائمة صلاحيات فارغة ولم يعمل المساعد (فشل مغلق بلا انكشاف) | أُصلحت: الصلاحيات على الجذر فقط ويرثها المحتوى، وتحقّق `AccessCheck` أن رمزًا بلا صلاحيات مدير يُمنع من الكتابة والإلحاق والحذف وتغيير الصلاحيات |

لم يُعثر على أي أسرار أو رموز أو مفاتيح أو بيانات شخصية في أي من الـ 59 commit في السجل (فُحص كل ملف مخزّن).

</div>
