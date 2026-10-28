@echo off
rem تشغيل LLM Performance Studio من جذر المشروع (النقطة بعد %~dp0 تمنع هروب علامة الاقتباس)
uv run --project "%~dp0." python -m llmperf %*
