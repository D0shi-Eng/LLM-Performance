"""سجل ويندوز الحقيقي خلف منفذ Registry، بالعرض 64-بت دائمًا."""

from __future__ import annotations

import winreg

from llmperf.domain.ports import Hive

_HIVES = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
_VIEW = winreg.KEY_WOW64_64KEY


class WinRegistry:
    def read(self, hive: Hive, path: str, name: str) -> object | None:
        try:
            with winreg.OpenKey(_HIVES[hive], path, 0, winreg.KEY_READ | _VIEW) as key:
                return winreg.QueryValueEx(key, name)[0]
        except FileNotFoundError:
            return None

    def write(self, hive: Hive, path: str, name: str, value: int | str | bytes) -> None:
        kind = _kind_of(value)
        with winreg.CreateKeyEx(_HIVES[hive], path, 0, winreg.KEY_WRITE | _VIEW) as key:
            winreg.SetValueEx(key, name, 0, kind, value)

    def delete(self, hive: Hive, path: str, name: str) -> None:
        try:
            with winreg.OpenKey(_HIVES[hive], path, 0, winreg.KEY_SET_VALUE | _VIEW) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass

    def values(self, hive: Hive, path: str) -> dict[str, object]:
        result: dict[str, object] = {}
        try:
            with winreg.OpenKey(_HIVES[hive], path, 0, winreg.KEY_READ | _VIEW) as key:
                for index in range(winreg.QueryInfoKey(key)[1]):
                    name, value, _ = winreg.EnumValue(key, index)
                    result[name] = value
        except FileNotFoundError:
            pass
        return result

    def subkeys(self, hive: Hive, path: str) -> list[str]:
        try:
            with winreg.OpenKey(_HIVES[hive], path, 0, winreg.KEY_READ | _VIEW) as key:
                return [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
        except FileNotFoundError:
            return []


def _kind_of(value: int | str | bytes) -> int:
    if isinstance(value, bool):
        raise TypeError("booleans must be mapped to explicit DWORD values first")
    if isinstance(value, int):
        return winreg.REG_DWORD
    if isinstance(value, bytes):
        return winreg.REG_BINARY
    return winreg.REG_SZ
