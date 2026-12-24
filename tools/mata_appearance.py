"""Внешний вид: принудительный снег и системные шрифты."""


def patch(upstream, read_text, write_text, replace_once, fail):
    java = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = java / "ui"

    def edit(path, pairs):
        text = read_text(path)
        for old, new, what in pairs:
            text = replace_once(text, old, new, what)
        write_text(path, text)

    edit(ui / "ActionBar" / "Theme.java", [(
        "public static boolean canStartHolidayAnimation() {\n        return canStartHolidayAnimation;",
        "public static boolean canStartHolidayAnimation() {\n        return canStartHolidayAnimation || org.telegram.ui.MaterialGramSettings.flag(\"force_snow\");",
        "forced snow")])

    edit(java / "messenger" / "AndroidUtilities.java", [(
        "public static Typeface getTypeface(String assetPath) {\n",
        "public static Typeface getTypeface(String assetPath) {\n"
        "        if (assetPath.contains(\"fonts/r\") && !assetPath.contains(\"mono\") && org.telegram.ui.MaterialGramSettings.flag(\"system_fonts\")) {\n"
        "            final boolean bold = assetPath.contains(\"medium\") || assetPath.contains(\"bold\");\n"
        "            final boolean italic = assetPath.contains(\"italic\");\n"
        "            return Typeface.create(Typeface.DEFAULT, bold ? (italic ? Typeface.BOLD_ITALIC : Typeface.BOLD) : (italic ? Typeface.ITALIC : Typeface.NORMAL));\n"
        "        }\n",
        "system fonts")])

    edit(ui / "DialogsActivity.java", [(
        "actionBar.setTitle(ssb, statusDrawable);",
        "final TLRPC.User me = UserConfig.getInstance(currentAccount).getCurrentUser();\n"
        "                if (me != null && org.telegram.ui.MaterialGramSettings.flag(\"title_name\")) {\n"
        "                    actionBar.setTitle(UserObject.getUserName(me), statusDrawable);\n"
        "                } else {\n"
        "                    actionBar.setTitle(ssb, statusDrawable);\n"
        "                }",
        "the chat list title")])

    helper = ui / "MaterialGramSettings.java"
    text = read_text(helper)
    end = text.rstrip().rfind("}")
    text = text[:end] + """
    public static boolean flag(String key) {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(key, false);
    }

    public static void toggleFlag(String key) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(key, !p.getBoolean(key, false)).apply();
        }
    }
}
"""
    write_text(helper, text)

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def every(old, new):
        nonlocal text
        if old not in text:
            fail("Settings screen anchor not found: " + old)
        text = text.replace(old, new)

    every("    private static final int ROW_HIDE_STORIES = 41;\n",
          "    private static final int ROW_HIDE_STORIES = 41;\n"
          "    private static final int ROW_FORCE_SNOW = 130;\n"
          "    private static final int ROW_SYSTEM_FONTS = 131;\n"
          "    private static final int ROW_TITLE_NAME = 132;\n")
    every("rows.add(ROW_HIDE_STORIES);\n",
          "rows.add(ROW_HIDE_STORIES);\n"
          "            rows.add(ROW_FORCE_SNOW);\n"
          "            rows.add(ROW_SYSTEM_FONTS);\n"
          "            rows.add(ROW_TITLE_NAME);\n")
    every("} else if (id == ROW_HIDE_STORIES) {\n",
          "} else if (id == ROW_TITLE_NAME) {\n"
          "            MaterialGramSettings.toggleFlag(\"title_name\");\n"
          "            needsRestart(position);\n"
          "        } else if (id == ROW_FORCE_SNOW || id == ROW_SYSTEM_FONTS) {\n"
          "            MaterialGramSettings.toggleFlag(id == ROW_FORCE_SNOW ? \"force_snow\" : \"system_fonts\");\n"
          "            needsRestart(position);\n"
          "        } else if (id == ROW_HIDE_STORIES) {\n")
    every("id == ROW_HIDE_STORIES ||", "id == ROW_HIDE_STORIES || id == ROW_FORCE_SNOW || id == ROW_SYSTEM_FONTS || id == ROW_TITLE_NAME ||")
    every("case ROW_HIDE_STORIES:\n", "case ROW_HIDE_STORIES:\n                case ROW_FORCE_SNOW:\n                case ROW_SYSTEM_FONTS:\n                case ROW_TITLE_NAME:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_FORCE_SNOW: toggle(holder, position, R.string.MataForceSnow, R.string.MataForceSnowSub, R.drawable.mg_icon_main, MaterialGramShapes.COOKIE, MaterialGramSettings.flag(\"force_snow\")); break;\n"
          "                case ROW_SYSTEM_FONTS: toggle(holder, position, R.string.MataSystemFonts, R.string.MataSystemFontsSub, R.drawable.mg_icon_main, MaterialGramShapes.COOKIE, MaterialGramSettings.flag(\"system_fonts\")); break;\n"
          "                case ROW_TITLE_NAME: toggle(holder, position, R.string.MataTitleName, R.string.MataTitleNameSub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, MaterialGramSettings.flag(\"title_name\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    write_text(screen, text)

    strings_path = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    entries = "".join(f'    <string name="{k}">{v}</string>\n' for k, v in (
        ("MataForceSnow", "Принудительный снег"),
        ("MataForceSnowSub", "Падающий снег круглый год"),
        ("MataSystemFonts", "Системные шрифты"),
        ("MataSystemFontsSub", "Шрифт телефона вместо шрифта Telegram"),
        ("MataTitleName", "Имя в заголовке"),
        ("MataTitleNameSub", "Твоё имя вместо названия приложения над чатами"),
    ))
    edit(strings_path, [("</resources>", entries + "</resources>", "appearance strings")])
    print("MataGram appearance options were applied.")
