"""Чат в стиле Material 3: плоская шапка, крупные пузыри и тональная палитра. По умолчанию выключен."""

JAVA = r'''package org.telegram.ui;

import android.os.Build;

import androidx.core.graphics.ColorUtils;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.ui.ActionBar.Theme;

public final class MataM3Chat {
    private static Boolean enabled; // read once: the switch needs a restart
    private static boolean busy;

    private MataM3Chat() {
    }

    public static boolean enabled() {
        if (enabled == null) {
            if (ApplicationLoader.applicationContext == null) return false;
            enabled = MaterialGramSettings.flag("m3_chat");
        }
        return enabled;
    }

    // wallpaper tones on Android 12+, the reference blue elsewhere
    private static int tone(int system, int fallback) {
        return Build.VERSION.SDK_INT >= 31 ? ApplicationLoader.applicationContext.getColor(system) : fallback;
    }

    public static int apply(int key, int color) {
        if (busy || !enabled()) return color;
        final boolean dark;
        busy = true;
        try {
            dark = ColorUtils.calculateLuminance(Theme.mataRawColor(Theme.key_windowBackgroundWhite)) < 0.4;
        } finally {
            busy = false;
        }
        final int primary = dark ? tone(android.R.color.system_accent1_200, 0xffaec6ff) : tone(android.R.color.system_accent1_600, 0xff415f91);
        final int onPrimary = dark ? tone(android.R.color.system_accent1_800, 0xff152b5c) : 0xffffffff;
        final int container = dark ? tone(android.R.color.system_accent1_700, 0xff2f4478) : tone(android.R.color.system_accent1_100, 0xffd6e2ff);
        final int onContainer = dark ? tone(android.R.color.system_accent1_100, 0xffd6e2ff) : tone(android.R.color.system_accent1_900, 0xff001a41);
        final int surface = dark ? 0xff121212 : 0xfffbf9fd;
        final int surfaceContainer = dark ? 0xff1e1f22 : 0xfff0eef4;
        final int surfaceHigh = dark ? 0xff3a3b40 : 0xffe3e2e8;
        final int text = dark ? 0xffe3e2e6 : 0xff1b1b1f;
        final int muted = dark ? 0xffc4c6cf : 0xff44474e;

        if (key == Theme.key_chat_outBubble) return dark ? surfaceHigh : container;
        if (key == Theme.key_chat_inBubble) return dark ? surfaceContainer : surfaceHigh;
        if (key == Theme.key_chat_outBubbleGradient1 || key == Theme.key_chat_outBubbleGradient2
                || key == Theme.key_chat_outBubbleGradient3) return 0;
        if (key == Theme.key_chat_messageTextOut) return text;
        if (key == Theme.key_chat_outTimeText || key == Theme.key_chat_inTimeText || key == Theme.key_chat_outSentCheck) return muted;
        if (key == Theme.key_chat_outLoader || key == Theme.key_chat_inLoader
                || key == Theme.key_chat_outLoaderSelected || key == Theme.key_chat_inLoaderSelected) return primary;
        if (key == Theme.key_chat_outMediaIcon || key == Theme.key_chat_inMediaIcon) return onPrimary;
        if (key == Theme.key_chat_outVoiceSeekbar || key == Theme.key_chat_inVoiceSeekbar) return dark ? 0xff7a7b82 : 0xff9a9ca5;
        if (key == Theme.key_chat_outVoiceSeekbarFill || key == Theme.key_chat_inVoiceSeekbarFill) return primary;
        if (key == Theme.key_chat_messagePanelBackground) return surfaceContainer;
        if (key == Theme.key_chat_messagePanelVoiceBackground || key == Theme.key_chat_messagePanelSend) return container;
        if (key == Theme.key_chats_actionBackground) return container;
        if (key == Theme.key_chats_actionIcon) return onContainer;
        if (key == Theme.key_chats_unreadCounter || key == Theme.key_switchTrackChecked
                || key == Theme.key_featuredStickers_addButton) return primary;
        if (key == Theme.key_windowBackgroundGray || key == Theme.key_actionBarDefault) return surface;
        if (key == Theme.key_windowBackgroundWhite || key == Theme.key_dialogBackground) return surfaceContainer;
        return color;
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataM3Chat.java", JAVA)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    edit(ui / "ActionBar" / "Theme.java",
         "org.telegram.ui.MataMonet.apply(key, getColorMgOriginal(key, isDefault, ignoreAnimation))",
         "org.telegram.ui.MataM3Chat.apply(key, org.telegram.ui.MataMonet.apply(key, getColorMgOriginal(key, isDefault, ignoreAnimation)))",
         "the M3 chat color hook")

    # the floating header pills give way to one flat bar
    bar = ui / "ActionBar" / "ActionBar.java"
    text = read_text(bar)
    for old, new in (
            ("if (!doNotDrawCenterGlass) {", "if (!doNotDrawCenterGlass && !mataFlat) {"),
            ("if (glassDrawableBack != null && hasBackButton) {", "if (glassDrawableBack != null && hasBackButton && !mataFlat) {"),
            ("!isMenuPillInOverlay()) {", "!isMenuPillInOverlay() && !mataFlat) {")):
        if old not in text:
            fail("Header pill anchor not found: " + old)
        text = text.replace(old, new)
    text = replace_once(text, "    public Paint blurScrimPaint = new Paint();",
                        "    public boolean mataFlat;\n    public Paint blurScrimPaint = new Paint();", "the flat header field")
    write_text(bar, text)

    edit(ui / "ChatActivity.java",
         "            ChatObject.isForum(currentChat));\n",
         "            ChatObject.isForum(currentChat));\n"
         "        if (org.telegram.ui.MataM3Chat.enabled()) {\n"
         "            actionBar.mataFlat = true;\n"
         "            actionBar.setBackgroundColor(getThemedColor(Theme.key_actionBarDefault));\n"
         "        }\n",
         "the chat header")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the M3 chat switch: " + old.strip())

    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n    private static final int ROW_M3_CHAT = 245;\n")
    once("            rows.add(ROW_CAPSULE);\n",
         "            rows.add(ROW_M3_CHAT);\n            rows.add(ROW_CAPSULE);\n")
    once("        } else if (id == ROW_CAT_APPEARANCE) {\n",
         '        } else if (id == ROW_M3_CHAT) {\n'
         '            MaterialGramSettings.toggleFlag("m3_chat");\n'
         "            needsRestart(position);\n"
         "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "                case ROW_M3_CHAT: return TYPE_TOGGLE;\n                case ROW_HUB: return TYPE_HUB;\n")
    once("                case ROW_HIDE_STORIES: toggle(",
         '                case ROW_M3_CHAT: toggle(holder, position, R.string.MataM3Chat, R.string.MataM3ChatSub, R.drawable.mg_icon_chats, MaterialGramShapes.CLOVER, MaterialGramSettings.flag("m3_chat")); break;\n'
         "                case ROW_HIDE_STORIES: toggle(")
    start = "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST)"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    text = text.replace(start, start + " || id == ROW_M3_CHAT")
    write_text(screen, text)

    edit(upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml", "</resources>",
         '    <string name="MataM3Chat">Чат в стиле Material 3</string>\n'
         '    <string name="MataM3ChatSub">Плоская шапка, крупные пузыри, цвета Material You</string>\n</resources>',
         "M3 chat strings")

    drawable = ui / "ActionBar" / "MessageDrawable.java"
    edit_all = read_text(drawable).replace('org.telegram.ui.MaterialGramSettings.flag("capsule_bubbles")',
                                           'org.telegram.ui.MaterialGramSettings.flag("capsule_bubbles") || org.telegram.ui.MataM3Chat.enabled()')
    write_text(drawable, edit_all)
    edit(ui / "Components" / "chat" / "ChatInputViewsContainer.java",
         'org.telegram.ui.MaterialGramSettings.flag("input_pill") ?',
         'org.telegram.ui.MaterialGramSettings.flag("input_pill") || org.telegram.ui.MataM3Chat.enabled() ?',
         "the M3 input pill")

    # big corners cut into the text of a tall field; the radius now follows the height, with animation
    container = ui / "Components" / "chat" / "ChatInputViewsContainer.java"
    pill = '(org.telegram.ui.MaterialGramSettings.flag("input_pill") || org.telegram.ui.MataM3Chat.enabled())'
    edit(container, "    private final Rect tmpRect = new Rect();\n",
         "    private final Rect tmpRect = new Rect();\n"
         "    private final org.telegram.ui.Components.AnimatedFloat mataRadius = new org.telegram.ui.Components.AnimatedFloat(\n"
         "            this, 0, 280, org.telegram.ui.Components.CubicBezierInterpolator.EASE_OUT_QUINT);\n"
         "    private final org.telegram.ui.Components.AnimatedFloat mataPress = new org.telegram.ui.Components.AnimatedFloat(\n"
         "            this, 0, 220, org.telegram.ui.Components.CubicBezierInterpolator.EASE_OUT_QUINT);\n"
         "    private boolean mataPressed;\n\n"
         "    @Override\n"
         "    public boolean dispatchTouchEvent(MotionEvent event) {\n"
         "        final int action = event.getActionMasked();\n"
         "        if (action == MotionEvent.ACTION_DOWN) {\n"
         "            mataPressed = blurredBackgroundDrawable != null\n"
         "                    && blurredBackgroundDrawable.getBounds().contains((int) event.getX(), (int) event.getY());\n"
         "            invalidate();\n"
         "        } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {\n"
         "            mataPressed = false;\n"
         "            invalidate();\n"
         "        }\n"
         "        return super.dispatchTouchEvent(event);\n"
         "    }\n",
         "the input animation fields")
    edit(container, "        blurredBackgroundDrawable.setBounds(tmpRect);\n",
         "        if " + pill + " {\n"
         "            // a round pill for one line, softer corners for several\n"
         "            blurredBackgroundDrawable.setRadius(Math.round(mataRadius.set(inputBubbleHeight > dp(52) ? dp(18) : dp(22))));\n"
         "            final float press = mataPress.set(mataPressed ? 1f : 0f);\n"
         "            tmpRect.inset(Math.round(dp(3) * press), Math.round(dp(1) * press));\n"
         "        }\n"
         "        blurredBackgroundDrawable.setBounds(tmpRect);\n",
         "the input animation")
    print("MataGram Material 3 chat was applied.")
