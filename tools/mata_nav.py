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

    screen = java / "ui" / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the navigation options: " + old.strip())

    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n"
         "    private static final int ROW_TABLET = 220;\n"
         "    private static final int ROW_BACK = 221;\n"
         '    private static final String[] MATA_TABLET = {"Авто", "Всегда", "Никогда"};\n'
         '    private static final String[] MATA_BACK = {"Откл.", "Слабо", "Обычно", "Сильно", "Макс"};\n'
         "\n"
         "    private int mataNav(String key, int fallback) {\n"
         "        return org.telegram.messenger." + pref + "(key, fallback);\n"
         "    }\n"
         "\n"
         "    private void mataChoose(String key, String[] names) {\n"
         "        new android.app.AlertDialog.Builder(getParentActivity()).setItems(names, (dialog, which) -> {\n"
         '            org.telegram.messenger.ApplicationLoader.applicationContext.getSharedPreferences("mata_nav", 0).edit().putInt(key, which).apply();\n'
         "            adapter.notifyDataSetChanged();\n"
         '            if (key.equals("tablet")) android.widget.Toast.makeText(getParentActivity(), "Перезапусти приложение", android.widget.Toast.LENGTH_LONG).show();\n'
         "        }).show();\n"
         "    }\n")
    once("            rows.add(ROW_NAV_INFO);\n",
         "            rows.add(ROW_TABLET);\n            rows.add(ROW_BACK);\n            rows.add(ROW_NAV_INFO);\n")
    once("        } else if (id == ROW_CAT_APPEARANCE) {\n",
         '        } else if (id == ROW_TABLET) {\n            mataChoose("tablet", MATA_TABLET);\n'
         '        } else if (id == ROW_BACK) {\n            mataChoose("back", MATA_BACK);\n'
         "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("                case ROW_CATEGORIES_HEADER: header(",
         '                case ROW_TABLET: ((org.telegram.ui.Cells.TextSettingsCell) holder.itemView).setTextAndValue("Планшетный режим", MATA_TABLET[mataNav("tablet", 0)], true); break;\n'
         '                case ROW_BACK: ((org.telegram.ui.Cells.TextSettingsCell) holder.itemView).setTextAndValue("Жест «назад»", MATA_BACK[mataNav("back", 2)], true); break;\n'
         "                case ROW_CATEGORIES_HEADER: header(")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "                case ROW_TABLET:\n                case ROW_BACK:\n                    return TYPE_SEEK;\n"
         "                case ROW_HUB: return TYPE_HUB;\n")
    start = "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST)"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    write_text(screen, text.replace(start, start + " || id == ROW_TABLET || id == ROW_BACK"))
    print("MataGram navigation options were applied.")
