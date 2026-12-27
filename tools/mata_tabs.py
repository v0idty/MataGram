"""Новости и Контакты в нижней панели одновременно."""


def patch(upstream, read_text, write_text, replace_once, fail):
    path = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "MainTabsActivity.java"
    text = read_text(path)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "both News and Contacts: " + old.strip()[:60])

    once("TABS_COUNT = 4;", "TABS_COUNT = 5;")
    # Порядок страниц: [Новости], Чаты, Контакты, Звонки/Настройки, Профиль
    once("        return newsTabShown ? 0 : 1;\n", "        return positionChats() + 1;\n")
    once("    private static final int POSITION_CALLS_OR_SETTINGS = 2;\n",
         "    private int positionCalls() {\n        return positionChats() + 2;\n    }\n")
    once("    private static final int POSITION_PROFILE = 3;\n",
         "    private int positionProfile() {\n        return positionChats() + 3;\n    }\n")
    once("            case INDEX_NEWS:\n            case INDEX_CONTACTS:",
         "            case INDEX_NEWS: return 0;\n            case INDEX_CONTACTS:")
    once("        if (newsTabShown) {\n            tabs[INDEX_CONTACTS].setCounter(null, true, false);\n            return;\n        }\n", "")
    once("        return TABS_COUNT;\n", "        return positionChats() + 4;\n")
    once("        if (position == positionNewsOrContacts()) {\n            if (newsTabShown) {\n                return new NewsActivity();\n            }\n",
         "        if (newsTabShown && position == 0) {\n            return new NewsActivity();\n        }\n        if (position == positionNewsOrContacts()) {\n")
    # Число страниц меняется только после перезапуска
    once("        final boolean news = getMessagesController().newsFeedAllowed();\n",
         "        final boolean news = newsTabShown;\n")
    once("tabs[INDEX_CONTACTS], !newsTabShown, animated", "tabs[INDEX_CONTACTS], true, animated")
    once("i == INDEX_CONTACTS ? !newsTabShown : ", "i == INDEX_CONTACTS ? true : ")

    text = text.replace("POSITION_CALLS_OR_SETTINGS", "positionCalls()").replace("POSITION_PROFILE", "positionProfile()")
    text = text.replace("{@link #positionCalls()}", "the Calls page")
    write_text(path, text)
    print("News and Contacts tabs are both enabled.")
