"""Локализация строк MataGram: ru/be, de, для остальных языков английский.
Запускается последним патчем, когда все Java-файлы уже сгенерированы."""
import json
import re
from pathlib import Path

TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|\'(?:\\.|[^\'\\])*\'|"(?:\\.|[^"\\\n])*"', re.S)

HELPER = '''package org.telegram.messenger;

import java.util.HashMap;

public final class MataLocale {
    private static final HashMap<String, String[]> MAP = new HashMap<>();
    static {
%s
    }

    public static String t(String ru) {
        String lang;
        try {
            lang = LocaleController.getInstance().getCurrentLocale().getLanguage();
        } catch (Exception e) {
            lang = java.util.Locale.getDefault().getLanguage();
        }
        if ("ru".equals(lang) || "be".equals(lang)) return ru;
        String[] v = MAP.get(ru);
        return v == null ? ru : v["de".equals(lang) ? 1 : 0];
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    table = json.loads((Path(__file__).parent / "mata_i18n.json").read_text(encoding="utf-8"))
    root = upstream / "TMessagesProj" / "src" / "main" / "java"
    used = set()

    def swap(match):
        token = match.group(0)
        if token[0] != '"' or token[1:-1] not in table:
            return token
        used.add(token[1:-1])
        return "org.telegram.messenger.MataLocale.t(" + token + ")"

    for path in root.rglob("*.java"):
        text = read_text(path)
        if not re.search("[А-Яа-яЁё]", text):
            continue
        new = TOKEN.sub(swap, text)
        if new != text:
            write_text(path, new)
    if len(used) < len(table) * 0.9:
        fail(f"MataGram i18n: found only {len(used)} of {len(table)} strings")
    puts = "\n".join(f'        MAP.put("{k}", new String[]{{"{v[0]}", "{v[1]}"}});' for k, v in table.items())
    write_text(root / "org" / "telegram" / "messenger" / "MataLocale.java", HELPER % puts)
    print(f"MataGram localization applied: {len(used)} strings.")
