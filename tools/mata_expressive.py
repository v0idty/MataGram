"""Material 3 Expressive: подложка под шапкой, капсульные пузыри и ввод, отдельный блок скрытия пунктов меню."""


def patch(upstream, read_text, write_text, replace_once, fail):
    java = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = java / "ui"
    flag = "org.telegram.ui.MaterialGramSettings.flag"

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    # capsule bubbles: big outer corners, small ones between consecutive messages
    drawable = ui / "ActionBar" / "MessageDrawable.java"
    text = read_text(drawable)
    old = ("            rad = dp(SharedConfig.bubbleRadius);\n"
           "            nearRad = dp(Math.min(6, SharedConfig.bubbleRadius));\n")
    if old not in text:
        fail("Bubble radius anchor not found")
    write_text(drawable, text.replace(old,
        '            final boolean mataCapsule = ' + flag + '("capsule_bubbles");\n'
        "            rad = dp(mataCapsule ? 20 : SharedConfig.bubbleRadius);\n"
        "            nearRad = dp(mataCapsule ? 4 : Math.min(6, SharedConfig.bubbleRadius));\n"))

    edit(ui / "Components" / "chat" / "ChatInputViewsContainer.java",
         "blurredBackgroundDrawable.setRadius(dp(INPUT_BUBBLE_RADIUS));",
         'blurredBackgroundDrawable.setRadius(dp(' + flag + '("input_pill") ? 28 : INPUT_BUBBLE_RADIUS));',
         "the input radius")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the expressive options: " + old.strip())

    # soft fade under the transparent header, shown once the list is scrolled
    once("        return fragmentView;\n    }\n\n    private void onRowClicked(",
         '        if (MaterialGramSettings.flag("header_fade")) {\n'
         "            final int color = org.telegram.ui.ActionBar.Theme.getColor(org.telegram.ui.ActionBar.Theme.key_windowBackgroundGray);\n"
         "            final android.view.View fade = new android.view.View(context);\n"
         "            fade.setBackground(new android.graphics.drawable.GradientDrawable(\n"
         "                    android.graphics.drawable.GradientDrawable.Orientation.TOP_BOTTOM,\n"
         "                    new int[]{color, color & 0xf2ffffff, color & 0x00ffffff}));\n"
         "            fade.setAlpha(0f);\n"
         "            final int height = org.telegram.messenger.AndroidUtilities.statusBarHeight\n"
         "                    + ActionBar.getCurrentActionBarHeight() + org.telegram.messenger.AndroidUtilities.dp(20);\n"
         "            frameLayout.addView(fade, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, height, android.view.Gravity.TOP));\n"
         "            listView.addOnScrollListener(new androidx.recyclerview.widget.RecyclerView.OnScrollListener() {\n"
         "                @Override\n"
         "                public void onScrolled(androidx.recyclerview.widget.RecyclerView view, int dx, int dy) {\n"
         "                    fade.animate().alpha(view.canScrollVertically(-1) ? 1f : 0f).setDuration(150).start();\n"
         "                }\n"
         "            });\n"
         "        }\n"
         "        return fragmentView;\n    }\n\n    private void onRowClicked(")

    # "Report" hiding leaves the list of added actions and gets its own block
    once("for (int i = 0; i < MM_KEYS.length; i++) rows.add(ROW_MM_GROUP + 1 + i);",
         'for (int i = 0; i < MM_KEYS.length; i++) if (!MM_KEYS[i].equals("menu_no_report")) rows.add(ROW_MM_GROUP + 1 + i);')
    once("for (int i = 0; i < MM_KEYS.length; i++) if (mmOn(i)) on++;",
         'for (int i = 0; i < MM_KEYS.length; i++) if (!MM_KEYS[i].equals("menu_no_report") && mmOn(i)) on++;')
    once("final boolean turnOn = mmEnabled() < MM_KEYS.length;",
         "final boolean turnOn = mmEnabled() < MM_KEYS.length - 1;")
    once("if (mmOn(i) != turnOn) MaterialGramSettings",
         'if (!MM_KEYS[i].equals("menu_no_report") && mmOn(i) != turnOn) MaterialGramSettings')
    once("adapter.notifyItemRangeInserted(position + 1, MM_KEYS.length);",
         "adapter.notifyItemRangeInserted(position + 1, MM_KEYS.length - 1);")
    once("adapter.notifyItemRangeRemoved(position + 1, MM_KEYS.length);",
         "adapter.notifyItemRangeRemoved(position + 1, MM_KEYS.length - 1);")
    once("mmOpen ? MM_KEYS.length + 1 : 1", "mmOpen ? MM_KEYS.length : 1")
    once('on + "/" + MM_KEYS.length', 'on + "/" + (MM_KEYS.length - 1)')

    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n"
         "    private static final int ROW_HEADER_FADE = 240;\n"
         "    private static final int ROW_CAPSULE = 241;\n"
         "    private static final int ROW_PILL = 242;\n"
         "    private static final int ROW_HIDE_HEADER = 243;\n"
         "    private static final int ROW_HIDE_REPORT = 244;\n")
    once("rows.add(ROW_FORCE_SNOW);\n",
         "rows.add(ROW_FORCE_SNOW);\n            rows.add(ROW_HEADER_FADE);\n")
    once("            rows.add(ROW_MENU_GROUP);\n",
         "            rows.add(ROW_MENU_GROUP);\n"
         "            rows.add(ROW_HIDE_HEADER);\n"
         "            rows.add(ROW_HIDE_REPORT);\n"
         "            rows.add(ROW_CAPSULE);\n"
         "            rows.add(ROW_PILL);\n")

    toggles = (("HEADER_FADE", "header_fade", "Подложка под шапкой", "Мягкий градиент при прокрутке настроек"),
               ("CAPSULE", "capsule_bubbles", "Капсульные пузыри", "Крупные скругления, как в Google Messages"),
               ("PILL", "input_pill", "Пилюля ввода", "Более круглое поле сообщения"),
               ("HIDE_REPORT", "menu_no_report", "Скрыть «Пожаловаться»", "Убирает пункт из меню сообщения"))
    once("        } else if (id == ROW_CAT_APPEARANCE) {\n",
         "".join('        } else if (id == ROW_%s) {\n'
                 '            MaterialGramSettings.toggleFlag("%s");\n'
                 "            adapter.notifyItemChanged(position);\n" % (n, k) for n, k, _, _ in toggles)
         + "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "".join("                case ROW_%s:\n" % n for n, *_ in toggles)
         + "                    return TYPE_TOGGLE;\n"
         "                case ROW_HIDE_HEADER: return TYPE_HEADER;\n"
         "                case ROW_HUB: return TYPE_HUB;\n")
    once("                case ROW_HIDE_STORIES: toggle(",
         "".join('                case ROW_%s: toggle(holder, position, R.string.Mata_%s, R.string.Mata_%s_sub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, MaterialGramSettings.flag("%s")); break;\n'
                 % (n, k, k, k) for n, k, _, _ in toggles)
         + "                case ROW_HIDE_HEADER: header(holder, R.string.Mata_hide_header); break;\n"
         "                case ROW_HIDE_STORIES: toggle(")
    start = "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST)"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    text = text.replace(start, start + " || " + " || ".join("id == ROW_%s" % n for n, *_ in toggles))
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    entries = "".join('    <string name="Mata_%s">%s</string>\n    <string name="Mata_%s_sub">%s</string>\n' % (k, t, k, s)
                      for _, k, t, s in toggles)
    entries += '    <string name="Mata_hide_header">Скрыть стандартные пункты</string>\n'
    edit(strings, "</resources>", entries + "</resources>", "expressive strings")
    print("MataGram expressive options were applied.")
    import mata_m3chat
    mata_m3chat.patch(upstream, read_text, write_text, replace_once, fail)
