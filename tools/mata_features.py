# built-in client features with their own switches, patched straight into Java
CONFIRM_JAVA = r'''package org.telegram.ui;

import android.content.Context;
import org.telegram.ui.ActionBar.AlertDialog;

public class MataFeatures {
    private static boolean confirmed;

    public static boolean on(String key) {
        return MataPlugins.prefs().getBoolean(key, false);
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
]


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
                   f"            MataPlugins.prefs().edit().putBoolean(\"{key}\", !MataFeatures.on(\"{key}\")).apply();\n"
                   f"            adapter.notifyItemChanged(position);\n"
                   for _, name, key, *_ in MAIN_ROWS),
           "the feature clicks")
    before("                case ROW_MAIN_INFO: info(",
           "".join(f"                case {name}: ((MaterialGramCategoryCell) holder.itemView).setToggle(\"{title}\", \"{sub}\", "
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
    write_text(screen, code.replace(start, "return (id >= ROW_CONFIRM_STICKER && id <= ROW_NO_NEXT_CHANNEL) || id == ROW_NAV_TOGGLE"))


def add_features(ui, read_text, write_text, replace_once):
    def change(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    write_text(ui / "MataFeatures.java", CONFIRM_JAVA)
    add_main_rows(ui / "MaterialGramSettingsActivity.java", read_text, write_text, replace_once)

    # ID in the profile menu
    profile = ui / "ProfileActivity.java"
    line = "        otherItem.removeAllSubItems();\n        animatingItem = null;\n"
    change(profile, line, line +
           '        if (MataFeatures.on("f_show_id") && (userId != 0 || chatId != 0)) {\n'
           '            otherItem.addSubItem(990001, R.drawable.msg_copy, "ID: " + (userId != 0 ? userId : chatId));\n'
           '        }\n', "the profile menu")
    click = "            public void onItemClick(final int id) {\n                if (getParentActivity() == null) {\n                    return;\n                }\n"
    change(profile, click, click +
           '                if (id == 990001) {\n'
           '                    org.telegram.messenger.AndroidUtilities.addToClipboard(String.valueOf(userId != 0 ? userId : chatId));\n'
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
               '                                    CameraController.getInstance().cancelOnInitRunnable(onFinishInitCameraRunnable);\n'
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

    camera = ui / "Components" / "InstantCameraView.java"
    change(camera, "            if (!useCamera2) {\n                isFrontface = true;\n            }\n",
           '            if (!useCamera2 || org.telegram.ui.MataFeatures.on("f_back_camera")) {\n'
           '                isFrontface = !org.telegram.ui.MataFeatures.on("f_back_camera");\n            }\n',
           "the round video camera")

    change(ui / "ChatActivity.java", "final boolean allowPullingDownScroll = !isInPollAddOptionMode() && !hasSelectedMessages();",
           'final boolean allowPullingDownScroll = !isInPollAddOptionMode() && !hasSelectedMessages() && !org.telegram.ui.MataFeatures.on("f_no_next_channel");',
           "the next channel pull")
