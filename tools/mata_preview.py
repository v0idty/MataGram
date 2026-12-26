"""Значки у времени сообщения и живой пример на странице «Чаты»."""

ICONS = r'''package org.telegram.ui;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.TextUtils;
import android.text.style.ReplacementSpan;

import org.telegram.messenger.LocaleController;
import org.telegram.messenger.MessageObject;
import org.telegram.messenger.R;

/** Vector icons drawn inside the time line, in the color of the time itself. */
public final class MataIcons {
    private static final int PENCIL = 0, FORWARD = 1;

    private MataIcons() {
    }

    public static CharSequence time(CharSequence time, boolean edited, MessageObject message) {
        if (time == null || time.length() == 0) return time;
        final boolean pencil = edited && MaterialGramSettings.flag("edit_icon");
        final int forwards = MaterialGramSettings.flag("forward_count") ? message.messageOwner.forwards : 0;
        if (!pencil && forwards <= 0) return time;
        final SpannableStringBuilder result = new SpannableStringBuilder(time);
        if (pencil) {
            final String word = LocaleController.getString(R.string.EditedMessage);
            final int at = TextUtils.indexOf(result, word);
            if (at >= 0) {
                result.replace(at, at + word.length(), "e");
                result.setSpan(new Icon(PENCIL), at, at + 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            }
        }
        if (forwards > 0) {
            result.insert(0, "f " + LocaleController.formatShortNumber(forwards, null) + "  ");
            result.setSpan(new Icon(FORWARD), 0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        return result;
    }

    private static final class Icon extends ReplacementSpan {
        private final int type;

        Icon(int type) {
            this.type = type;
        }

        @Override
        public int getSize(Paint paint, CharSequence text, int start, int end, Paint.FontMetricsInt metrics) {
            if (metrics != null) paint.getFontMetricsInt(metrics);
            return (int) Math.ceil(paint.getTextSize());
        }

        @Override
        public void draw(Canvas canvas, CharSequence text, int start, int end, float x, int top, int y, int bottom, Paint paint) {
            final float scale = paint.getTextSize() / 24f;
            final Paint.Style style = paint.getStyle();
            final float width = paint.getStrokeWidth();
            final Path path = new Path();
            canvas.save();
            // the icon sits on the text baseline, 24 units tall
            canvas.translate(x, y - 21 * scale);
            canvas.scale(scale, scale);
            if (type == PENCIL) {
                paint.setStyle(Paint.Style.FILL);
                path.moveTo(3, 17.25f);
                path.lineTo(3, 21);
                path.lineTo(6.75f, 21);
                path.lineTo(17.81f, 9.94f);
                path.lineTo(14.06f, 6.19f);
                path.close();
                path.moveTo(15.2f, 5.05f);
                path.lineTo(17.6f, 2.65f);
                path.quadTo(18.3f, 2f, 19f, 2.65f);
                path.lineTo(21.35f, 5f);
                path.quadTo(22f, 5.7f, 21.35f, 6.4f);
                path.lineTo(18.95f, 8.8f);
                path.close();
            } else {
                paint.setStyle(Paint.Style.STROKE);
                paint.setStrokeWidth(2.8f);
                path.moveTo(4, 20);
                path.cubicTo(4, 12, 9, 9.5f, 19, 9.5f);
                path.moveTo(14, 4);
                path.lineTo(20, 9.5f);
                path.lineTo(14, 15);
            }
            canvas.drawPath(path, paint);
            canvas.restore();
            paint.setStyle(style);
            paint.setStrokeWidth(width);
        }
    }
}
'''

# a message from the user himself, as another person would see it in a group
MESSAGE = """        if (type == TYPE_MATA) {
            final TLRPC.User me = UserConfig.getInstance(currentAccount).getCurrentUser();
            final TLRPC.Message message = new TLRPC.TL_message();
            message.message = "Я могу смотреть сквозь стекло, оно мне не мешает.";
            message.date = date;
            message.edit_date = date + 60;
            message.forwards = 42;
            message.dialog_id = 1;
            message.flags = 257 | TLRPC.MESSAGE_FLAG_EDITED;
            message.from_id = new TLRPC.TL_peerUser();
            message.from_id.user_id = UserConfig.getInstance(currentAccount).getClientUserId();
            message.id = 1;
            message.media = new TLRPC.TL_messageMediaEmpty();
            message.out = false;
            message.peer_id = new TLRPC.TL_peerUser();
            message.peer_id.user_id = 0;
            message1 = new MessageObject(currentAccount, message, true, false);
            message1.forceAvatar = true;
            if (me != null) {
                message1.customName = org.telegram.messenger.UserObject.getUserName(me);
            }
            message1.resetLayout();
            message1.eventId = 1;
        } else """

DOT = """                        getAvatarImage().draw(canvas);
                        if (type == TYPE_MATA && org.telegram.ui.MaterialGramSettings.flag("chat_online")) {
                            final float x = getAvatarImage().getImageX2() - AndroidUtilities.dp(6);
                            final float y = getAvatarImage().getImageY2() - AndroidUtilities.dp(6);
                            mataDot.setColor(Theme.getColor(Theme.key_windowBackgroundWhite));
                            canvas.drawCircle(x, y, AndroidUtilities.dp(7), mataDot);
                            mataDot.setColor(Theme.getColor(Theme.key_chats_onlineCircle));
                            canvas.drawCircle(x, y, AndroidUtilities.dp(5), mataDot);
                        }
"""


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataIcons.java", ICONS)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    cell = ui / "Cells" / "ChatMessageCell.java"
    edit(cell, "if (AppGlobalConfig.getInstance(current.currentAccount).messagePrimaryEditedDate.get()) {",
         "if (AppGlobalConfig.getInstance(current.currentAccount).messagePrimaryEditedDate.get() && !org.telegram.ui.MaterialGramSettings.flag(\"edit_icon\")) {",
         "the edited date style")
    edit(cell, "        timeTextWidth = timeWidth = (int) Math.ceil(Theme.chat_timePaint.measureText(currentTimeString, 0, currentTimeString == null ? 0 : currentTimeString.length()));\n",
         "        currentTimeString = org.telegram.ui.MataIcons.time(currentTimeString, edited, messageObject);\n"
         "        timeTextWidth = timeWidth = (int) Math.ceil(currentTimeString == null ? 0 : Layout.getDesiredWidth(currentTimeString, Theme.chat_timePaint));\n",
         "the time icons")

    preview = ui / "Cells" / "ThemePreviewMessagesCell.java"
    edit(preview, "    public final static int TYPE_PEER_COLOR = 3;\n",
         "    public final static int TYPE_PEER_COLOR = 3;\n"
         "    public final static int TYPE_MATA = 5;\n"
         "    private final android.graphics.Paint mataDot = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);\n",
         "the preview type")
    edit(preview, "        if (type == TYPE_PEER_COLOR) {\n", MESSAGE + "if (type == TYPE_PEER_COLOR) {\n", "the preview message")
    edit(preview, "cells[a].isChat = type == TYPE_REACTIONS_DOUBLE_TAP ||",
         "cells[a].isChat = type == TYPE_MATA || type == TYPE_REACTIONS_DOUBLE_TAP ||", "the preview chat mode")
    edit(preview, "                        getAvatarImage().draw(canvas);\n", DOT, "the preview online dot")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the chat preview: " + old.strip())

    # the message options form one card under the example
    once("            rows.add(ROW_NO_TAIL);\n", "")
    once("            rows.add(ROW_HIDE_SHARE);\n", "")
    once("            rows.add(ROW_EDIT_ICON);\n",
         "            rows.add(ROW_MESSAGES_HEADER);\n"
         "            rows.add(ROW_PREVIEW);\n"
         "            rows.add(ROW_NO_TAIL);\n"
         "            rows.add(ROW_EDIT_ICON);\n")
    once("            rows.add(ROW_MM_GROUP);\n", "            rows.add(ROW_HIDE_SHARE);\n            rows.add(ROW_MM_GROUP);\n")
    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n"
         "    private static final int ROW_MESSAGES_HEADER = 190;\n"
         "    private static final int ROW_PREVIEW = 191;\n"
         "    private static final int TYPE_PREVIEW = 21;\n")
    once("                onRowClicked(position);\n            }\n",
         "                onRowClicked(position);\n"
         "            }\n"
         "            // the example is rebuilt to show the new settings\n"
         "            final int preview = rows.indexOf(ROW_PREVIEW);\n"
         "            if (preview >= 0) adapter.notifyItemChanged(preview);\n")
    once("            } else if (viewType == TYPE_M3) {\n",
         "            } else if (viewType == TYPE_PREVIEW) {\n"
         "                view = new FrameLayout(context);\n"
         "            } else if (viewType == TYPE_M3) {\n")
    once("                case ROW_CATEGORIES_HEADER: header(",
         "                case ROW_MESSAGES_HEADER: ((HeaderCell) holder.itemView).setText(\"Сообщения\"); break;\n"
         "                case ROW_PREVIEW: {\n"
         "                    final FrameLayout frame = (FrameLayout) holder.itemView;\n"
         "                    frame.removeAllViews();\n"
         "                    frame.addView(new org.telegram.ui.Cells.ThemePreviewMessagesCell(context, getParentLayout(),\n"
         "                            org.telegram.ui.Cells.ThemePreviewMessagesCell.TYPE_MATA));\n"
         "                    break;\n"
         "                }\n"
         "                case ROW_CATEGORIES_HEADER: header(")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "                case ROW_MESSAGES_HEADER: return TYPE_HEADER;\n"
         "                case ROW_PREVIEW: return TYPE_PREVIEW;\n"
         "                case ROW_HUB: return TYPE_HUB;\n")
    write_text(screen, text)
    print("MataGram chat preview was applied.")
