"""Раздел «Чаты»: значок «изменено», онлайн в группах, число пересылок и меню сообщения."""

MENU = r'''package org.telegram.ui;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.net.Uri;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLoader;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.MessageObject;
import org.telegram.messenger.MessagesController;
import org.telegram.messenger.R;
import org.telegram.messenger.SendMessagesHelper;
import org.telegram.messenger.UserConfig;
import org.telegram.ui.ActionBar.AlertDialog;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.Locale;

/** Extra items of the message menu. */
public final class MataMessageMenu {
    private static final int FIRST = 900, COPY_PHOTO = 900, SAVE = 901, REPEAT = 902, CLEAR = 903,
            HISTORY = 904, DETAILS = 905, MORE = 906;

    private MataMessageMenu() {
    }

    private static boolean on(String key) {
        return MaterialGramSettings.flag(key);
    }

    public static boolean isOurs(int option) {
        return option >= FIRST && option <= MORE;
    }

    public static void fill(MessageObject message, int account, int reportOption,
                            ArrayList<Integer> icons, ArrayList<CharSequence> items, ArrayList<Integer> options) {
        if (message == null || options.isEmpty()) return;
        if (on("menu_no_report")) {
            final int at = options.indexOf(reportOption);
            if (at >= 0) {
                options.remove(at);
                items.remove(at);
                icons.remove(at);
            }
        }
        if (message.getId() <= 0 || (message.isHiddenSensitive() && !message.isMediaSpoilersRevealed)) return;
        final boolean group = on("menu_group");
        final ArrayList<Integer> extra = extra(message, account);
        boolean more = false;
        for (int option : extra) {
            // grouped: everything except copying the photo goes under one "more" item
            if (group && option != COPY_PHOTO) {
                more = true;
                continue;
            }
            add(option, icons, items, options);
        }
        if (more) add(MORE, icons, items, options);
    }

    private static ArrayList<Integer> extra(MessageObject message, int account) {
        final ArrayList<Integer> result = new ArrayList<>();
        // protected chats forbid copying and forwarding
        final boolean free = !message.messageOwner.noforwards && !MessagesController.getInstance(account).isPeerNoForwards(message.getDialogId());
        if (on("menu_copy_photo") && free && message.isPhoto()) result.add(COPY_PHOTO);
        if (on("menu_save") && free && message.canForwardMessage()
                && message.getDialogId() != UserConfig.getInstance(account).getClientUserId()) result.add(SAVE);
        if (on("menu_repeat") && free && message.canForwardMessage()) result.add(REPEAT);
        if (on("menu_clear") && file(message, account) != null) result.add(CLEAR);
        if (on("menu_history") && MataHistory.has(account, message.getDialogId(), message.getId())) result.add(HISTORY);
        if (on("menu_details")) result.add(DETAILS);
        return result;
    }

    private static String name(int option) {
        switch (option) {
            case COPY_PHOTO: return "Копировать фото";
            case SAVE: return "Сохранить";
            case REPEAT: return "Повторить";
            case CLEAR: return "Очистить";
            case HISTORY: return "История сообщения";
            case DETAILS: return "Детали";
            default: return "Ещё";
        }
    }

    private static void add(int option, ArrayList<Integer> icons, ArrayList<CharSequence> items, ArrayList<Integer> options) {
        final int icon;
        switch (option) {
            case COPY_PHOTO: icon = R.drawable.msg_copy; break;
            case SAVE: icon = R.drawable.msg_saved; break;
            case REPEAT: icon = R.drawable.msg_retry; break;
            case CLEAR: icon = R.drawable.msg_clear; break;
            case HISTORY: icon = R.drawable.msg_log; break;
            case DETAILS: icon = R.drawable.msg_info; break;
            default: icon = R.drawable.msg_actions; break;
        }
        options.add(option);
        items.add(name(option));
        icons.add(icon);
    }

    public static void run(Context context, int account, int option, MessageObject message, ArrayList<MessageObject> album) {
        if (context == null || message == null) return;
        final ArrayList<MessageObject> all = new ArrayList<>();
        if (album != null) all.addAll(album);
        else all.add(message);
        try {
            switch (option) {
                case COPY_PHOTO:
                    copyPhoto(message, account);
                    break;
                case SAVE:
                    SendMessagesHelper.getInstance(account).sendMessage(all, UserConfig.getInstance(account).getClientUserId(), false, false, true, 0, 0);
                    toast("Сохранено в «Избранное»");
                    break;
                case REPEAT:
                    // a copy without the "forwarded from" line
                    SendMessagesHelper.getInstance(account).sendMessage(all, message.getDialogId(), true, false, true, 0, 0);
                    break;
                case CLEAR: {
                    int removed = 0;
                    for (MessageObject one : all) {
                        final File file = file(one, account);
                        if (file != null && file.delete()) {
                            one.mediaExists = false;
                            removed++;
                        }
                    }
                    toast(removed > 0 ? "Файл удалён с телефона" : "Не удалось удалить файл");
                    break;
                }
                case HISTORY:
                    show(context, "История сообщения", MataHistory.text(account, message.getDialogId(), message.getId()));
                    break;
                case DETAILS:
                    show(context, "Детали", details(message, account));
                    break;
                case MORE: {
                    final ArrayList<Integer> extra = extra(message, account);
                    extra.remove(Integer.valueOf(COPY_PHOTO));
                    final CharSequence[] names = new CharSequence[extra.size()];
                    for (int i = 0; i < names.length; i++) names[i] = name(extra.get(i));
                    new AlertDialog.Builder(context)
                            .setItems(names, (dialog, which) -> run(context, account, extra.get(which), message, album))
                            .show();
                    break;
                }
            }
        } catch (Exception e) {
            FileLog.e(e);
            toast("Ошибка: " + e.getMessage());
        }
    }

    private static File file(MessageObject message, int account) {
        if (message.messageOwner.media == null) return null;
        final File file = FileLoader.getInstance(account).getPathToMessage(message.messageOwner);
        return file != null && file.isFile() ? file : null;
    }

    private static void copyPhoto(MessageObject message, int account) throws Exception {
        final Context app = ApplicationLoader.applicationContext;
        final File source = file(message, account);
        if (source == null) {
            toast("Сначала загрузите фото");
            return;
        }
        final File copy = new File(app.getExternalCacheDir(), "mata_copy.jpg");
        try (InputStream in = new FileInputStream(source); OutputStream out = new FileOutputStream(copy)) {
            final byte[] buffer = new byte[65536];
            int read;
            while ((read = in.read(buffer)) > 0) out.write(buffer, 0, read);
        }
        final Uri uri = FileProvider.getUriForFile(app, ApplicationLoader.getApplicationId() + ".provider", copy);
        final ClipboardManager clipboard = (ClipboardManager) app.getSystemService(Context.CLIPBOARD_SERVICE);
        clipboard.setPrimaryClip(ClipData.newUri(app.getContentResolver(), "photo", uri));
        toast("Фото скопировано");
    }

    private static String details(MessageObject message, int account) {
        final SimpleDateFormat format = new SimpleDateFormat("dd.MM.yyyy HH:mm:ss", Locale.getDefault());
        final StringBuilder text = new StringBuilder();
        text.append("ID сообщения: ").append(message.getId());
        text.append("\nID чата: ").append(message.getDialogId());
        text.append("\nID отправителя: ").append(message.getFromChatId());
        text.append("\nОтправлено: ").append(format.format(new Date(message.messageOwner.date * 1000L)));
        if (message.messageOwner.edit_date != 0) {
            text.append("\nИзменено: ").append(format.format(new Date(message.messageOwner.edit_date * 1000L)));
        }
        if (message.messageOwner.views > 0) text.append("\nПросмотры: ").append(message.messageOwner.views);
        if (message.messageOwner.forwards > 0) text.append("\nПересылки: ").append(message.messageOwner.forwards);
        final File file = file(message, account);
        if (file != null) {
            text.append("\nФайл: ").append(file.getName());
            text.append("\nРазмер: ").append(AndroidUtilities.formatFileSize(file.length()));
        }
        return text.toString();
    }

    private static void show(Context context, String title, String text) {
        new AlertDialog.Builder(context).setTitle(title).setMessage(text).setPositiveButton("OK", null).show();
    }

    private static void toast(String text) {
        Toast.makeText(ApplicationLoader.applicationContext, text, Toast.LENGTH_SHORT).show();
    }
}
'''

HISTORY = r'''package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;

import org.telegram.SQLite.SQLiteCursor;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.MessagesStorage;
import org.telegram.tgnet.NativeByteBuffer;
import org.telegram.tgnet.TLRPC;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.Locale;

/** Telegram gives no edit history, so the old text is kept on the phone when an edit arrives. */
public final class MataHistory {
    private MataHistory() {
    }

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("mata_history", Context.MODE_PRIVATE);
    }

    private static String key(int account, long dialogId, int mid) {
        return account + ":" + dialogId + ":" + mid;
    }

    /** Must be called before the edited messages are written over the old ones. */
    public static void keep(int account, long dialogId, ArrayList<TLRPC.Message> edited) {
        if (!MaterialGramSettings.flag("menu_history")) return;
        final ArrayList<TLRPC.Message> messages = new ArrayList<>(edited);
        final MessagesStorage storage = MessagesStorage.getInstance(account);
        storage.getStorageQueue().postRunnable(() -> {
            for (TLRPC.Message message : messages) {
                SQLiteCursor cursor = null;
                try {
                    cursor = storage.getDatabase().queryFinalized("SELECT data FROM messages_v2 WHERE mid = " + message.id + " AND uid = " + dialogId);
                    if (cursor.next()) {
                        final NativeByteBuffer data = cursor.byteBufferValue(0);
                        if (data != null) {
                            final TLRPC.Message old = TLRPC.Message.TLdeserialize(data, data.readInt32(false), false);
                            data.reuse();
                            if (old != null && old.message != null && old.message.length() > 0 && !old.message.equals(message.message)) {
                                add(key(account, dialogId, message.id), old);
                            }
                        }
                    }
                } catch (Exception e) {
                    FileLog.e(e);
                } finally {
                    if (cursor != null) cursor.dispose();
                }
            }
        });
    }

    private static void add(String key, TLRPC.Message old) {
        final long date = (old.edit_date != 0 ? old.edit_date : old.date) * 1000L;
        final String when = new SimpleDateFormat("dd.MM.yyyy HH:mm", Locale.getDefault()).format(new Date(date));
        prefs().edit().putString(key, prefs().getString(key, "") + when + "\n" + old.message + "\n\n").apply();
    }

    public static boolean has(int account, long dialogId, int mid) {
        return prefs().contains(key(account, dialogId, mid));
    }

    public static String text(int account, long dialogId, int mid) {
        return prefs().getString(key(account, dialogId, mid), "").trim();
    }
}
'''

TOGGLES = (  # row, key, title, subtitle
    ("EDIT_ICON", "edit_icon", "Значок вместо «изменено»", "Карандаш рядом со временем"),
    ("ONLINE_DOT", "chat_online", "Онлайн в группах", "Зелёная точка на аватарке в чате"),
    ("FORWARD_COUNT", "forward_count", "Число пересылок", "Рядом с просмотрами в каналах"),
    ("NIGHT_AUTO", "night_auto", "Тёмная тема ночью", "Днём светлая, ночью тёмная"),
)
ITEMS = ("Копировать фото", "Сохранить", "Повторить", "Очистить", "История сообщения", "Пожаловаться", "Детали")
KEYS = ("menu_copy_photo", "menu_save", "menu_repeat", "menu_clear", "menu_history", "menu_no_report", "menu_details")

METHODS = """
    private static final String[] MM_NAMES = {%s};
    private static final String[] MM_KEYS = {%s};
    private boolean mmOpen;

    private boolean mmOn(int item) {
        // the report item is there by default, so its key means "hidden"
        return MaterialGramSettings.flag(MM_KEYS[item]) != MM_KEYS[item].equals("menu_no_report");
    }

    private int mmEnabled() {
        int on = 0;
        for (int i = 0; i < MM_KEYS.length; i++) if (mmOn(i)) on++;
        return on;
    }

    private void mmClick(int position, boolean onSwitch) {
        final int id = rows.get(position);
        if (id == ROW_MM_GROUP && !onSwitch) {
            mmOpen = !mmOpen;
            updateRows();
            adapter.notifyItemChanged(position, ROW_MM_GROUP);
            if (mmOpen) {
                adapter.notifyItemRangeInserted(position + 1, MM_KEYS.length);
            } else {
                adapter.notifyItemRangeRemoved(position + 1, MM_KEYS.length);
            }
            return;
        }
        if (id == ROW_MM_GROUP) {
            final boolean turnOn = mmEnabled() < MM_KEYS.length;
            for (int i = 0; i < MM_KEYS.length; i++) if (mmOn(i) != turnOn) MaterialGramSettings.toggleFlag(MM_KEYS[i]);
        } else {
            MaterialGramSettings.toggleFlag(MM_KEYS[id - ROW_MM_GROUP - 1]);
        }
        adapter.notifyItemRangeChanged(rows.indexOf(ROW_MM_GROUP), mmOpen ? MM_KEYS.length + 1 : 1, ROW_MM_GROUP);
    }

    private void mmBind(MataGroupCell cell, int id) {
        if (id == ROW_MM_GROUP) {
            final int on = mmEnabled();
            cell.setHeader(id, "Меню сообщения  " + on + "/" + MM_KEYS.length, on > 0, mmOpen);
        } else {
            final int item = id - ROW_MM_GROUP - 1;
            cell.setItem(id, MM_NAMES[item], mmOn(item));
        }
    }
""" % (", ".join('"%s"' % n for n in ITEMS), ", ".join('"%s"' % k for k in KEYS))


# Telegram's own scheduled night mode, behind one switch
NIGHT = r'''package org.telegram.ui;

import org.telegram.ui.ActionBar.Theme;

public final class MataNightTheme {
    private MataNightTheme() {
    }

    public static boolean on() {
        return Theme.selectedAutoNightType == Theme.AUTO_NIGHT_TYPE_SCHEDULED;
    }

    public static void toggle() {
        Theme.selectedAutoNightType = on() ? Theme.AUTO_NIGHT_TYPE_NONE : Theme.AUTO_NIGHT_TYPE_SCHEDULED;
        Theme.saveAutoNightThemeConfig();
        Theme.checkAutoNightThemeConditions();
    }
}
'''


# 18+ material stays closed unless the switch is on; it only ever restricts what Telegram allows
ADULT = r'''package org.telegram.ui;

import android.widget.Toast;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.MessagesController;
import org.telegram.tgnet.TLRPC;

public final class MataAdult {
    private MataAdult() {
    }

    public static boolean allowed() {
        return MaterialGramSettings.flag("show_adult");
    }

    public static void explain() {
        Toast.makeText(ApplicationLoader.applicationContext, "Материалы 18+ скрыты", Toast.LENGTH_SHORT).show();
    }

    public static boolean chatBlocked(int account, long dialogId) {
        if (allowed() || dialogId >= 0) return false;
        final TLRPC.Chat chat = MessagesController.getInstance(account).getChat(-dialogId);
        if (chat == null || chat.restriction_reason == null) return false;
        for (TLRPC.RestrictionReason reason : chat.restriction_reason) {
            if ("sensitive".equals(reason.reason)) return true;
        }
        return false;
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    java = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = java / "ui"
    write_text(ui / "MataMessageMenu.java", MENU)
    write_text(ui / "MataHistory.java", HISTORY)
    write_text(ui / "MataNightTheme.java", NIGHT)
    write_text(ui / "MataAdult.java", ADULT)

    message_path = java / "messenger" / "MessageObject.java"
    write_text(message_path, replace_once(
        read_text(message_path),
        "return isSensitive() && !MessagesController.getInstance(currentAccount).showSensitiveContent();",
        "return isSensitive() && (!org.telegram.ui.MataAdult.allowed()\n"
        "                || !MessagesController.getInstance(currentAccount).showSensitiveContent());",
        "the hidden 18+ check"))

    cell = ui / "Cells" / "ChatMessageCell.java"
    reveal = "delegate.didPressRevealSensitiveContent(this);"
    code = read_text(cell)
    if code.count(reveal) != 2:
        fail("Expected two 18+ reveal places, found %d" % code.count(reveal))
    write_text(cell, code.replace(
        reveal, "if (org.telegram.ui.MataAdult.allowed()) " + reveal
        + " else org.telegram.ui.MataAdult.explain();"))

    chat_path = ui / "ChatActivity.java"
    check = "getMessagesController().checkSensitive(this, dialog_id, load, this::finishFragment);"
    write_text(chat_path, replace_once(
        read_text(chat_path), check,
        "if (org.telegram.ui.MataAdult.chatBlocked(currentAccount, dialog_id)) {\n"
        "            org.telegram.ui.MataAdult.explain();\n"
        "            AndroidUtilities.runOnUIThread(this::finishFragment);\n"
        "        } else {\n"
        "            " + check + "\n"
        "        }", "the 18+ channel check"))

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    chat = ui / "ChatActivity.java"
    edit(chat, "                        imageReceiver.draw(canvas);\n                        canvas.restore();\n",
         "                        imageReceiver.draw(canvas);\n"
         "                        if (mcell instanceof ChatMessageCell) {\n"
         "                            mataOnlineDot(canvas, (ChatMessageCell) mcell, imageReceiver);\n"
         "                        }\n"
         "                        canvas.restore();\n",
         "the online dot")
    edit(chat, "    private void processSelectedOption(int option) {\n",
         "    private android.graphics.Paint mataDotPaint;\n\n"
         "    private void mataOnlineDot(Canvas canvas, ChatMessageCell cell, ImageReceiver avatar) {\n"
         "        if (!org.telegram.ui.MaterialGramSettings.flag(\"chat_online\") || cell.getMessageObject() == null) return;\n"
         "        final long id = cell.getMessageObject().getFromChatId();\n"
         "        final TLRPC.User user = id > 0 ? getMessagesController().getUser(id) : null;\n"
         "        if (user == null || user.bot || user.status == null || user.status.expires <= getConnectionsManager().getCurrentTime()) return;\n"
         "        if (mataDotPaint == null) mataDotPaint = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);\n"
         "        final float x = avatar.getImageX2() - AndroidUtilities.dp(6), y = avatar.getImageY2() - AndroidUtilities.dp(6);\n"
         "        mataDotPaint.setColor(getThemedColor(Theme.key_windowBackgroundWhite));\n"
         "        canvas.drawCircle(x, y, AndroidUtilities.dp(7), mataDotPaint);\n"
         "        mataDotPaint.setColor(getThemedColor(Theme.key_chats_onlineCircle));\n"
         "        canvas.drawCircle(x, y, AndroidUtilities.dp(5), mataDotPaint);\n"
         "    }\n\n"
         "    private void processSelectedOption(int option) {\n",
         "the online dot method")
    edit(chat, "        boolean preserveDim = false;\n        switch (option) {\n            case OPTION_RETRY: {\n",
         "        boolean preserveDim = false;\n"
         "        if (org.telegram.ui.MataMessageMenu.isOurs(option)) {\n"
         "            org.telegram.ui.MataMessageMenu.run(getParentActivity(), currentAccount, option, selectedObject,\n"
         "                    selectedObjectGroup != null ? selectedObjectGroup.messages : null);\n"
         "        }\n"
         "        switch (option) {\n            case OPTION_RETRY: {\n",
         "the menu actions")
    edit(chat, "                fillMessageMenu(primaryMessage, icons, items, options);\n            }\n",
         "                fillMessageMenu(primaryMessage, icons, items, options);\n"
         "                org.telegram.ui.MataMessageMenu.fill(message, currentAccount, OPTION_REPORT_CHAT, icons, items, options);\n"
         "            }\n",
         "the menu items")

    controller = java / "messenger" / "MessagesController.java"
    edit(controller, "                getMessagesStorage().putMessages(messagesRes, editingMessages.keyAt(b), -2, 0, false, 0, 0);\n",
         "                org.telegram.ui.MataHistory.keep(currentAccount, editingMessages.keyAt(b), messagesRes.messages);\n"
         "                getMessagesStorage().putMessages(messagesRes, editingMessages.keyAt(b), -2, 0, false, 0, 0);\n",
         "the edit history")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the chat options: " + old.strip())

    rows = [name for name, *_ in TOGGLES] + ["MENU_GROUP", "ADULT"]
    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n"
         + "".join("    private static final int ROW_%s = %d;\n" % (name, 170 + i) for i, name in enumerate(rows))
         + "    private static final int ROW_MM_GROUP = 180;\n"
         "    private static final int ROW_MM_LAST = ROW_MM_GROUP + %d;\n" % len(ITEMS))
    once("            rows.add(ROW_INPUT_INFO);\n",
         "".join("            rows.add(ROW_%s);\n" % name for name, *_ in TOGGLES)
         + "            rows.add(ROW_MM_GROUP);\n"
         "            if (mmOpen) {\n"
         "                for (int i = 0; i < MM_KEYS.length; i++) rows.add(ROW_MM_GROUP + 1 + i);\n"
         "            }\n"
         "            rows.add(ROW_MENU_GROUP);\n"
         "            rows.add(ROW_ADULT);\n"
         "            rows.add(ROW_INPUT_INFO);\n")
    once("    private void updateRows() {\n", METHODS.lstrip("\n") + "\n    private void updateRows() {\n")
    once("                m3Click(position, true);\n",
         "                m3Click(position, true);\n"
         "            } else if (rows.get(position) == ROW_MM_GROUP && x > view.getWidth() - org.telegram.messenger.AndroidUtilities.dp(80)) {\n"
         "                mmClick(position, true);\n")
    every = TOGGLES + (("MENU_GROUP", "menu_group", "Группировать меню", "Доп. действия под пунктом «Ещё»"),
                       ("ADULT", "show_adult", "Показывать материалы 18+", "Фото, видео и каналы с пометкой 18+"))
    once("        } else if (id == ROW_CAT_APPEARANCE) {\n",
         "        } else if (id >= ROW_MM_GROUP && id <= ROW_MM_LAST) {\n"
         "            mmClick(position, false);\n"
         + "".join("        } else if (id == ROW_%s) {\n"
                   "            MaterialGramSettings.toggleFlag(\"%s\");\n"
                   "            adapter.notifyItemChanged(position);\n" % (name, key) for name, key, *_ in every)
         + "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("                m3Bind((MataGroupCell) holder.itemView, id);\n                return;\n            }\n",
         "                m3Bind((MataGroupCell) holder.itemView, id);\n                return;\n            }\n"
         "            if (id >= ROW_MM_GROUP && id <= ROW_MM_LAST) {\n"
         "                mmBind((MataGroupCell) holder.itemView, id);\n"
         "                return;\n"
         "            }\n")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "".join("                case ROW_MM_GROUP + %d:\n" % i for i in range(len(ITEMS) + 1))
         + "                    return TYPE_M3;\n"
         + "".join("                case ROW_%s:\n" % name for name, *_ in every)
         + "                    return TYPE_TOGGLE;\n"
         "                case ROW_HUB: return TYPE_HUB;\n")
    once("                case ROW_HIDE_STORIES: toggle(",
         "".join("                case ROW_%s: toggle(holder, position, R.string.Mata_%s, R.string.Mata_%s_sub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, MaterialGramSettings.flag(\"%s\")); break;\n"
                 % (name, key, key, key) for name, key, *_ in every)
         + "                case ROW_HIDE_STORIES: toggle(")
    start = "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST)"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    text = text.replace(start, start + " || (id >= ROW_MM_GROUP && id <= ROW_MM_LAST) || "
                        + " || ".join("id == ROW_%s" % name for name, *_ in every))
    for old, new in (('MaterialGramSettings.toggleFlag("night_auto");', "MataNightTheme.toggle();"),
                     ('MaterialGramSettings.flag("night_auto")', "MataNightTheme.on()")):
        text = replace_once(text, old, new, "the night theme switch")
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    entries = "".join('    <string name="Mata_%s">%s</string>\n    <string name="Mata_%s_sub">%s</string>\n' % (key, title, key, sub)
                      for _, key, title, sub in every)
    edit(strings, "</resources>", entries + "</resources>", "chat option strings")
    print("MataGram chat options were applied.")
