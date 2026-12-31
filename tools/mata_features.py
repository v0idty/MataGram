# built-in client features with their own switches, patched straight into Java
import re

from mata_translate import add_translate
from mata_backup import JAVA as BACKUP_JAVA
from mata_ai import JAVA as AI_JAVA
from mata_calc import JAVA as CALC_JAVA

CONFIRM_JAVA = r'''package org.telegram.ui;

import android.content.Context;
import org.telegram.ui.ActionBar.AlertDialog;

public class MataFeatures {
    private static boolean confirmed;

    public static boolean on(String key) {
        if ("f_boost".equals(key)) return boost() != 0;
        if ("f_badge".equals(key)) return MataUsers.shared();
        if ("f_ai".equals(key)) return MataAi.ready();
        if ("f_calc".equals(key)) return MataCalc.enabled();
        if ("f_glass".equals(key)) return org.telegram.messenger.LiteMode.isEnabled(org.telegram.messenger.LiteMode.FLAG_LIQUID_GLASS);
        if ("f_distance".equals(key)) return org.telegram.messenger.SharedConfig.distanceSystemType != 0;
        if ("f_id_mode".equals(key)) return idMode() != 0;
        if ("f_translator".equals(key)) return MataTranslate.active();
        if ("f_translate_button".equals(key)) return translator().isContextTranslateEnabled();
        if ("f_translate_chat".equals(key)) return translator().isChatTranslateEnabled();
        return MataPlugins.prefs().getBoolean(key, false);
    }

    private static org.telegram.messenger.TranslateController translator() {
        return org.telegram.messenger.MessagesController
                .getInstance(org.telegram.messenger.UserConfig.selectedAccount).getTranslateController();
    }

    public static void toggle(String key) {
        boolean value = !on(key);
        if ("f_badge".equals(key)) MataUsers.toggle();
        else if ("f_translate_button".equals(key)) translator().setContextTranslateEnabled(value);
        else if ("f_translate_chat".equals(key)) translator().setChatTranslateEnabled(value);
        else MataPlugins.prefs().edit().putBoolean(key, value).apply();
    }

    /**
     * Hides stacked combining marks (Zalgo). Keeps up to two in a row, so ordinary accents stay,
     * and keeps the text length, so links and formatting do not shift.
     */
    public static CharSequence zalgo(CharSequence text) {
        if (text == null || !on("f_zalgo")) return text;
        android.text.SpannableStringBuilder out = null;
        int run = 0;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c >= 0xFE00 && c <= 0xFE0F) continue; // emoji variation selectors
            int type = Character.getType(c);
            if (type != Character.NON_SPACING_MARK && type != Character.ENCLOSING_MARK) {
                run = 0;
            } else if (++run > 2) {
                if (out == null) out = new android.text.SpannableStringBuilder(text);
                out.replace(i, i + 1, "\u2060");
            }
        }
        return out != null ? out : text;
    }

    /** "5 minutes ago" for a last seen within a day, or null to keep Telegram's own text. */
    public static String relativeOnline(int account, org.telegram.tgnet.TLRPC.User user) {
        if (!on("f_relative_online") || user == null || user.status == null || user.bot || user.self) return null;
        int seen = user.status.expires;
        if (seen <= 0) return null; // hidden time
        int ago = org.telegram.tgnet.ConnectionsManager.getInstance(account).getCurrentTime() - seen;
        if (ago < 0 || ago >= 86400) return null; // online now, or long ago
        if (ago < 60) return "был(а) только что";
        if (ago < 3600) return "был(а) " + plural(ago / 60, "минуту", "минуты", "минут") + " назад";
        return "был(а) " + plural(ago / 3600, "час", "часа", "часов") + " назад";
    }

    private static String plural(int n, String one, String few, String many) {
        int d = n % 10, h = n % 100;
        String word = d == 1 && h != 11 ? one : d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many;
        return n + " " + word;
    }

    private static final String[] ID_MODES = {"Скрыть", "Telegram API", "Bot API"};

    /** 0 hidden, 1 Telegram API, 2 Bot API; f_show_id stays the on/off switch. */
    private static int idMode() {
        return on("f_show_id") ? MataPlugins.prefs().getInt("mata_id_format", 1) : 0;
    }

    public static String idModeName() {
        return ID_MODES[idMode()];
    }

    public static void chooseId(Context context, Runnable done) {
        if (context == null) return;
        CharSequence[] items = ID_MODES.clone();
        items[idMode()] = "✓ " + idModeName();
        new AlertDialog.Builder(context).setTitle("Показывать ID и DC").setItems(items, (dialog, which) -> {
            android.content.SharedPreferences.Editor editor = MataPlugins.prefs().edit().putBoolean("f_show_id", which != 0);
            if (which != 0) editor.putInt("mata_id_format", which);
            editor.apply();
            done.run();
        }).setNegativeButton("Отмена", null).show();
    }

    public static String idValue(int account, long userId, long chatId) {
        if (userId != 0) return String.valueOf(userId);
        if (idMode() != 2) return String.valueOf(chatId);
        org.telegram.tgnet.TLRPC.Chat chat = org.telegram.messenger.MessagesController.getInstance(account).getChat(chatId);
        boolean channel = org.telegram.messenger.ChatObject.isChannel(chat);
        return String.valueOf(channel ? -(1000000000000L + chatId) : -chatId);
    }

    /** The data center is only known from the avatar, so it is left out without one. */
    public static String idLabel(int account, long userId, long chatId) {
        org.telegram.messenger.MessagesController controller = org.telegram.messenger.MessagesController.getInstance(account);
        int dc = 0;
        if (userId != 0) {
            org.telegram.tgnet.TLRPC.User user = controller.getUser(userId);
            if (user != null && user.photo != null) dc = user.photo.dc_id;
        } else {
            org.telegram.tgnet.TLRPC.Chat chat = controller.getChat(chatId);
            if (chat != null && chat.photo != null) dc = chat.photo.dc_id;
        }
        return "ID: " + idValue(account, userId, chatId) + (dc > 0 ? " • DC" + dc : "");
    }

    // user id and the month it was handed out, roughly; Telegram does not publish the real date
    private static final long[][] ID_DATES = {
            {2768409L, 1383264000L}, {54845238L, 1411257000L}, {101260938L, 1425600000L}, {171295414L, 1457481000L},
            {294851037L, 1479600000L}, {400169472L, 1501459000L}, {805158066L, 1563208000L}, {1974255900L, 1634000000L},
            {5000000000L, 1640000000L}, {6000000000L, 1678000000L}, {7000000000L, 1712000000L},
            {7485959633L, 1723000000L}, {8000000000L, 1744000000L}};

    private static String created(long id) {
        java.text.SimpleDateFormat format = new java.text.SimpleDateFormat("LLLL yyyy", new java.util.Locale("ru"));
        long[] last = ID_DATES[ID_DATES.length - 1];
        if (id > last[0]) return "позже: " + format.format(new java.util.Date(last[1] * 1000));
        for (int i = 1; i < ID_DATES.length; i++) {
            long[] a = ID_DATES[i - 1], b = ID_DATES[i];
            if (id > b[0]) continue;
            double part = Math.max(0, (id - a[0]) / (double) (b[0] - a[0]));
            long time = a[1] + (long) (part * (b[1] - a[1]));
            return "≈ " + format.format(new java.util.Date(time * 1000));
        }
        return "";
    }

    /** Second line of the ID row in a profile. */
    public static String idDetails(int account, long userId, long chatId) {
        String label = idLabel(account, userId, chatId);
        int at = label.indexOf(" • DC");
        String out = "ID";
        if (at >= 0) {
            int dc = Integer.parseInt(label.substring(at + 5));
            String place = dc == 1 || dc == 3 ? ", Miami, US" : dc == 2 || dc == 4 ? ", Amsterdam, NL"
                    : dc == 5 ? ", Singapore, SG" : "";
            out = "DC" + dc + place;
        }
        return userId != 0 ? out + "\nАккаунт создан " + created(userId) : out;
    }

    private static final String[] BOOST_MODES = {"Откл.", "Быстро", "Ультра"};

    /** 0 off, 1 fast, 2 ultra. */
    public static int boost() {
        return MataPlugins.prefs().getInt("mata_boost", 0);
    }

    public static String boostName() {
        return BOOST_MODES[boost()];
    }

    public static void chooseBoost(Context context, Runnable done) {
        if (context == null) return;
        org.telegram.ui.Components.SlideChooseView slider = new org.telegram.ui.Components.SlideChooseView(context);
        slider.setOptions(boost(), BOOST_MODES);
        slider.setCallback(index -> {
            MataPlugins.prefs().edit().putInt("mata_boost", index).apply();
            done.run();
        });
        new AlertDialog.Builder(context).setTitle("Ускорение загрузки")
                .setMessage("Ультра-ускорение может вызывать проблемы с загрузкой файлов на медленном интернет-соединении.")
                .setView(slider)
                .setPositiveButton("Готово", null).show();
    }

    /** Returns true when the send was put on hold until the person confirms it. */
    public static boolean ask(Context context, String key, String question, Runnable send) {
        if (confirmed || context == null || !on(key)) return false;
        new AlertDialog.Builder(context).setTitle("MataGram").setMessage(question)
                .setPositiveButton("Отправить", (dialog, which) -> {
                    confirmed = true;
                    try {
                        send.run();
                    } finally {
                        confirmed = false;
                    }
                })
                .setNegativeButton("Отмена", null).show();
        return true;
    }
}
'''

# row id, constant, preference key, title, subtitle, shape; titles are short so they are not cut off
MAIN_ROWS = [
    (122, "ROW_CONFIRM_STICKER", "f_confirm_sticker", "Подтверждать отправку", "Стикеры и GIF", "COOKIE"),
    (123, "ROW_CONFIRM_VOICE", "f_confirm_voice", "Прослушать сначала", "Голосовые и кружки", "SUN"),
    (124, "ROW_BACK_CAMERA", "f_back_camera", "Задняя камера", "Кружки с основной камеры", "CLOVER"),
    (125, "ROW_NO_NEXT_CHANNEL", "f_no_next_channel", "Не листать каналы", "Без перехода свайпом вверх", "BURST"),
    (1260, "ROW_ZALGO", "f_zalgo", "Фильтр Zalgo", "Убирает искажения текста", "COOKIE"),
    (1261, "ROW_TRANSLATE_BUTTON", "f_translate_button", "Кнопка «Перевести»", "В меню сообщения", "SUN"),
    (1262, "ROW_TRANSLATE_CHAT", "f_translate_chat", "Переводить чаты", "Все сообщения в чате", "CLOVER"),
    (1263, "ROW_TRANSLATOR", "f_translator", "Сервис перевода", "", "BURST"),
    (1264, "ROW_RELATIVE_ONLINE", "f_relative_online", "Время онлайна", "был(а) 5 минут назад", "SUN"),
    (1265, "ROW_ID_MODE", "f_id_mode", "Показывать ID и DC", "", "COOKIE"),
    (1266, "ROW_BOOST", "f_boost", "Ускорение загрузки", "", "BURST"),
    (1267, "ROW_BACKUP", "f_backup", "Бэкап настроек", "", "SUN"),
    (1268, "ROW_AI", "f_ai", "AI Chat", "", "COOKIE"),
    (1269, "ROW_CALC", "f_calc", "Вычисления", "", "SUN"),
    (1270, "ROW_DISTANCE", "f_distance", "Мера расстояния", "", "CLOVER"),
    (1271, "ROW_BADGE", "f_badge", "Мой значок", "Виден в MataGram", "COOKIE"),
    (1272, "ROW_GLASS", "f_glass", "Liquid Glass", "", "CLOVER"),
    (1273, "ROW_IOS_MENU", "f_ios_menu", "Меню как на iOS", "Значки справа", "COOKIE"),
    (1274, "ROW_IOS_SPRING", "f_ios_spring", "Пружинные переходы", "Как на iOS", "SUN"),
]

# rows that open a list instead of flipping, with the Java that names the current choice
CHOICE_ROWS = {
    "f_translator": ("MataTranslate.choose", "MataTranslate.name()"),
    "f_boost": ("MataFeatures.chooseBoost", "MataFeatures.boostName()"),
    "f_id_mode": ("MataFeatures.chooseId", "MataFeatures.idModeName()"),
    "f_backup": ("MataBackup.choose", "MataBackup.hint()"),
    "f_ai": ("MataAi.open", "MataAi.hint()"),
    "f_calc": ("MataCalc.open", "MataCalc.hint()"),
    "f_distance": ("MataCalc.chooseDistance", "MataCalc.distanceName()"),
    "f_glass": ("MataGlass.open", "MataGlass.hint()"),
}


# подстраницы «Основных»: название, подпись, форма значка, id строк внутри
GROUPS = [
    ("Отправка и листание", "Подтверждения, камера, каналы", "SUN", (122, 123, 124, 125)),
    ("Текст и перевод", "Перевод чатов, фильтр Zalgo", "CLOVER", (1261, 1262, 1263, 1260)),
    ("Профиль и статус", "Онлайн, ID, значок", "COOKIE", (1264, 1265, 1271)),
    ("Числа, время, уведомления", "Форматы и перемотка", "BURST", (70, 71, 154, 72)),
    ("Инструменты", "ИИ, вычисления, загрузка, бэкап", "SUN", (1268, 1269, 1270, 1266, 1267)),
]
GROUP_ROW = 1280


def add_groups(screen, read_text, write_text, replace_once):
    """Fold the long General page into subpages. Rows not listed in GROUPS stay on the page itself."""
    def change(old, new, what):
        write_text(screen, replace_once(read_text(screen), old, new, what))

    ids = ", ".join("{%s}" % ", ".join(map(str, rows)) for *_, rows in GROUPS)
    titles = ", ".join('"%s"' % title for title, *_ in GROUPS)
    last = GROUP_ROW + len(GROUPS) - 1
    change("    private void updateRows() {\n",
           "    private static final int PAGE_GROUP = 100;\n"
           f"    private static final int[][] MATA_GROUPS = {{{ids}}};\n"
           f"    private static final String[] MATA_GROUP_TITLES = {{{titles}}};\n\n"
           "    private void updateRows() {\n"
           "        updateAllRows();\n"
           "        if (page >= PAGE_GROUP) {\n"
           "            rows.removeIf(id -> id != ROW_RESTART);\n"
           "            for (int id : MATA_GROUPS[page - PAGE_GROUP]) rows.add(id);\n"
           "        } else if (page == PAGE_MAIN) {\n"
           "            for (int[] group : MATA_GROUPS) for (int id : group) rows.remove(Integer.valueOf(id));\n"
           "            int at = rows.contains(ROW_RESTART) ? 1 : 0;\n"
           f"            for (int i = 0; i < MATA_GROUPS.length; i++) rows.add(at++, {GROUP_ROW} + i);\n"
           "        }\n"
           "    }\n\n"
           "    private void updateAllRows() {\n", "the grouped rows")
    change("    private String pageTitle() {\n",
           "    private String pageTitle() {\n"
           "        if (page >= PAGE_GROUP) return MATA_GROUP_TITLES[page - PAGE_GROUP];\n", "the group titles")
    change("        } else if (id == ROW_NO_TAIL) {\n",
           f"        }} else if (id >= {GROUP_ROW} && id <= {last}) {{\n"
           f"            presentFragment(new MaterialGramSettingsActivity(PAGE_GROUP + id - {GROUP_ROW}));\n"
           "        } else if (id == ROW_NO_TAIL) {\n", "the group clicks")
    change("                case ROW_MAIN_INFO: info(",
           "".join(f'                case {GROUP_ROW + i}: ((MaterialGramCategoryCell) holder.itemView).set("{title}", "{sub}", '
                   f"R.drawable.mg_icon_chats, MaterialGramShapes.{shape}, true, {'true' if i < len(GROUPS) - 1 else 'false'}); break;\n"
                   for i, (title, sub, shape, _) in enumerate(GROUPS))
           + "                case ROW_MAIN_INFO: info(", "the group bindings")
    change("                case ROW_HUB: return TYPE_HUB;\n",
           "".join(f"                case {GROUP_ROW + i}:\n" for i in range(len(GROUPS)))
           + "                    return TYPE_CATEGORY;\n                case ROW_HUB: return TYPE_HUB;\n", "the group view types")
    # separate statements: later patches look for the start of the "return (...)" lines, so those stay as they are
    change("    private boolean isToggleRow(int id) {\n",
           "    private boolean isToggleRow(int id) {\n"
           f"            if (id >= {GROUP_ROW} && id <= {last}) return true;\n", "the group dividers")
    change("public boolean isEnabled(RecyclerView.ViewHolder holder) {\n",
           "public boolean isEnabled(RecyclerView.ViewHolder holder) {\n"
           "            final int at = holder.getAdapterPosition();\n"
           f"            if (at >= 0 && at < rows.size() && rows.get(at) >= {GROUP_ROW} && rows.get(at) <= {last}) return true;\n",
           "the group taps")


def add_main_rows(screen, read_text, write_text, replace_once):
    """Put the client features on the General page, in the same style as its other switches."""
    def before(anchor, new, what):
        write_text(screen, replace_once(read_text(screen), anchor, new + anchor, what))

    before("    private static final int ROW_CAT_PLUGINS = 120;\n",
           "".join(f"    private static final int {name} = {number};\n" for number, name, *_ in MAIN_ROWS),
           "the feature row ids")
    before("            rows.add(ROW_SEEK_DURATION);\n",
           "".join(f"            rows.add({name});\n" for _, name, *_ in MAIN_ROWS),
           "the feature rows")
    before("        } else if (id == ROW_NO_TAIL) {\n",
           "".join(f"        }} else if (id == {name}) {{\n"
                   + ("            final int row = position;\n"
                      f"            {CHOICE_ROWS[key][0]}(getParentActivity(), () -> adapter.notifyItemChanged(row));\n"
                      if key in CHOICE_ROWS else
                      f"            MataFeatures.toggle(\"{key}\");\n"
                      f"            adapter.notifyItemChanged(position);\n")
                   for _, name, key, *_ in MAIN_ROWS),
           "the feature clicks")
    before("                case ROW_MAIN_INFO: info(",
           "".join(f"                case {name}: ((MaterialGramCategoryCell) holder.itemView).setToggle(\"{title}\", {CHOICE_ROWS[key][1] if key in CHOICE_ROWS else chr(34) + sub + chr(34)}, "
                   f"R.drawable.mg_icon_chats, MaterialGramShapes.{shape}, MataFeatures.on(\"{key}\"), "
                   f"position + 1 < rows.size() && isToggleRow(rows.get(position + 1))); break;\n"
                   for _, name, key, title, sub, shape in MAIN_ROWS),
           "the feature bindings")
    before("                case ROW_HUB: return TYPE_HUB;\n",
           "".join(f"                case {name}:\n" for _, name, *_ in MAIN_ROWS) + "                    return TYPE_TOGGLE;\n",
           "the feature view types")
    # both the clickable check and the divider check start the same way
    start = "return id == ROW_NAV_TOGGLE"
    code = read_text(screen)
    if code.count(start) != 2:
        raise SystemExit("MataGram: expected two toggle lists, found %d" % code.count(start))
    write_text(screen, code.replace(start, "return (id >= ROW_CONFIRM_STICKER && id <= ROW_NO_NEXT_CHANNEL) || (id >= ROW_ZALGO && id <= ROW_IOS_SPRING) || id == ROW_NAV_TOGGLE"))


def add_id_row(profile, read_text, write_text, replace_once):
    """A separate row under the username: ID, data center and the rough age of the account."""
    def change(old, new, what):
        write_text(profile, replace_once(read_text(profile), old, new, what))

    change("    private int usernameRow;\n", "    private int usernameRow;\n    private int mataIdRow;\n", "the ID row field")
    change("        usernameRow = -1;\n", "        usernameRow = -1;\n        mataIdRow = -1;\n", "the ID row reset")
    code, count = re.subn(r"(?m)^([ \t]+)usernameRow = rowCount\+\+;\n",
                          lambda m: m.group(0) + m.group(1)
                          + 'if (org.telegram.ui.MataFeatures.on("f_show_id")) mataIdRow = rowCount++;\n',
                          read_text(profile))
    if count < 1:
        raise SystemExit("MataGram: the username rows were not found")
    write_text(profile, code)
    change("position == usernameRow || position == setUsernameRow) {\n                return VIEW_TYPE_TEXT_DETAIL_MULTILINE;",
           "position == usernameRow || position == setUsernameRow || position == mataIdRow) {\n"
           "                return VIEW_TYPE_TEXT_DETAIL_MULTILINE;", "the ID row type")
    binding = "                    } else if (position == usernameRow) {\n                        String username = null;\n"
    change(binding,
           "                    } else if (position == mataIdRow) {\n"
           "                        detailCell.setTextAndValue(org.telegram.ui.MataFeatures.idValue(currentAccount, userId, chatId),\n"
           "                                org.telegram.ui.MataFeatures.idDetails(currentAccount, userId, chatId), false);\n"
           + binding, "the ID row text")
    click = "            } else if (position == usernameRow) {\n                processOnClickOrPress("
    change(click,
           "            } else if (position == mataIdRow) {\n"
           "                org.telegram.messenger.AndroidUtilities.addToClipboard(org.telegram.ui.MataFeatures.idValue(currentAccount, userId, chatId));\n"
           "                android.widget.Toast.makeText(getParentActivity(), \"ID скопирован\", android.widget.Toast.LENGTH_SHORT).show();\n"
           + click, "the ID row click")
    put = "            put(++pointer, usernameRow, sparseIntArray);\n"
    change(put, put + "            put(++pointer, mataIdRow, sparseIntArray);\n", "the ID row diff")


def add_features(ui, read_text, write_text, replace_once):
    def change(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    write_text(ui / "MataFeatures.java", CONFIRM_JAVA)
    write_text(ui / "MataBackup.java", BACKUP_JAVA)
    write_text(ui / "MataAi.java", AI_JAVA)
    write_text(ui / "MataCalc.java", CALC_JAVA)
    change(ui / "Components" / "EditTextCaption.java",
           "        setClipToPadding(true);\n    }\n\n    protected void onLineCountChanged",
           "        setClipToPadding(true);\n        org.telegram.ui.MataCalc.attach(this);\n    }\n\n    protected void onLineCountChanged",
           "the message input calculator")
    add_translate(ui, read_text, write_text, replace_once)

    # faster downloads: bigger parts and more of them at once
    parts = "        maxCdnParts = (int) (FileLoader.DEFAULT_MAX_FILE_SIZE / downloadChunkSizeBig);\n"
    change(ui.parent / "messenger" / "FileLoadOperation.java", parts,
           "        final int boost = org.telegram.ui.MataFeatures.boost();\n"
           "        if (boost > 0 && !forceSmallChunk && !isStory) {\n"
           "            downloadChunkSizeBig = 1024 * 512;\n"
           "            maxDownloadRequests = maxDownloadRequestsBig = boost == 2 ? 12 : 8;\n"
           "        }\n" + parts, "the download speed")

    # relative last seen: wrap Telegram's status text
    signature = "formatUserStatus(int currentAccount, TLRPC.User user, boolean[] isOnline, boolean[] madeShorter) {\n"
    change(ui.parent / "messenger" / "LocaleController.java", "    public static String " + signature,
           "    public static String " + signature +
           "        String relative = org.telegram.ui.MataFeatures.relativeOnline(currentAccount, user);\n"
           "        if (relative != null) return relative;\n"
           "        return formatExactUserStatus(currentAccount, user, isOnline, madeShorter);\n"
           "    }\n\n"
           "    private static String formatExactUserStatus(int currentAccount, TLRPC.User user, boolean[] isOnline, boolean[] madeShorter) {\n",
           "the last seen text")

    # Zalgo filter: only what is shown changes, the stored message stays as it was
    message = ui.parent / "messenger" / "MessageObject.java"
    layout = "    public void generateLayout(TLRPC.User fromUser) {\n"
    change(message, layout, layout +
           "        messageText = org.telegram.ui.MataFeatures.zalgo(messageText);\n", "the message text layout")
    change(message, "    public void generateCaption() {\n",
           "    public void generateCaption() {\n"
           "        generateRawCaption();\n"
           "        caption = org.telegram.ui.MataFeatures.zalgo(caption);\n"
           "    }\n\n"
           "    private void generateRawCaption() {\n", "the media caption")
    add_main_rows(ui / "MaterialGramSettingsActivity.java", read_text, write_text, replace_once)
    add_groups(ui / "MaterialGramSettingsActivity.java", read_text, write_text, replace_once)

    # ID in the profile menu
    profile = ui / "ProfileActivity.java"
    add_id_row(profile, read_text, write_text, replace_once)
    line = "        otherItem.removeAllSubItems();\n        animatingItem = null;\n"
    change(profile, line, line +
           '        if (MataFeatures.on("f_show_id") && (userId != 0 || chatId != 0)) {\n'
           '            otherItem.addSubItem(990001, R.drawable.msg_copy, org.telegram.ui.MataFeatures.idLabel(currentAccount, userId, chatId));\n'
           '        }\n', "the profile menu")
    click = "            public void onItemClick(final int id) {\n                if (getParentActivity() == null) {\n                    return;\n                }\n"
    change(profile, click, click +
           '                if (id == 990001) {\n'
           '                    org.telegram.messenger.AndroidUtilities.addToClipboard(org.telegram.ui.MataFeatures.idValue(currentAccount, userId, chatId));\n'
           '                    android.widget.Toast.makeText(getParentActivity(), "ID скопирован", android.widget.Toast.LENGTH_SHORT).show();\n'
           '                    return;\n'
           '                }\n', "the profile menu click")

    # stickers and GIFs
    enter = ui / "Components" / "ChatActivityEnterView.java"
    sticker = "    public void onStickerSelected(TLRPC.Document sticker, String query, Object parent, MessageObject.SendAnimationData sendAnimationData, boolean clearsInputField, boolean notify, int scheduleDate, int scheduleRepeatPeriod) {\n"
    change(enter, sticker, sticker +
           '        if (scheduleDate == 0 && !isInScheduleMode() && org.telegram.ui.MataFeatures.ask(getContext(), "f_confirm_sticker", "Отправить стикер?",\n'
           '                () -> onStickerSelected(sticker, query, parent, sendAnimationData, clearsInputField, notify, scheduleDate, scheduleRepeatPeriod))) return;\n',
           "the sticker send")
    gif = "            public void onGifSelected(View view, Object gif, String query, Object parent, boolean notify, int scheduleDate, int scheduleRepeatPeriod, MediaController.PhotoEntry entry, boolean invertMedia) {\n"
    change(enter, gif, gif +
           '                if (scheduleDate == 0 && !isInScheduleMode() && org.telegram.ui.MataFeatures.ask(getContext(), "f_confirm_sticker", "Отправить GIF?",\n'
           '                        () -> onGifSelected(view, gif, query, parent, notify, scheduleDate, scheduleRepeatPeriod, entry, invertMedia))) return;\n',
           "the GIF send")

    # voice and round messages stop into Telegram's own preview instead of being sent at once
    anchor = ("if (hasRecordVideo && isInVideoMode()) {\n"
              "                                if (AlertsCreator.needsPaidMessageAlert(")
    preview = ('if (recordingAudioVideo && !isInScheduleMode() && org.telegram.ui.MataFeatures.on("f_confirm_voice")) {\n'
               '                                if (hasRecordVideo && isInVideoMode()) {\n'
               '                                    delegate.needStartRecordVideo(3, true, 0, 0, voiceOnce ? 0x7FFFFFFF : 0, effectId, 0);\n'
               '                                } else {\n'
               '                                    delegate.needStartRecordAudio(0);\n'
               '                                    MediaController.getInstance().stopRecording(2, true, 0, voiceOnce, 0);\n'
               '                                }\n'
               '                                return true;\n'
               '                            }\n'
               '                            ')
    code = read_text(enter)
    if code.count(anchor) != 2:
        raise SystemExit("MataGram: expected two voice send places, found %d" % code.count(anchor))
    write_text(enter, code.replace(anchor, preview + anchor))

    camera = ui / "Components" / "InstantCameraView2.java"
    change(camera, ".setInitialFacing(SharedSettings.roundVideoLastCamera.get())",
           '.setInitialFacing(org.telegram.ui.MataFeatures.on("f_back_camera")\n'
           '                        ? RoundVideoSession.CameraFacing.BACK : SharedSettings.roundVideoLastCamera.get())',
           "the round video camera")

    change(ui / "ChatActivity.java", "final boolean allowPullingDownScroll = !isInPollAddOptionMode() && !hasSelectedMessages();",
           'final boolean allowPullingDownScroll = !isInPollAddOptionMode() && !hasSelectedMessages() && !org.telegram.ui.MataFeatures.on("f_no_next_channel");',
           "the next channel pull")
