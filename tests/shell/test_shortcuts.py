from pathlib import Path

from llmperf.shell.shortcuts import shortcut_script


def test_script_targets_pythonw_without_console_and_uses_icon():
    script = shortcut_script(
        lnk=Path(r"C:\Users\u\Desktop\LLM Performance Studio.lnk"),
        pythonw=Path(r"C:\Dev6\LLM_Peformance\.venv\Scripts\pythonw.exe"),
        workdir=Path(r"C:\Dev6\LLM_Peformance"),
        icon=Path(r"C:\Users\u\AppData\Local\LLMPerf\llmperf.ico"),
    )
    assert "pythonw.exe'" in script
    assert "$s.Arguments = '-m llmperf'" in script
    assert "llmperf.ico,0'" in script
    assert "$s.Save()" in script


def test_single_quotes_in_paths_are_escaped():
    script = shortcut_script(Path("C:/a'b/x.lnk"), Path("C:/p.exe"), Path("C:/w"), Path("C:/i.ico"))
    assert "a''b" in script


def test_desktop_dir_is_the_real_existing_folder():
    # مجلد سطح المكتب قد يحمل اسمًا عربيًا (مثل "سطح المكتب" داخل OneDrive)
    from llmperf.shell.shortcuts import desktop_dir

    desktop = desktop_dir()
    assert desktop.is_dir()
    assert "�" not in str(desktop)
