"""Material You: цвета приложения подстраиваются под обои телефона (Android 12+). По умолчанию выключен."""

MONET = r'''package org.telegram.ui;

import android.content.Context;
import android.os.Build;

import androidx.core.graphics.ColorUtils;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.ui.ActionBar.Theme;

import java.lang.reflect.Field;

public final class MataMonet {
    private static Boolean enabled; // read once: the switch needs a restart
    private static boolean[] skip;
    private static float wallpaperHue;
    private static boolean busy;

    private MataMonet() {
    }

    private static boolean enabled() {
        if (enabled == null) {
            final Context context = ApplicationLoader.applicationContext;
            if (context == null) return false;
            boolean on = Build.VERSION.SDK_INT >= 31 && MaterialGramSettings.flag("material_you");
            if (on) {
                final float[] hsl = new float[3];
                ColorUtils.colorToHSL(context.getColor(android.R.color.system_accent1_500), hsl);
                wallpaperHue = hsl[0];
                skip = avatarKeys();
            }
            enabled = on;
        }
        return enabled;
    }

    // avatars and name colors tell people apart, so they keep their own colors
    private static boolean[] avatarKeys() {
        final boolean[] result = new boolean[16384];
        for (Field field : Theme.class.getFields()) {
            final String name = field.getName();
            if (!name.startsWith("key_avatar_") && !name.startsWith("key_color_")) continue;
            try {
                final int key = field.getInt(null);
                if (key >= 0 && key < result.length) result[key] = true;
            } catch (Throwable ignore) {
            }
        }
        return result;
    }

    private static boolean near(float hue, int reference) {
        final float[] hsl = new float[3];
        ColorUtils.colorToHSL(reference, hsl);
        float distance = Math.abs(hue - hsl[0]);
        return hsl[1] > 0.08f && Math.min(distance, 360f - distance) <= 25f;
    }

    /** Shades of the theme accent and of outgoing messages move to the wallpaper hue, lightness stays. */
    public static int apply(int key, int color) {
        if (busy || !enabled() || (key >= 0 && key < skip.length && skip[key])) {
            return color;
        }
        final float[] hsl = new float[3];
        ColorUtils.colorToHSL(color, hsl);
        if (hsl[1] <= 0.08f) {
            return color; // greys, black and white stay
        }
        busy = true;
        try {
            if (key != Theme.key_chat_outBubble
                    && !near(hsl[0], Theme.mataRawColor(Theme.key_featuredStickers_addButton))
                    && !near(hsl[0], Theme.mataRawColor(Theme.key_chat_outSentCheck))) {
                return color;
            }
        } finally {
            busy = false;
        }
        hsl[0] = wallpaperHue;
        hsl[1] *= 0.85f;
        return ColorUtils.setAlphaComponent(ColorUtils.HSLToColor(hsl), color >>> 24);
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataMonet.java", MONET)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    # runs after the AMOLED patch, which created getColorMgOriginal
    theme = ui / "ActionBar" / "Theme.java"
    edit(theme,
         "return org.telegram.ui.MaterialGramAmoled.apply(key, getColorMgOriginal(key, isDefault, ignoreAnimation));",
         "return org.telegram.ui.MaterialGramAmoled.apply(key, org.telegram.ui.MataMonet.apply(key, getColorMgOriginal(key, isDefault, ignoreAnimation)));",
         "the Material You color hook")
    edit(theme,
         "    private static int getColorMgOriginal(int key, boolean[] isDefault, boolean ignoreAnimation) {\n",
         "    public static int mataRawColor(int key) {\n"
         "        return getColorMgOriginal(key, null, false);\n"
         "    }\n\n"
         "    private static int getColorMgOriginal(int key, boolean[] isDefault, boolean ignoreAnimation) {\n",
         "the raw color helper")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def every(old, new):
        nonlocal text
        if old not in text:
            fail("Settings screen anchor not found: " + old)
        text = text.replace(old, new)

    every("    private static final int ROW_M3_LOADING = 137;\n",
          "    private static final int ROW_M3_LOADING = 137;\n    private static final int ROW_MATERIAL_YOU = 138;\n")
    every("            rows.add(ROW_M3_LOADING);\n",
          "            rows.add(ROW_MATERIAL_YOU);\n            rows.add(ROW_M3_LOADING);\n")
    every("} else if (id == ROW_M3_LOADING) {\n",
          "} else if (id == ROW_MATERIAL_YOU) {\n"
          "            if (android.os.Build.VERSION.SDK_INT < 31) {\n"
          "                android.widget.Toast.makeText(getParentActivity(), \"Нужен Android 12 или новее\", android.widget.Toast.LENGTH_SHORT).show();\n"
          "                return;\n"
          "            }\n"
          "            MaterialGramSettings.toggleFlag(\"material_you\");\n"
          "            needsRestart(position);\n"
          "        } else if (id == ROW_M3_LOADING) {\n")
    every("id == ROW_M3_LOADING ||", "id == ROW_M3_LOADING || id == ROW_MATERIAL_YOU ||")
    every("case ROW_M3_LOADING:\n", "case ROW_M3_LOADING:\n                case ROW_MATERIAL_YOU:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_MATERIAL_YOU: toggle(holder, position, R.string.MataMaterialYou, R.string.MataMaterialYouSub, R.drawable.mg_icon_appearance, MaterialGramShapes.CLOVER, MaterialGramSettings.flag(\"material_you\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    edit(strings, "</resources>",
         '    <string name="MataMaterialYou">Material You</string>\n'
         '    <string name="MataMaterialYouSub">Цвета под обои, Android 12+</string>\n</resources>',
         "Material You strings")
    print("MataGram Material You colors were applied.")
