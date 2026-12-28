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

    edit(ui / "ProfileActivity.java", [(
        'org.telegram.ui.MataFeatures.idLabel(currentAccount, userId, chatId));\n',
        'org.telegram.ui.MataFeatures.idLabel(currentAccount, userId, chatId));\n'
        '            if (userId != 0) {\n'
        '                otherItem.addSubItem(990002, R.drawable.msg_info, org.telegram.ui.MaterialGramSettings.registered(userId));\n'
        '            }\n',
        "the registration date")])

    edit(ui / "Components" / "ChatGreetingsView.java", [(
        "addView(stickerContainer, LayoutHelper.createLinear(112, 112, Gravity.CENTER_HORIZONTAL, 16, 10, 16, 16));",
        "if (!org.telegram.ui.MaterialGramSettings.flag(\"hide_greeting\")) {\n"
        "                addView(stickerContainer, LayoutHelper.createLinear(112, 112, Gravity.CENTER_HORIZONTAL, 16, 10, 16, 16));\n"
        "            }",
        "the greeting sticker")])

    # "no tail": the tail is drawn in MessageDrawable.generatePath, so the shape is changed there
    media = "                if (currentType == TYPE_MEDIA) {\n                    path.moveTo(bounds."
    corner = "                if (drawFullBubble || currentType == TYPE_PREVIEW || customPaint || drawFullBottom) {\n                    path.lineTo(bounds."
    flag = "org.telegram.ui.MaterialGramSettings.isNoTail()"
    pairs = []
    for move in ("right - dp(8) - radToUse", "left + dp(8) + radToUse"):
        pairs.append((media + move,
                      media.replace("TYPE_MEDIA)", "TYPE_MEDIA || " + flag + ")") + move,
                      "the bubble bottom " + move))
    for side, rect, angle in (
            ("right - dp(8)", "bounds.right - dp(8) - rad * 2, bounds.bottom - padding - rad * 2, bounds.right - dp(8), bounds.bottom - padding", "0, 90"),
            ("left + dp(8)", "bounds.left + dp(8), bounds.bottom - padding - rad * 2, bounds.left + dp(8) + rad * 2, bounds.bottom - padding", "180, -90")):
        anchor = corner + side + ", bounds.bottom - padding - smallRad - dp(3));"
        pairs.append((anchor,
                      "                if (" + flag + ") {\n"
                      "                    path.lineTo(bounds." + side + ", bounds.bottom - padding - rad);\n"
                      "                    rect.set(" + rect + ");\n"
                      "                    path.arcTo(rect, " + angle + ", false);\n"
                      "                } else " + anchor.lstrip(),
                      "the bubble tail " + side))
    edit(ui / "ActionBar" / "MessageDrawable.java", pairs)

    helper = ui / "MaterialGramSettings.java"
    text = read_text(helper)
    end = text.rstrip().rfind("}")
    text = text[:end] + """
    // Telegram does not expose the date: it is interpolated from approximate id milestones
    public static String registered(long id) {
        final long[] ids = {1000000L, 100000000L, 400000000L, 700000000L, 1000000000L, 1500000000L, 2000000000L,
                5000000000L, 6000000000L, 7000000000L, 8000000000L};
        final double[] years = {2013.6, 2015.0, 2017.6, 2019.0, 2019.9, 2020.9, 2021.6, 2021.9, 2023.0, 2024.2, 2025.4};
        if (id >= ids[ids.length - 1]) return "Регистрация: 2025 или позже";
        int i = 1;
        while (id > ids[i]) i++;
        final double part = Math.max(0, id - ids[i - 1]) / (double) (ids[i] - ids[i - 1]);
        return "Регистрация: ≈ " + (int) (years[i - 1] + part * (years[i] - years[i - 1])) + " г.";
    }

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
    # ID switch on the main page; the same key that the profile menu reads
    every("            rows.add(ROW_SECONDS_TIME);\n",
          "            rows.add(ROW_SECONDS_TIME);\n            rows.add(ROW_SHOW_ID);\n")
    every("    private static final int ROW_TITLE_NAME = 132;\n",
          "    private static final int ROW_TITLE_NAME = 132;\n    private static final int ROW_SHOW_ID = 133;\n")
    every("} else if (id == ROW_TITLE_NAME) {\n",
          "} else if (id == ROW_SHOW_ID) {\n"
          "            MataPlugins.prefs().edit().putBoolean(\"f_show_id\", !MataFeatures.on(\"f_show_id\")).commit();\n"
          "            adapter.notifyItemChanged(position);\n"
          "        } else if (id == ROW_TITLE_NAME) {\n")
    every("id == ROW_TITLE_NAME ||", "id == ROW_TITLE_NAME || id == ROW_SHOW_ID ||")
    every("case ROW_TITLE_NAME:\n", "case ROW_TITLE_NAME:\n                case ROW_SHOW_ID:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_SHOW_ID: toggle(holder, position, R.string.MataShowId, R.string.MataShowIdSub, R.drawable.mg_icon_source, MaterialGramShapes.COOKIE, MataFeatures.on(\"f_show_id\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    # greeting sticker switch on the chats page
    every("            rows.add(ROW_NO_TAIL);\n",
          "            rows.add(ROW_NO_TAIL);\n            rows.add(ROW_HIDE_GREETING);\n")
    every("    private static final int ROW_SHOW_ID = 133;\n",
          "    private static final int ROW_SHOW_ID = 133;\n    private static final int ROW_HIDE_GREETING = 134;\n")
    every("} else if (id == ROW_SHOW_ID) {\n",
          "} else if (id == ROW_HIDE_GREETING) {\n"
          "            MaterialGramSettings.toggleFlag(\"hide_greeting\");\n"
          "            adapter.notifyItemChanged(position);\n"
          "        } else if (id == ROW_SHOW_ID) {\n")
    every("id == ROW_SHOW_ID ||", "id == ROW_SHOW_ID || id == ROW_HIDE_GREETING ||")
    every("case ROW_SHOW_ID:\n", "case ROW_SHOW_ID:\n                case ROW_HIDE_GREETING:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_HIDE_GREETING: toggle(holder, position, R.string.MataHideGreeting, R.string.MataHideGreetingSub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, MaterialGramSettings.flag(\"hide_greeting\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    write_text(screen, text)

    strings_path = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    entries = "".join(f'    <string name="{k}">{v}</string>\n' for k, v in (
        ("MataHideGreeting", "Скрыть приветственный стикер"),
        ("MataHideGreetingSub", "Без стикера в пустом чате"),
        ("MataShowId", "ID в профиле"),
        ("MataShowIdSub", "ID в меню «три точки»: нажми, чтобы скопировать"),
        ("MataForceSnow", "Принудительный снег"),
        ("MataForceSnowSub", "Падающий снег круглый год"),
        ("MataSystemFonts", "Системные шрифты"),
        ("MataSystemFontsSub", "Шрифт телефона вместо шрифта Telegram"),
        ("MataTitleName", "Имя в заголовке"),
        ("MataTitleNameSub", "Твоё имя вместо названия приложения над чатами"),
    ))
    edit(strings_path, [("</resources>", entries + "</resources>", "appearance strings")])
    print("MataGram appearance options were applied.")
    import mata_video
    mata_video.patch(upstream, read_text, write_text, replace_once, fail)
