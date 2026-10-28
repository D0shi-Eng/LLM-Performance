@echo off
rem تشغيل LLM Performance Studio من جذر المشروع
uv run --project "%~dp0" python -m llmperf %*
