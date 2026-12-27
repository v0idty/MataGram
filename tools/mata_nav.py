"""Навигация: планшетный режим и амплитуда жеста «назад»."""


def patch(upstream, read_text, write_text, replace_once, fail):
    java = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    pref = 'ApplicationLoader.applicationContext.getSharedPreferences("mata_nav", 0).getInt'

    utils = java / "messenger" / "AndroidUtilities.java"
    edit(utils, "            isTablet = isTabletForce();\n",
         "            final int mataTablet = ApplicationLoader.applicationContext == null ? 0 : " + pref + '("tablet", 0);\n'
         "            isTablet = mataTablet == 0 ? isTabletForce() : mataTablet == 1;\n",
         "tablet mode")

    layout = java / "ui" / "ActionBar" / "ActionBarLayout.java"
    edit(layout, "                        canvas.scale(scale, scale, predictiveBackLeft ?",
         "                        final float mataScale = predictiveBackInProgress\n"
         "                                ? 1f - (1f - scale) * org.telegram.messenger." + pref + '("back", 2) / 2f : scale;\n'
         "                        canvas.scale(mataScale, mataScale, predictiveBackLeft ?",
         "back gesture amplitude")

    controller = java / "messenger" / "MessagesController.java"
    edit(controller, "    public boolean newsFeedAllowed() {\n",
         "    public boolean newsFeedAllowed() {\n"
         "        final int mataNews = " + pref + '("news", 1);\n'
         "        if (mataNews == 1) return true;\n"
         "        if (mataNews == 2) return false;\n",
         "news tab choice")

    screen = java / "ui" / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the navigation options: " + old.strip())

    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n"
         "    private static final int ROW_TABLET = 220;\n"
         "    private static final int ROW_BACK = 221;\n"
         "    private static final int ROW_NEWS = 222;\n"
         '    private static final String[] MATA_NEWS = {"Как в Telegram", "Новости", "Контакты"};\n'
         '    private static final String[] MATA_TABLET = {"Авто", "Всегда", "Никогда"};\n'
         '    private static final String[] MATA_BACK = {"Откл.", "Слабо", "Обычно", "Сильно", "Макс"};\n'
         "\n"
         "    private int mataNav(String key, int fallback) {\n"
         "        return org.telegram.messenger." + pref + "(key, fallback);\n"
         "    }\n"
         "\n"
         "    private void mataChoose(String title, String key, int fallback, String[] names) {\n"
         "        final android.content.Context context = getParentActivity();\n"
         "        if (context == null) return;\n"
         "        final org.telegram.ui.ActionBar.AlertDialog.Builder builder = new org.telegram.ui.ActionBar.AlertDialog.Builder(context);\n"
         "        builder.setTitle(title);\n"
         "        final android.widget.LinearLayout box = new android.widget.LinearLayout(context);\n"
         "        box.setOrientation(android.widget.LinearLayout.VERTICAL);\n"
         "        final int current = mataNav(key, fallback);\n"
         "        for (int i = 0; i < names.length; i++) {\n"
         "            final int which = i;\n"
         "            final org.telegram.ui.Cells.RadioColorCell cell = new org.telegram.ui.Cells.RadioColorCell(context);\n"
         "            cell.setPadding(org.telegram.messenger.AndroidUtilities.dp(4), 0, org.telegram.messenger.AndroidUtilities.dp(4), 0);\n"
         "            cell.setCheckColor(org.telegram.ui.ActionBar.Theme.getColor(org.telegram.ui.ActionBar.Theme.key_radioBackground),\n"
         "                    org.telegram.ui.ActionBar.Theme.getColor(org.telegram.ui.ActionBar.Theme.key_dialogRadioBackgroundChecked));\n"
         "            cell.setTextAndValue(names[i], i == current);\n"
         "            cell.setBackground(org.telegram.ui.ActionBar.Theme.createSelectorDrawable(\n"
         "                    org.telegram.ui.ActionBar.Theme.getColor(org.telegram.ui.ActionBar.Theme.key_listSelector), 2));\n"
         "            cell.setOnClickListener(v -> {\n"
         '                org.telegram.messenger.ApplicationLoader.applicationContext.getSharedPreferences("mata_nav", 0).edit().putInt(key, which).apply();\n'
         "                adapter.notifyDataSetChanged();\n"
         "                builder.getDismissRunnable().run();\n"
         '                if (which != current && (key.equals("tablet") || key.equals("news"))) android.widget.Toast.makeText(context, "Перезапусти приложение", android.widget.Toast.LENGTH_LONG).show();\n'
         "            });\n"
         "            box.addView(cell);\n"
         "        }\n"
         "        builder.setView(box);\n"
         '        builder.setNegativeButton("Отмена", null);\n'
         "        showDialog(builder.create());\n"
         "    }\n")
    once("            rows.add(ROW_NAV_INFO);\n",
         "            rows.add(ROW_TABLET);\n            rows.add(ROW_BACK);\n            rows.add(ROW_NEWS);\n            rows.add(ROW_NAV_INFO);\n")
    once("        } else if (id == ROW_CAT_APPEARANCE) {\n",
         '        } else if (id == ROW_NEWS) {\n            mataChoose("Вкладка в панели", "news", 1, MATA_NEWS);\n'
         '        } else if (id == ROW_TABLET) {\n            mataChoose("Планшетный режим", "tablet", 0, MATA_TABLET);\n'
         '        } else if (id == ROW_BACK) {\n            mataChoose("Жест «назад»", "back", 2, MATA_BACK);\n'
         "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("                case ROW_CATEGORIES_HEADER: header(",
         '                case ROW_NEWS: ((org.telegram.ui.Cells.TextSettingsCell) holder.itemView).setTextAndValue("Вкладка в панели", MATA_NEWS[mataNav("news", 1)], true); break;\n'
         '                case ROW_TABLET: ((org.telegram.ui.Cells.TextSettingsCell) holder.itemView).setTextAndValue("Планшетный режим", MATA_TABLET[mataNav("tablet", 0)], true); break;\n'
         '                case ROW_BACK: ((org.telegram.ui.Cells.TextSettingsCell) holder.itemView).setTextAndValue("Жест «назад»", MATA_BACK[mataNav("back", 2)], true); break;\n'
         "                case ROW_CATEGORIES_HEADER: header(")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "                case ROW_TABLET:\n                case ROW_BACK:\n                case ROW_NEWS:\n                    return TYPE_SEEK;\n"
         "                case ROW_HUB: return TYPE_HUB;\n")
    start = "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST)"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    write_text(screen, text.replace(start, start + " || id == ROW_TABLET || id == ROW_BACK || id == ROW_NEWS"))
    print("MataGram navigation options were applied.")
    import mata_expressive
    mata_expressive.patch(upstream, read_text, write_text, replace_once, fail)
