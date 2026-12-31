#!/usr/bin/env python3
"""Prepare the pinned Telegram Android submodule for a MaterialGram debug build.

Secrets are injected only into the ephemeral GitHub Actions checkout. This script
never prints API credentials and never writes them back to the parent repository.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream" / "Telegram-Android"
PACKAGE = "org.materialgram"


def fail(message: str) -> "NoReturn":
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_text(path: Path) -> str:
    if not path.is_file():
        fail(f"Required upstream file is missing: {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def replace_line(content: str, pattern: str, replacement: str, description: str) -> str:
    updated, count = re.subn(pattern, replacement, content, count=1, flags=re.MULTILINE)
    if count == 1:
        return updated
    if re.search(re.escape(replacement), content):
        return content
    fail(f"Could not find the expected {description} setting in the pinned upstream source")


def set_java_value(content: str, field: str, value: str) -> str:
    pattern = rf'(?m)^(\s*public static (?:int|boolean|String) {re.escape(field)} = ).*?;'
    updated, count = re.subn(pattern, lambda m: m.group(1) + value + ";", content, count=1)
    if count != 1:
        fail(f"Could not safely patch BuildVars.{field}")
    return updated


def replace_once(content: str, old: str, new: str, description: str) -> str:
    count = content.count(old)
    if count != 1:
        fail(f"Could not safely patch {description}: expected one match, found {count}.")
    return content.replace(old, new, 1)


def patch_materialgram_features() -> None:
    """Patch the pinned Telegram UI with MaterialGram's optional adaptive navigation.

    The native Telegram tab capsule always stays on screen. The MaterialGram
    switch only toggles the extras: the search button and the collapse-on-scroll
    behaviour (only the selected tab stays expanded while the chat list scrolls down).
    """
    ui_root = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"

    # Own icons for the MaterialGram settings (tinted with the accent colour by the cells).
    drawable_dir = UPSTREAM / "TMessagesProj" / "src" / "main" / "res" / "drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)

    def vector(name: str, path_data: str, viewport: int = 24, even_odd: bool = True) -> None:
        fill_type = '\n        android:fillType="evenOdd"' if even_odd else ""
        write_text(drawable_dir / f"{name}.xml", f"""<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="{viewport}"
    android:viewportHeight="{viewport}">
    <path
        android:fillColor="#FFFFFFFF"{fill_type}
        android:pathData="{path_data}" />
</vector>
""")

    # palette
    vector("mg_icon_appearance",
           "M12,3C7.03,3 3,7.03 3,12s4.03,9 9,9c0.83,0 1.5,-0.67 1.5,-1.5 0,-0.39 -0.15,-0.74 -0.39,-1.01 -0.23,-0.26 -0.38,-0.61 -0.38,-0.99 0,-0.83 0.67,-1.5 1.5,-1.5L16,16c2.76,0 5,-2.24 5,-5 0,-4.42 -4.03,-8 -9,-8zM6.5,12c-0.83,0 -1.5,-0.67 -1.5,-1.5S5.67,9 6.5,9 8,9.67 8,10.5 7.33,12 6.5,12zM9.5,8C8.67,8 8,7.33 8,6.5S8.67,5 9.5,5s1.5,0.67 1.5,1.5S10.33,8 9.5,8zM14.5,8c-0.83,0 -1.5,-0.67 -1.5,-1.5S13.67,5 14.5,5s1.5,0.67 1.5,1.5S15.33,8 14.5,8zM17.5,12c-0.83,0 -1.5,-0.67 -1.5,-1.5S16.67,9 17.5,9s1.5,0.67 1.5,1.5 -0.67,1.5 -1.5,1.5z")
    # chat bubble with lines
    vector("mg_icon_chats",
           "M20,2L4,2c-1.1,0 -2,0.9 -2,2v18l4,-4h14c1.1,0 2,-0.9 2,-2L22,4c0,-1.1 -0.9,-2 -2,-2zM18,14L6,14v-2h12v2zM18,11L6,11L6,9h12v2zM18,8L6,8L6,6h12v2z")
    # lock
    vector("mg_icon_privacy",
           "M18,8h-1L17,6c0,-2.76 -2.24,-5 -5,-5S7,3.24 7,6v2L6,8c-1.1,0 -2,0.9 -2,2v10c0,1.1 0.9,2 2,2h12c1.1,0 2,-0.9 2,-2L20,10c0,-1.1 -0.9,-2 -2,-2zM12,17c-1.1,0 -2,-0.9 -2,-2s0.9,-2 2,-2 2,0.9 2,2 -0.9,2 -2,2zM15.1,8L8.9,8L8.9,6c0,-1.71 1.39,-3.1 3.1,-3.1 1.71,0 3.1,1.39 3.1,3.1v2z")
    # code brackets
    vector("mg_icon_source",
           "M9.4,16.6L4.8,12l4.6,-4.6L8,6l-6,6 6,6 1.4,-1.4zM14.6,16.6l4.6,-4.6 -4.6,-4.6L16,6l6,6 -6,6 -1.4,-1.4z",
           even_odd=False)
    # MaterialGram paper plane (same shape as the app icon, without its background)
    vector("mg_icon_main",
           "M18.9,38L79.1,17.5C85.2,15.4 91.1,21.2 89,27.3L68.6,87.6C66.6,93.6 58.5,94.3 55.8,88.6C47,68.7 37.9,58.2 18.9,51.2C12.4,48.7 12.6,40 18.9,38Z",
           viewport=108, even_odd=False)

    settings_helper = ui_root / "MaterialGramSettings.java"
    write_text(settings_helper, """package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import org.telegram.messenger.ApplicationLoader;

/** Preferences owned by the MaterialGram fork. */
public final class MaterialGramSettings {
    private static final String PREFERENCES = "materialgram_settings";
    private static final String KEY_BOTTOM_NAVIGATION = "bottom_navigation_enabled";
    private static final String KEY_AVATAR_SHAPE = "avatar_shape";
    private static final String KEY_MATERIAL_INPUT = "material_input";
    private static final String KEY_MATERIAL_VOICE = "material_voice";
    private static final String KEY_APP_COLOR = "app_color";
    private static final String KEY_HIDE_FAB = "hide_fab";
    private static final String KEY_HIDE_STORIES = "hide_stories";
    private static final String KEY_HIDE_SENDAS = "hide_sendas";
    private static final String KEY_FULL_NUMBERS = "full_numbers";
    private static final String KEY_MINI_AVATARS = "mini_avatars";
    private static final String KEY_SECONDS_TIME = "seconds_time";
    private static final String KEY_NO_NOTIF_DELAY = "no_notif_delay";
    private static final String KEY_NO_TAIL = "no_tail";
    private static final String KEY_HIDE_SHARE = "hide_share";
    private static final String KEY_SCREENSHOT_MODE = "screenshot_mode";
    private static final String KEY_AMOLED = "amoled_theme";
    private static volatile int cachedAmoled = -1;
    private static final String KEY_STICKER_SIZE = "sticker_size";
    private static volatile int cachedStickerSize = -1;
    private static final String KEY_SEEK_SECONDS = "seek_seconds";
    private static volatile int cachedSeekSeconds = -1;
    private static volatile int cachedAvatarShape = -1;

    private MaterialGramSettings() {
    }

    private static SharedPreferences prefs() {
        final Context context = ApplicationLoader.applicationContext;
        return context == null ? null : context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE);
    }

    public static boolean isBottomNavigationEnabled() {
        final SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_BOTTOM_NAVIGATION, true);
    }

    public static void setBottomNavigationEnabled(boolean enabled) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_BOTTOM_NAVIGATION, enabled).apply();
        }
    }

    /** Material You shaped mic / send buttons in the chat input panel. Off by default. */
    public static boolean isMaterialInputEnabled() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_MATERIAL_INPUT, false);
    }

    public static void setMaterialInputEnabled(boolean enabled) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_MATERIAL_INPUT, enabled).apply();
        }
    }

    /** Hides the phone number and username on screen (for screenshots). Display only. */
    public static boolean isScreenshotModeEnabled() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_SCREENSHOT_MODE, false);
    }

    public static void setScreenshotModeEnabled(boolean enabled) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_SCREENSHOT_MODE, enabled).apply();
        }
    }

    private static final int[] SEEK_OPTIONS = {5, 10, 15, 30};

    /** Seconds to jump on a double tap in the video viewer: 5, 10, 15 or 30. Telegram's own value is 10. */
    public static int getSeekSeconds() {
        final int cached = cachedSeekSeconds;
        if (cached > 0) {
            return cached;
        }
        final SharedPreferences p = prefs();
        if (p == null) {
            return 10;
        }
        final int value = p.getInt(KEY_SEEK_SECONDS, 10);
        int safe = 10;
        for (int option : SEEK_OPTIONS) {
            if (option == value) {
                safe = value;
            }
        }
        cachedSeekSeconds = safe;
        return safe;
    }

    public static int getSeekMillis() {
        return getSeekSeconds() * 1000;
    }

    /** Moves to the next option: 5, 10, 15, 30 and back to 5. */
    public static void cycleSeekSeconds() {
        final SharedPreferences p = prefs();
        if (p == null) {
            return;
        }
        final int current = getSeekSeconds();
        int next = SEEK_OPTIONS[0];
        for (int i = 0; i < SEEK_OPTIONS.length - 1; i++) {
            if (SEEK_OPTIONS[i] == current) {
                next = SEEK_OPTIONS[i + 1];
            }
        }
        cachedSeekSeconds = next;
        p.edit().putInt(KEY_SEEK_SECONDS, next).apply();
    }

    /** Sticker size from 4 to 16. 10 is Telegram's own size (half of the screen width). */
    public static int getStickerSize() {
        final int cached = cachedStickerSize;
        if (cached >= 0) {
            return cached;
        }
        final SharedPreferences p = prefs();
        if (p == null) {
            return 10;
        }
        final int value = Math.max(4, Math.min(16, p.getInt(KEY_STICKER_SIZE, 10)));
        cachedStickerSize = value;
        return value;
    }

    public static void setStickerSize(int value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            final int safe = Math.max(4, Math.min(16, value));
            cachedStickerSize = safe;
            p.edit().putInt(KEY_STICKER_SIZE, safe).apply();
        }
    }

    /** 1.0 at the default size. Animated emoji and dice keep their own size. */
    public static float getStickerMultiplier(org.telegram.messenger.MessageObject message) {
        if (message != null && (message.isAnimatedEmoji() || message.isDice())) {
            return 1f;
        }
        return getStickerSize() / 10f;
    }

    /** Pure black backgrounds in the dark theme (for AMOLED screens). Off by default. */
    public static boolean isAmoled() {
        final int cached = cachedAmoled;
        if (cached >= 0) {
            return cached == 1;
        }
        final SharedPreferences p = prefs();
        if (p == null) {
            return false;
        }
        final boolean value = p.getBoolean(KEY_AMOLED, false);
        cachedAmoled = value ? 1 : 0;
        return value;
    }

    public static void setAmoled(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            cachedAmoled = value ? 1 : 0;
            p.edit().putBoolean(KEY_AMOLED, value).apply();
        }
    }

    private static volatile boolean restartNeeded;

    public static boolean isRestartNeeded() {
        return restartNeeded;
    }

    public static void setRestartNeeded(boolean value) {
        restartNeeded = value;
    }

    public static boolean isHideFloatingButton() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_HIDE_FAB, false);
    }

    public static void setHideFloatingButton(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_HIDE_FAB, value).apply();
        }
    }

    public static boolean isMiniAvatars() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_MINI_AVATARS, false);
    }

    public static void setMiniAvatars(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_MINI_AVATARS, value).apply();
        }
    }

    public static boolean isFullNumbers() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_FULL_NUMBERS, false);
    }

    public static void setFullNumbers(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_FULL_NUMBERS, value).apply();
        }
    }

    public static boolean isSecondsTime() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_SECONDS_TIME, false);
    }

    public static void setSecondsTime(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_SECONDS_TIME, value).apply();
        }
    }

    public static boolean isNoNotificationDelay() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_NO_NOTIF_DELAY, false);
    }

    public static void setNoNotificationDelay(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_NO_NOTIF_DELAY, value).apply();
        }
    }

    public static boolean isNoTail() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_NO_TAIL, false);
    }

    public static void setNoTail(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_NO_TAIL, value).apply();
        }
    }

    public static boolean isHideShare() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_HIDE_SHARE, false);
    }

    public static void setHideShare(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_HIDE_SHARE, value).apply();
        }
    }

    public static boolean isHideSendAs() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_HIDE_SENDAS, false);
    }

    public static void setHideSendAs(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_HIDE_SENDAS, value).apply();
        }
    }

    public static boolean isHideStories() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_HIDE_STORIES, false);
    }

    public static void setHideStories(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_HIDE_STORIES, value).apply();
        }
    }

    /** 0 blue (Telegram default), 1 green, 2 pink. */
    public static int getAppColor() {
        final SharedPreferences p = prefs();
        final int value = p == null ? 0 : p.getInt(KEY_APP_COLOR, 0);
        return value >= 0 && value < MaterialGramThemeColors.COUNT ? value : 0;
    }

    public static void setAppColor(int color) {
        final SharedPreferences p = prefs();
        if (p != null && color >= 0 && color < MaterialGramThemeColors.COUNT) {
            p.edit().putInt(KEY_APP_COLOR, color).apply();
        }
    }

    /** Material You look of the voice recording panel. Off by default. */
    public static boolean isMaterialVoiceEnabled() {
        final SharedPreferences p = prefs();
        return p != null && p.getBoolean(KEY_MATERIAL_VOICE, false);
    }

    public static void setMaterialVoiceEnabled(boolean enabled) {
        final SharedPreferences p = prefs();
        if (p != null) {
            p.edit().putBoolean(KEY_MATERIAL_VOICE, enabled).apply();
        }
    }

    /** One of MaterialGramShapes.CIRCLE ... MaterialGramShapes.HEART. Local only, never sent anywhere. */
    public static int getAvatarShape() {
        final int cached = cachedAvatarShape;
        if (cached >= 0) {
            return cached;
        }
        final SharedPreferences p = prefs();
        if (p == null) {
            return MaterialGramShapes.CIRCLE;
        }
        final int value = p.getInt(KEY_AVATAR_SHAPE, MaterialGramShapes.CIRCLE);
        final int safe = value >= 0 && value < MaterialGramShapes.COUNT ? value : MaterialGramShapes.CIRCLE;
        cachedAvatarShape = safe;
        return safe;
    }

    public static void setAvatarShape(int shape) {
        final SharedPreferences p = prefs();
        if (p != null && shape >= 0 && shape < MaterialGramShapes.COUNT) {
            cachedAvatarShape = shape;
            p.edit().putInt(KEY_AVATAR_SHAPE, shape).apply();
        }
    }
}
""")

    # Outlines of every selectable avatar shape (pure geometry, no Telegram dependencies).
    write_text(ui_root / "MaterialGramShapes.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;

public final class MaterialGramShapes {
    public static final int CIRCLE = 0;
    public static final int ROUNDED = 1;
    public static final int SQUARE = 2;
    public static final int COOKIE = 3;
    public static final int CLOVER = 4;
    public static final int BURST = 5;
    public static final int SUN = 6;
    public static final int PENTAGON = 7;
    public static final int HEXAGON = 8;
    public static final int HEART = 9;
    public static final int COUNT = 10;

    private static final RectF TMP = new RectF();
    private static final ThreadLocal<Path> DRAW_PATH = new ThreadLocal<Path>() {
        @Override
        protected Path initialValue() {
            return new Path();
        }
    };

    private MaterialGramShapes() {
    }

    /**
     * Photo avatars: Telegram draws them as a round rect whose radius is half the size.
     * Draws the chosen shape instead and returns true; returns false (draw normally) for anything else.
     */
    public static boolean drawAvatarRoundRect(Canvas canvas, RectF rect, float radius, Paint paint) {
        final int shape = MaterialGramSettings.getAvatarShape();
        if (shape == CIRCLE || canvas == null) {
            return false;
        }
        final float w = rect.width();
        final float h = rect.height();
        if (w < dp(20) || w > dp(180) || Math.abs(w - h) > 1.5f || radius < w / 2f - 1.5f) {
            return false;
        }
        final Path path = DRAW_PATH.get();
        fillPath(path, shape, rect.left, rect.top, w);
        canvas.drawPath(path, paint);
        return true;
    }

    /** Letter avatars (AvatarDrawable): the canvas is already translated to the avatar's corner. */
    public static boolean drawAvatarCircle(Canvas canvas, float size, Paint paint) {
        final int shape = MaterialGramSettings.getAvatarShape();
        if (shape == CIRCLE || canvas == null || size < dp(20) || size > dp(220)) {
            return false;
        }
        final Path path = DRAW_PATH.get();
        fillPath(path, shape, 0, 0, size);
        canvas.drawPath(path, paint);
        return true;
    }

    /** Writes the outline of the shape into out, fitted into the square (left, top, size). */
    public static void fillPath(Path out, int shape, float left, float top, float size) {
        out.reset();
        final float cx = left + size / 2f;
        final float cy = top + size / 2f;
        final float r = size / 2f;
        switch (shape) {
            case ROUNDED:
                TMP.set(left, top, left + size, top + size);
                out.addRoundRect(TMP, size * 0.3f, size * 0.3f, Path.Direction.CW);
                break;
            case SQUARE:
                TMP.set(left, top, left + size, top + size);
                out.addRoundRect(TMP, size * 0.02f, size * 0.02f, Path.Direction.CW);
                break;
            case COOKIE:
                lobes(out, cx, cy, r, 9, 0.10f, 1f, -90f);
                break;
            case CLOVER:
                lobes(out, cx, cy, r, 4, 0.17f, 1f, 45f);
                break;
            case BURST:
                lobes(out, cx, cy, r, 12, 0.16f, 3f, -90f);
                break;
            case SUN:
                lobes(out, cx, cy, r, 8, 0.15f, 2f, -90f);
                break;
            case PENTAGON:
                polygon(out, cx, cy, r * 0.98f, 5, 0.2f);
                break;
            case HEXAGON:
                polygon(out, cx, cy, r, 6, 0.2f);
                break;
            case HEART:
                heart(out, left, top, size);
                break;
            case CIRCLE:
            default:
                out.addCircle(cx, cy, r, Path.Direction.CW);
                break;
        }
    }

    /** A circle whose radius swells and shrinks n times: cookies, clovers, bursts, suns. */
    private static void lobes(Path out, float cx, float cy, float r, int n, float amp, float sharp, float rotationDeg) {
        final int steps = 360;
        final double rot = Math.toRadians(rotationDeg);
        for (int i = 0; i <= steps; i++) {
            final double theta = Math.PI * 2 * i / steps;
            final double bump = Math.pow((1.0 + Math.cos(n * (theta - rot))) / 2.0, sharp);
            final double radius = r * (1.0 - amp + amp * bump);
            final float x = (float) (cx + radius * Math.cos(theta));
            final float y = (float) (cy + radius * Math.sin(theta));
            if (i == 0) {
                out.moveTo(x, y);
            } else {
                out.lineTo(x, y);
            }
        }
        out.close();
    }

    /** Regular polygon with softly rounded corners. */
    private static void polygon(Path out, float cx, float cy, float r, int n, float corner) {
        final float[] vx = new float[n];
        final float[] vy = new float[n];
        for (int i = 0; i < n; i++) {
            final double a = -Math.PI / 2 + Math.PI * 2 * i / n;
            vx[i] = (float) (cx + r * Math.cos(a));
            vy[i] = (float) (cy + r * Math.sin(a));
        }
        for (int i = 0; i < n; i++) {
            final int prev = (i + n - 1) % n;
            final int next = (i + 1) % n;
            final float p1x = vx[i] + (vx[prev] - vx[i]) * corner;
            final float p1y = vy[i] + (vy[prev] - vy[i]) * corner;
            final float p2x = vx[i] + (vx[next] - vx[i]) * corner;
            final float p2y = vy[i] + (vy[next] - vy[i]) * corner;
            if (i == 0) {
                out.moveTo(p1x, p1y);
            } else {
                out.lineTo(p1x, p1y);
            }
            out.quadTo(vx[i], vy[i], p2x, p2y);
        }
        out.close();
    }

    private static void heart(Path out, float left, float top, float size) {
        out.moveTo(left + size * 0.5f, top + size * 0.92f);
        out.cubicTo(left + size * 0.05f, top + size * 0.58f, left - size * 0.02f, top + size * 0.30f, left + size * 0.18f, top + size * 0.14f);
        out.cubicTo(left + size * 0.33f, top + size * 0.02f, left + size * 0.48f, top + size * 0.12f, left + size * 0.5f, top + size * 0.28f);
        out.cubicTo(left + size * 0.52f, top + size * 0.12f, left + size * 0.67f, top + size * 0.02f, left + size * 0.82f, top + size * 0.14f);
        out.cubicTo(left + size * 1.02f, top + size * 0.30f, left + size * 0.95f, top + size * 0.58f, left + size * 0.5f, top + size * 0.92f);
        out.close();
    }
}
""")

    # Shapes for the chat input panel buttons (Material You style).
    write_text(ui_root / "MaterialGramInputStyle.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;

public final class MaterialGramInputStyle {
    private static final ThreadLocal<Path> PATH = new ThreadLocal<Path>() {
        @Override
        protected Path initialValue() {
            return new Path();
        }
    };

    private MaterialGramInputStyle() {
    }

    /**
     * Mic / send button: small corners on the left, big ones on the right.
     * Returns false when the style is off, so the caller draws its usual round button.
     */
    public static boolean drawActionButton(Canvas canvas, RectF rect, Paint paint) {
        if (canvas == null || !MaterialGramSettings.isMaterialInputEnabled()) {
            return false;
        }
        final float big = rect.height() / 2f;
        final float small = Math.min(big, dp(10));
        final Path path = PATH.get();
        path.reset();
        // order: top-left, top-right, bottom-right, bottom-left (x and y each)
        path.addRoundRect(rect, new float[]{small, small, big, big, big, big, small, small}, Path.Direction.CW);
        canvas.drawPath(path, paint);
        return true;
    }
}
""")

    # Screenshot mode: masks phone and username where they are shown.
    write_text(ui_root / "MaterialGramPrivacy.java", """package org.telegram.ui;

public final class MaterialGramPrivacy {
    private MaterialGramPrivacy() {
    }

    /** "+7 (978) 740-16-36" becomes "+7 (•••) •••-••-••": the country code stays, digits go. */
    public static String phone(String formatted) {
        if (formatted == null || !MaterialGramSettings.isScreenshotModeEnabled()) {
            return formatted;
        }
        final StringBuilder out = new StringBuilder(formatted.length());
        int kept = 0;
        for (int i = 0; i < formatted.length(); i++) {
            final char c = formatted.charAt(i);
            if (Character.isDigit(c)) {
                if (kept < 1) {
                    out.append(c);
                    kept++;
                } else {
                    out.append('\u2022');
                }
            } else {
                out.append(c);
            }
        }
        return out.toString();
    }

    /** For profile pages: only your own data is masked. */
    public static String phone(boolean own, String formatted) {
        return own ? phone(formatted) : formatted;
    }

    public static String username(boolean own, String username) {
        return own ? username(username) : username;
    }

    public static String username(String username) {
        if (username == null || !MaterialGramSettings.isScreenshotModeEnabled()) {
            return username;
        }
        return "\u2022\u2022\u2022\u2022\u2022\u2022";
    }
}
""")

    # Pure black backgrounds for AMOLED screens: only dark colours of a few background keys are touched.
    write_text(ui_root / "MaterialGramAmoled.java", """package org.telegram.ui;

import androidx.core.graphics.ColorUtils;

import org.telegram.ui.ActionBar.Theme;

import java.lang.reflect.Field;

public final class MaterialGramAmoled {
    // Looked up by name, so a key missing in some Telegram version is simply skipped.
    private static final String[] BLACK_KEYS = {
        "key_windowBackgroundWhite",
        "key_windowBackgroundGray",
        "key_actionBarDefault",
        "key_chats_menuBackground",
        "key_dialogBackground",
        "key_dialogBackgroundGray",
        "key_actionBarDefaultSubmenuBackground",
        "key_chat_messagePanelBackground",
        "key_chat_emojiPanelBackground",
        "key_graySection"
    };
    private static volatile boolean[] mask;

    private MaterialGramAmoled() {
    }

    private static boolean[] buildMask() {
        final boolean[] result = new boolean[8192];
        for (String name : BLACK_KEYS) {
            try {
                final Field field = Theme.class.getField(name);
                final int key = field.getInt(null);
                if (key >= 0 && key < result.length) {
                    result[key] = true;
                }
            } catch (Throwable ignore) {
            }
        }
        return result;
    }

    /** Called with every colour Theme returns: dark backgrounds become pure black, everything else is untouched. */
    public static int apply(int key, int color) {
        if (!MaterialGramSettings.isAmoled()) {
            return color;
        }
        boolean[] m = mask;
        if (m == null) {
            m = buildMask();
            mask = m;
        }
        if (key < 0 || key >= m.length || !m[key]) {
            return color;
        }
        if (((color >>> 24) & 0xFF) < 0xF0) {
            return color;
        }
        return ColorUtils.calculateLuminance(color) < 0.2 ? 0xFF000000 : color;
    }
}
""")

    # Slider with a live preview square: sticker size in the chat settings.
    write_text(ui_root / "MaterialGramSliderCell.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.SeekBar;
import android.widget.TextView;

import androidx.core.graphics.ColorUtils;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;

public class MaterialGramSliderCell extends FrameLayout {
    public interface Listener {
        void onValueChanged(int value);
    }

    public static final int MIN = 4;
    public static final int MAX = 16;

    private final TextView titleView;
    private final TextView valueView;
    private final TextView minView;
    private final TextView maxView;
    private final SeekBar seekBar;
    private final PreviewView preview;
    private Listener listener;
    private int value = 10;

    public MaterialGramSliderCell(Context context) {
        super(context);

        titleView = new TextView(context);
        titleView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16);
        titleView.setTypeface(AndroidUtilities.bold());
        titleView.setText(LocaleController.getString(R.string.MaterialGramStickerSize));
        addView(titleView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.LEFT, 21, 16, 80, 0));

        valueView = new TextView(context);
        valueView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15);
        valueView.setTypeface(AndroidUtilities.bold());
        addView(valueView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.RIGHT, 0, 16, 21, 0));

        preview = new PreviewView(context);
        addView(preview, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, 150, Gravity.TOP, 0, 46, 0, 0));

        seekBar = new SeekBar(context);
        seekBar.setMax(MAX - MIN);
        seekBar.setPadding(dp(21), 0, dp(21), 0);
        seekBar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar bar, int progress, boolean fromUser) {
                value = MIN + progress;
                valueView.setText(String.valueOf(value));
                preview.invalidate();
            }

            @Override
            public void onStartTrackingTouch(SeekBar bar) {
            }

            @Override
            public void onStopTrackingTouch(SeekBar bar) {
                if (listener != null) {
                    listener.onValueChanged(value);
                }
            }
        });
        addView(seekBar, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, 40, Gravity.TOP, 0, 200, 0, 0));

        minView = new TextView(context);
        minView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        minView.setText(LocaleController.getString(R.string.MaterialGramStickerSmall));
        addView(minView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.LEFT, 21, 242, 0, 0));

        maxView = new TextView(context);
        maxView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        maxView.setText(LocaleController.getString(R.string.MaterialGramStickerBig));
        addView(maxView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.RIGHT, 0, 242, 21, 0));

        updateColors();
    }

    public void setListener(Listener listener) {
        this.listener = listener;
    }

    public void setValue(int newValue) {
        value = Math.max(MIN, Math.min(MAX, newValue));
        seekBar.setProgress(value - MIN);
        valueView.setText(String.valueOf(value));
        preview.invalidate();
    }

    public void updateColors() {
        final int accent = Theme.getColor(Theme.key_featuredStickers_addButton);
        final int gray = Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2);
        titleView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        valueView.setTextColor(accent);
        minView.setTextColor(gray);
        maxView.setTextColor(gray);
        seekBar.setProgressTintList(ColorStateList.valueOf(accent));
        seekBar.setThumbTintList(ColorStateList.valueOf(accent));
        seekBar.setProgressBackgroundTintList(ColorStateList.valueOf(ColorUtils.setAlphaComponent(gray, 70)));
        preview.invalidate();
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(dp(272), MeasureSpec.EXACTLY));
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        updateColors();
    }

    /** A square that grows and shrinks with the slider, so the change is visible right away. */
    private class PreviewView extends View {
        private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF rect = new RectF();

        PreviewView(Context context) {
            super(context);
            text.setTextAlign(Paint.Align.CENTER);
            text.setTypeface(AndroidUtilities.bold());
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final int accent = Theme.getColor(Theme.key_featuredStickers_addButton);
            final float side = dp(142) * value / (float) MAX;
            final float cx = getWidth() / 2f;
            final float cy = getHeight() / 2f;
            rect.set(cx - side / 2f, cy - side / 2f, cx + side / 2f, cy + side / 2f);
            fill.setColor(ColorUtils.setAlphaComponent(accent, 46));
            canvas.drawRoundRect(rect, side * 0.2f, side * 0.2f, fill);
            text.setColor(accent);
            text.setTextSize(Math.max(dp(14), side * 0.3f));
            canvas.drawText(String.valueOf(value), cx, cy + text.getTextSize() * 0.35f, text);
        }
    }
}
""")

    # App colour: picks the matching accent of the light and dark theme and applies it.
    write_text(ui_root / "MaterialGramThemeColors.java", """package org.telegram.ui;

import android.graphics.Color;
import android.view.View;

import org.telegram.ui.ActionBar.Theme;

public final class MaterialGramThemeColors {
    public static final int BLUE = 0;
    public static final int GREEN = 1;
    public static final int PINK = 2;
    public static final int COUNT = 3;

    private static final float[] HUES = {212f, 125f, 335f};

    private MaterialGramThemeColors() {
    }

    /** Accent of the theme closest to the wanted colour; blue is the theme's own default accent. */
    private static Theme.ThemeAccent pick(Theme.ThemeInfo theme, int preset) {
        if (theme == null || theme.themeAccents == null || theme.themeAccents.isEmpty()) {
            return null;
        }
        if (preset == BLUE && theme.themeAccentsMap != null) {
            Theme.ThemeAccent def = theme.themeAccentsMap.get(Theme.DEFALT_THEME_ACCENT_ID);
            if (def == null) {
                def = theme.themeAccentsMap.get(0);
            }
            if (def != null) {
                return def;
            }
        }
        Theme.ThemeAccent best = null;
        float bestDistance = 1000f;
        final float[] hsv = new float[3];
        for (Theme.ThemeAccent accent : theme.themeAccents) {
            Color.colorToHSV(accent.accentColor, hsv);
            if (hsv[1] < 0.3f || hsv[2] < 0.3f) {
                continue;
            }
            float distance = Math.abs(hsv[0] - HUES[preset]);
            distance = Math.min(distance, 360f - distance);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = accent;
            }
        }
        return best;
    }

    private static void applyTo(Theme.ThemeInfo theme, boolean night, int preset, boolean active, View from) {
        final Theme.ThemeAccent accent = pick(theme, preset);
        if (accent == null || theme.currentAccentId == accent.id) {
            return;
        }
        if (active) {
            Theme.switchThemeWithReveal(theme, night, accent.id, from);
        } else {
            theme.setCurrentAccentId(accent.id);
            Theme.saveThemeAccents(theme, true, false, true, false);
        }
    }

    /** Both the light and the dark theme get the colour, so day/night switching stays consistent. */
    public static void apply(int preset, View from) {
        if (preset < 0 || preset >= COUNT) {
            return;
        }
        final Theme.ThemeInfo day = Theme.getCurrentTheme();
        final Theme.ThemeInfo night = Theme.getCurrentNightTheme();
        final boolean nightActive = Theme.isCurrentThemeNight();
        if (day == night) {
            applyTo(day, nightActive, preset, true, from);
            return;
        }
        applyTo(day, false, preset, !nightActive, from);
        applyTo(night, true, preset, nightActive, from);
    }
}
""")

    write_text(ui_root / "MaterialGramColorPickerCell.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.View;
import android.widget.LinearLayout;

import androidx.core.graphics.ColorUtils;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.Theme;

public class MaterialGramColorPickerCell extends LinearLayout {
    public interface Listener {
        void onColorSelected(int preset, View view);
    }

    private static final int[] COLORS = {0xFF3B82F6, 0xFF34A853, 0xFFEC6FA5};
    private static final int[] NAMES = {
        R.string.MaterialGramColorBlue,
        R.string.MaterialGramColorGreen,
        R.string.MaterialGramColorPink
    };

    private final ColorItemView[] items = new ColorItemView[MaterialGramThemeColors.COUNT];
    private Listener listener;

    public MaterialGramColorPickerCell(Context context) {
        super(context);
        setOrientation(HORIZONTAL);
        setPadding(dp(8), dp(8), dp(8), dp(8));
        for (int i = 0; i < items.length; i++) {
            final int preset = i;
            items[i] = new ColorItemView(context, COLORS[i], LocaleController.getString(NAMES[i]));
            items[i].setOnClickListener(v -> {
                setSelected(preset);
                if (listener != null) {
                    listener.onColorSelected(preset, v);
                }
            });
            addView(items[i], new LinearLayout.LayoutParams(0, dp(100), 1f));
        }
    }

    public void setListener(Listener listener) {
        this.listener = listener;
    }

    public void setSelected(int preset) {
        for (int i = 0; i < items.length; i++) {
            items[i].setPicked(i == preset);
        }
    }

    private static class ColorItemView extends View {
        private final int color;
        private final String label;
        private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint ring = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF rect = new RectF();
        private boolean picked;

        ColorItemView(Context context, int color, String label) {
            super(context);
            this.color = color;
            this.label = label;
            ring.setStyle(Paint.Style.STROKE);
            ring.setStrokeWidth(dp(3));
            text.setTextSize(dp(13));
            text.setTypeface(AndroidUtilities.bold());
            text.setTextAlign(Paint.Align.CENTER);
        }

        void setPicked(boolean picked) {
            if (this.picked != picked) {
                this.picked = picked;
                invalidate();
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final float w = getWidth();
            final float h = getHeight();
            if (picked) {
                fill.setColor(ColorUtils.setAlphaComponent(color, 40));
                rect.set(dp(6), dp(2), w - dp(6), h - dp(2));
                canvas.drawRoundRect(rect, dp(26), dp(26), fill);
            }
            final float cx = w / 2f;
            final float cy = dp(38);
            fill.setColor(color);
            canvas.drawCircle(cx, cy, dp(22), fill);
            if (picked) {
                ring.setColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
                canvas.drawCircle(cx, cy, dp(27), ring);
            }
            text.setColor(Theme.getColor(picked ? Theme.key_windowBackgroundWhiteBlackText : Theme.key_windowBackgroundWhiteGrayText2));
            canvas.drawText(label, cx, dp(84), text);
        }
    }
}
""")

    # Voice recording look: morphing blob and live waveform.
    write_text(ui_root / "MaterialGramVoiceStyle.java", """package org.telegram.ui;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.os.SystemClock;

public final class MaterialGramVoiceStyle {
    // lobes, amplitude, sharpness of the shapes the blob morphs through
    private static final float[][] SHAPES = {
        {9, 0.10f, 1f},
        {12, 0.16f, 3f},
        {5, 0.14f, 1.5f},
        {8, 0.15f, 2f},
        {4, 0.17f, 1f}
    };
    private static final long HOLD_MS = 700;
    private static final long MORPH_MS = 450;
    private static final Path BLOB = new Path();

    private MaterialGramVoiceStyle() {
    }

    private static double radius(float[] shape, double theta, double rotation) {
        final double bump = Math.pow((1.0 + Math.cos(shape[0] * (theta - rotation))) / 2.0, shape[2]);
        return 1.0 - shape[1] + shape[1] * bump;
    }

    /** Draws a blob that slowly rotates and morphs from one shape to the next. Call from onDraw (UI thread). */
    public static void drawBlob(Canvas canvas, float cx, float cy, float r, Paint paint) {
        final long now = SystemClock.uptimeMillis();
        final long cycle = HOLD_MS + MORPH_MS;
        final int index = (int) ((now / cycle) % SHAPES.length);
        final int next = (index + 1) % SHAPES.length;
        final long inCycle = now % cycle;
        float t = inCycle <= HOLD_MS ? 0f : (inCycle - HOLD_MS) / (float) MORPH_MS;
        t = t * t * (3f - 2f * t);
        final double rotation = (now % 6000L) / 6000.0 * Math.PI * 2;
        final float[] a = SHAPES[index];
        final float[] b = SHAPES[next];

        BLOB.reset();
        final int steps = 120;
        for (int i = 0; i <= steps; i++) {
            final double theta = Math.PI * 2 * i / steps;
            final double ra = radius(a, theta, rotation);
            final double rb = radius(b, theta, rotation);
            final double rr = r * (ra + (rb - ra) * t);
            final float x = (float) (cx + rr * Math.cos(theta));
            final float y = (float) (cy + rr * Math.sin(theta));
            if (i == 0) {
                BLOB.moveTo(x, y);
            } else {
                BLOB.lineTo(x, y);
            }
        }
        BLOB.close();
        canvas.drawPath(BLOB, paint);
    }
}
""")

    write_text(ui_root / "MaterialGramWaveView.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.os.SystemClock;
import android.view.View;

import org.telegram.ui.ActionBar.Theme;

/** Live waveform of the voice being recorded. Fed with the amplitude (0..100) Telegram reports. */
public class MaterialGramWaveView extends View {
    public interface CancelProvider {
        float getCancelProgress();
    }

    private static final int MAX_BARS = 96;
    private static final long STEP_MS = 90;

    private final float[] levels = new float[MAX_BARS];
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();
    private CancelProvider cancelProvider;
    private long lastPush;
    private float smoothed;

    public MaterialGramWaveView(Context context) {
        super(context);
    }

    public void setCancelProvider(CancelProvider provider) {
        cancelProvider = provider;
    }

    public void reset() {
        for (int i = 0; i < levels.length; i++) {
            levels[i] = 0f;
        }
        smoothed = 0f;
        lastPush = SystemClock.uptimeMillis();
        invalidate();
    }

    /** amplitude is Telegram's 0..100 level; every call adds one bar. */
    public void pushAmplitude(float amplitude) {
        final float v = Math.max(0f, Math.min(1f, amplitude / 100f));
        smoothed += (v - smoothed) * 0.6f;
        System.arraycopy(levels, 1, levels, 0, levels.length - 1);
        levels[levels.length - 1] = smoothed;
        lastPush = SystemClock.uptimeMillis();
        invalidate();
    }

    @Override
    protected void onVisibilityChanged(View changedView, int visibility) {
        super.onVisibilityChanged(changedView, visibility);
        if (visibility == VISIBLE) {
            reset();
        }
    }

    @Override
    protected void onDraw(Canvas canvas) {
        final float w = getWidth();
        final float h = getHeight();
        final float cancel = cancelProvider == null ? 0f : Math.max(0f, Math.min(1f, cancelProvider.getCancelProgress()));
        final float left = dp(112) + (w * 0.62f - dp(112)) * cancel;
        final float right = w - dp(14);
        if (right - left < dp(24)) {
            return;
        }
        final float barWidth = dp(3);
        final float step = dp(6);
        final int count = Math.min(MAX_BARS, (int) ((right - left) / step));
        final float shift = Math.min(1f, (SystemClock.uptimeMillis() - lastPush) / (float) STEP_MS) * step;
        final int accent = Theme.getColor(Theme.key_featuredStickers_addButton);
        paint.setColor(accent);
        canvas.save();
        canvas.clipRect(left, 0, right, h);
        for (int i = 0; i < count; i++) {
            final float level = levels[levels.length - 1 - i];
            final float barHeight = dp(4) + (h - dp(4)) * (float) Math.pow(level, 0.7);
            final float x = right - barWidth - i * step - shift;
            paint.setAlpha(i < 3 ? 120 + i * 30 : 235);
            rect.set(x, (h - barHeight) / 2f, x + barWidth, (h + barHeight) / 2f);
            canvas.drawRoundRect(rect, barWidth / 2f, barWidth / 2f, paint);
        }
        canvas.restore();
        postInvalidateOnAnimation();
    }
}
""")

    # "Restart needed" banner with a button that restarts the app.
    write_text(ui_root / "MaterialGramRestart.java", """package org.telegram.ui;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;

import org.telegram.messenger.ApplicationLoader;

public final class MaterialGramRestart {
    private MaterialGramRestart() {
    }

    /** Relaunches the app: schedules the launch intent a moment later and ends this process. */
    public static void restart() {
        final Context context = ApplicationLoader.applicationContext;
        try {
            final Intent intent = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            if (intent != null) {
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
                final PendingIntent pending = PendingIntent.getActivity(
                        context, 7011, intent, PendingIntent.FLAG_CANCEL_CURRENT | PendingIntent.FLAG_IMMUTABLE);
                final AlarmManager alarm = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
                alarm.set(AlarmManager.RTC, System.currentTimeMillis() + 250, pending);
            }
        } catch (Throwable ignore) {
        }
        android.os.Process.killProcess(android.os.Process.myPid());
        System.exit(0);
    }
}
""")

    write_text(ui_root / "MaterialGramRestartCell.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.view.Gravity;
import android.util.TypedValue;
import android.widget.FrameLayout;
import android.widget.TextView;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;

public class MaterialGramRestartCell extends FrameLayout {
    public interface Listener {
        void onRestart();
    }

    private final TextView textView;
    private final TextView button;

    public MaterialGramRestartCell(Context context) {
        super(context);

        textView = new TextView(context);
        textView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15);
        textView.setText(LocaleController.getString(R.string.MaterialGramRestartText));
        addView(textView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.LEFT, 20, 16, 20, 0));

        button = new TextView(context);
        button.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15);
        button.setTypeface(AndroidUtilities.bold());
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(24), 0, dp(24), 0);
        button.setText(LocaleController.getString(R.string.MaterialGramRestartButton));
        addView(button, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, 40, Gravity.BOTTOM | Gravity.LEFT, 20, 0, 0, 14));
        updateColors();
    }

    public void setListener(Listener listener) {
        button.setOnClickListener(v -> {
            if (listener != null) {
                listener.onRestart();
            }
        });
    }

    public void updateColors() {
        textView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        button.setTextColor(0xFFFFFFFF);
        button.setBackground(Theme.createRoundRectDrawable(dp(20), Theme.getColor(Theme.key_featuredStickers_addButton)));
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(dp(118), MeasureSpec.EXACTLY));
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        updateColors();
    }
}
""")

    # Horizontal shape picker row.
    write_text(ui_root / "MaterialGramShapePickerCell.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.core.graphics.ColorUtils;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;

public class MaterialGramShapePickerCell extends FrameLayout {
    public interface Listener {
        void onShapeSelected(int shape);
    }

    private static final int[] NAMES = {
        R.string.MaterialGramShapeCircle,
        R.string.MaterialGramShapeRounded,
        R.string.MaterialGramShapeSquare,
        R.string.MaterialGramShapeCookie,
        R.string.MaterialGramShapeClover,
        R.string.MaterialGramShapeBurst,
        R.string.MaterialGramShapeSun,
        R.string.MaterialGramShapePentagon,
        R.string.MaterialGramShapeHexagon,
        R.string.MaterialGramShapeHeart
    };

    private final TextView titleView;
    private final TextView subtitleView;
    private final TextView valueView;
    private final HorizontalScrollView scrollView;
    private final ShapeItemView[] items = new ShapeItemView[MaterialGramShapes.COUNT];
    private Listener listener;
    private int selected = -1;

    public MaterialGramShapePickerCell(Context context) {
        super(context);

        titleView = new TextView(context);
        titleView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16);
        titleView.setTypeface(AndroidUtilities.bold());
        titleView.setText(LocaleController.getString(R.string.MaterialGramAvatarShapeTitle));
        addView(titleView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.LEFT, 21, 16, 130, 0));

        subtitleView = new TextView(context);
        subtitleView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        subtitleView.setText(LocaleController.getString(R.string.MaterialGramAvatarShapeInfo));
        addView(subtitleView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.LEFT, 21, 40, 130, 0));

        valueView = new TextView(context);
        valueView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15);
        valueView.setTypeface(AndroidUtilities.bold());
        addView(valueView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.RIGHT, 0, 20, 21, 0));

        scrollView = new HorizontalScrollView(context);
        scrollView.setHorizontalScrollBarEnabled(false);
        scrollView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        final LinearLayout row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(dp(8), 0, dp(8), 0);
        for (int i = 0; i < MaterialGramShapes.COUNT; i++) {
            final int shape = i;
            items[i] = new ShapeItemView(context, shape, LocaleController.getString(NAMES[i]));
            items[i].setOnClickListener(v -> {
                setSelected(shape, true);
                if (listener != null) {
                    listener.onShapeSelected(shape);
                }
            });
            row.addView(items[i], new LinearLayout.LayoutParams(dp(84), dp(100)));
        }
        scrollView.addView(row, new FrameLayout.LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT));
        addView(scrollView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, 100, Gravity.TOP, 0, 76, 0, 0));

        updateColors();
    }

    public void setListener(Listener listener) {
        this.listener = listener;
    }

    public void setSelected(int shape, boolean animateScroll) {
        selected = shape;
        for (int i = 0; i < items.length; i++) {
            items[i].setPicked(i == shape);
        }
        valueView.setText(LocaleController.getString(NAMES[shape]));
        scrollView.post(() -> {
            final int target = Math.max(0, items[shape].getLeft() - dp(84));
            if (animateScroll) {
                scrollView.smoothScrollTo(target, 0);
            } else {
                scrollView.scrollTo(target, 0);
            }
        });
    }

    public void updateColors() {
        titleView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        subtitleView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2));
        valueView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        for (ShapeItemView item : items) {
            item.invalidate();
        }
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(dp(188), MeasureSpec.EXACTLY));
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        updateColors();
    }

    private static class ShapeItemView extends View {
        private final int shape;
        private final String label;
        private final Path path = new Path();
        private final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint textPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF rect = new RectF();
        private boolean picked;

        ShapeItemView(Context context, int shape, String label) {
            super(context);
            this.shape = shape;
            this.label = label;
            textPaint.setTextSize(dp(12));
            textPaint.setTypeface(AndroidUtilities.bold());
            textPaint.setTextAlign(Paint.Align.CENTER);
        }

        void setPicked(boolean picked) {
            if (this.picked != picked) {
                this.picked = picked;
                invalidate();
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final int accent = Theme.getColor(Theme.key_featuredStickers_addButton);
            final int gray = Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2);
            final float w = getWidth();
            final float h = getHeight();
            if (picked) {
                fillPaint.setColor(ColorUtils.setAlphaComponent(accent, 46));
                rect.set(dp(4), dp(2), w - dp(4), h - dp(2));
                canvas.drawRoundRect(rect, dp(26), dp(26), fillPaint);
            }
            final float size = dp(48);
            MaterialGramShapes.fillPath(path, shape, (w - size) / 2f, dp(16), size);
            fillPaint.setColor(picked ? accent : gray);
            canvas.drawPath(path, fillPaint);
            textPaint.setColor(picked ? Theme.getColor(Theme.key_windowBackgroundWhiteBlackText) : gray);
            canvas.drawText(label, w / 2f, dp(84), textPaint);
        }
    }
}
""")

    # MaterialGram settings: a hub with categories (like exteraGram) and one page per category.
    write_text(ui_root / "MaterialGramCategoryCell.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.drawable.Drawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;

import androidx.core.content.ContextCompat;
import androidx.core.graphics.ColorUtils;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;

/** A settings row: Material You shaped icon badge, title, optional value and chevron. */
public class MaterialGramCategoryCell extends FrameLayout {
    private final BadgeView badge;
    private final TextView titleView;
    private final TextView valueView;
    private final android.widget.LinearLayout textColumn;
    private final Paint dividerPaint = new Paint();
    private boolean divider;
    private boolean chevron;
    private boolean toggleMode;
    private boolean checked;
    private float switchProgress;
    private android.animation.ValueAnimator switchAnimator;
    private final Paint switchPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final android.graphics.RectF switchRect = new android.graphics.RectF();

    public MaterialGramCategoryCell(Context context) {
        super(context);
        setWillNotDraw(false);

        badge = new BadgeView(context);
        addView(badge, LayoutHelper.createFrame(44, 44, Gravity.LEFT | Gravity.CENTER_VERTICAL, 18, 0, 0, 0));

        // Title and subtitle live in one column: long texts wrap (title up to 2 lines, subtitle up to 3)
        // and end with an ellipsis instead of running under the switch.
        titleView = new TextView(context);
        titleView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 17);
        titleView.setMaxLines(2);
        titleView.setEllipsize(android.text.TextUtils.TruncateAt.END);

        valueView = new TextView(context);
        valueView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 14);
        valueView.setMaxLines(3);
        valueView.setEllipsize(android.text.TextUtils.TruncateAt.END);

        textColumn = new android.widget.LinearLayout(context);
        textColumn.setOrientation(android.widget.LinearLayout.VERTICAL);
        textColumn.addView(titleView, new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));
        final android.widget.LinearLayout.LayoutParams valueLp = new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
        valueLp.topMargin = dp(2);
        textColumn.addView(valueView, valueLp);
        addView(textColumn, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.LEFT | Gravity.CENTER_VERTICAL, 78, 8, 50, 8));
    }

    public void set(String title, String value, int iconRes, int shape, boolean chevron, boolean divider) {
        titleView.setText(title);
        final boolean hasValue = value != null && !value.isEmpty();
        valueView.setText(hasValue ? value : "");
        valueView.setVisibility(hasValue ? View.VISIBLE : View.GONE);
        final FrameLayout.LayoutParams columnParams = (FrameLayout.LayoutParams) textColumn.getLayoutParams();
        columnParams.rightMargin = toggleMode ? dp(84) : dp(50);
        textColumn.setLayoutParams(columnParams);
        this.divider = divider;
        this.chevron = chevron;
        badge.set(iconRes, shape);
        updateColors();
        invalidate();
    }

    /** A row with a shaped icon, a title, a subtitle and our own Material 3 style switch. */
    public void setToggle(String title, String subtitle, int iconRes, int shape, boolean checked, boolean divider) {
        toggleMode = true;
        set(title, subtitle, iconRes, shape, false, divider);
        if (switchAnimator != null) {
            switchAnimator.cancel();
        }
        final float target = checked ? 1f : 0f;
        if (this.checked != checked && isAttachedToWindow()) {
            switchAnimator = android.animation.ValueAnimator.ofFloat(switchProgress, target);
            switchAnimator.setDuration(220);
            switchAnimator.addUpdateListener(a -> {
                switchProgress = (float) a.getAnimatedValue();
                invalidate();
            });
            switchAnimator.start();
        } else {
            switchProgress = target;
        }
        this.checked = checked;
        invalidate();
    }

    public void updateColors() {
        titleView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        valueView.setTextColor(toggleMode
                ? Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2)
                : Theme.getColor(Theme.key_featuredStickers_addButton));
        dividerPaint.setColor(Theme.getColor(Theme.key_divider));
        badge.invalidate();
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        // At least 64dp, taller when the text wraps onto more lines.
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
        final int needed = Math.max(dp(64), getMeasuredHeight());
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(needed, MeasureSpec.EXACTLY));
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        updateColors();
    }

    @Override
    protected void onDraw(Canvas canvas) {
        if (divider) {
            canvas.drawRect(dp(78), getHeight() - 1, getWidth(), getHeight(), dividerPaint);
        }
        if (toggleMode) {
            final float p = switchProgress;
            final int accent = Theme.getColor(Theme.key_featuredStickers_addButton);
            final int gray = Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2);
            final float right = getWidth() - dp(20);
            final float left = right - dp(52);
            final float cy = getHeight() / 2f;
            switchRect.set(left, cy - dp(16), right, cy + dp(16));
            switchPaint.setStyle(Paint.Style.FILL);
            switchPaint.setColor(ColorUtils.blendARGB(ColorUtils.setAlphaComponent(gray, 40), accent, p));
            canvas.drawRoundRect(switchRect, dp(16), dp(16), switchPaint);
            if (p < 1f) {
                switchPaint.setStyle(Paint.Style.STROKE);
                switchPaint.setStrokeWidth(dp(2));
                switchPaint.setColor(ColorUtils.setAlphaComponent(gray, (int) (255 * (1f - p))));
                switchRect.inset(dp(1), dp(1));
                canvas.drawRoundRect(switchRect, dp(15), dp(15), switchPaint);
                switchPaint.setStyle(Paint.Style.FILL);
            }
            final float thumbRadius = dp(8) + dp(4) * p;
            final float thumbX = left + dp(16) + (right - left - dp(32)) * p;
            switchPaint.setColor(ColorUtils.blendARGB(gray, 0xFFFFFFFF, p));
            canvas.drawCircle(thumbX, cy, thumbRadius, switchPaint);
        }
        if (chevron) {
            final float cx = getWidth() - dp(26);
            final float cy = getHeight() / 2f;
            dividerPaint.setStyle(Paint.Style.STROKE);
            dividerPaint.setStrokeWidth(dp(2));
            dividerPaint.setStrokeCap(Paint.Cap.ROUND);
            dividerPaint.setColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2));
            canvas.drawLine(cx - dp(3), cy - dp(6), cx + dp(3), cy, dividerPaint);
            canvas.drawLine(cx + dp(3), cy, cx - dp(3), cy + dp(6), dividerPaint);
            dividerPaint.setStyle(Paint.Style.FILL);
            dividerPaint.setColor(Theme.getColor(Theme.key_divider));
        }
    }

    private static class BadgeView extends View {
        private final Path path = new Path();
        private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
        private Drawable icon;
        private int shape = MaterialGramShapes.COOKIE;

        BadgeView(Context context) {
            super(context);
        }

        void set(int iconRes, int shape) {
            this.shape = shape;
            icon = iconRes == 0 ? null : ContextCompat.getDrawable(getContext(), iconRes);
            if (icon != null) {
                icon = icon.mutate();
            }
            invalidate();
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final int accent = Theme.getColor(Theme.key_featuredStickers_addButton);
            final float size = Math.min(getWidth(), getHeight());
            MaterialGramShapes.fillPath(path, shape, 0, 0, size);
            fill.setColor(ColorUtils.setAlphaComponent(accent, 46));
            canvas.drawPath(path, fill);
            if (icon != null) {
                final int s = dp(24);
                final int l = (int) ((getWidth() - s) / 2f);
                final int t = (int) ((getHeight() - s) / 2f);
                icon.setBounds(l, t, l + s, t + s);
                icon.setColorFilter(new android.graphics.PorterDuffColorFilter(accent, android.graphics.PorterDuff.Mode.SRC_IN));
                icon.draw(canvas);
            }
        }
    }
}
""")

    write_text(ui_root / "MaterialGramHubHeaderCell.java", """package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Path;
import android.graphics.drawable.Drawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;

import androidx.core.content.ContextCompat;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;

/** Logo in a cookie shape, name and version at the top of the MaterialGram hub. */
public class MaterialGramHubHeaderCell extends FrameLayout {
    private final LogoView logo;
    private final TextView nameView;
    private final TextView versionView;

    public MaterialGramHubHeaderCell(Context context) {
        super(context);
        logo = new LogoView(context);
        addView(logo, LayoutHelper.createFrame(104, 104, Gravity.TOP | Gravity.CENTER_HORIZONTAL, 0, 14, 0, 0));

        nameView = new TextView(context);
        nameView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 26);
        nameView.setTypeface(AndroidUtilities.bold());
        nameView.setText("MataGram");
        addView(nameView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.CENTER_HORIZONTAL, 0, 128, 0, 0));

        versionView = new TextView(context);
        versionView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16);
        String version = "";
        try {
            version = context.getPackageManager().getPackageInfo(context.getPackageName(), 0).versionName;
        } catch (Exception ignore) {
        }
        versionView.setText(version == null ? "" : version);
        addView(versionView, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.TOP | Gravity.CENTER_HORIZONTAL, 0, 166, 0, 0));
        updateColors();
    }

    public void updateColors() {
        nameView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        versionView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2));
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(dp(206), MeasureSpec.EXACTLY));
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        updateColors();
    }

    private static class LogoView extends View {
        private final Path path = new Path();
        private final Drawable icon;

        LogoView(Context context) {
            super(context);
            icon = ContextCompat.getDrawable(context, R.drawable.ic_materialgram_icon);
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final float size = Math.min(getWidth(), getHeight());
            MaterialGramShapes.fillPath(path, MaterialGramShapes.COOKIE, 0, 0, size);
            canvas.save();
            canvas.clipPath(path);
            if (icon != null) {
                icon.setBounds(0, 0, (int) size, (int) size);
                icon.draw(canvas);
            }
            canvas.restore();
        }
    }
}
""")

    settings_screen = ui_root / "MaterialGramSettingsActivity.java"
    write_text(settings_screen, """package org.telegram.ui;

import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

import org.telegram.messenger.LocaleController;
import org.telegram.messenger.MessagesController;
import org.telegram.messenger.NotificationCenter;
import org.telegram.messenger.R;
import org.telegram.messenger.browser.Browser;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.INavigationLayout;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Cells.TextInfoPrivacyCell;
import org.telegram.ui.Components.LayoutHelper;
import org.telegram.ui.Components.RecyclerListView;

import java.util.ArrayList;

public class MaterialGramSettingsActivity extends BaseFragment {
    public static final int PAGE_HUB = 0;
    public static final int PAGE_APPEARANCE = 1;
    public static final int PAGE_CHATS = 2;
    public static final int PAGE_PRIVACY = 3;
    public static final int PAGE_CHATLIST = 4;
    public static final int PAGE_MAIN = 5;

    private static final int TYPE_HEADER = 0;
    private static final int TYPE_TOGGLE = 1;
    private static final int TYPE_INFO = 2;
    private static final int TYPE_SHAPES = 3;
    private static final int TYPE_COLORS = 4;
    private static final int TYPE_CATEGORY = 5;
    private static final int TYPE_HUB = 6;
    private static final int TYPE_RESTART = 7;
    private static final int TYPE_SLIDER = 8;

    // Row ids. To add a setting: add an id, put it into a page in updateRows(), handle it in the adapter.
    private static final int ROW_HUB = 1;
    private static final int ROW_CATEGORIES_HEADER = 2;
    private static final int ROW_CAT_APPEARANCE = 3;
    private static final int ROW_CAT_CHATS = 4;
    private static final int ROW_CAT_PRIVACY = 5;
    private static final int ROW_LINKS_HEADER = 6;
    private static final int ROW_LINK_SOURCE = 7;
    private static final int ROW_CAT_CHATLIST = 8;
    private static final int ROW_CAT_MAIN = 9;
    private static final int ROW_NO_TAIL = 61;
    private static final int ROW_HIDE_SHARE = 62;
    private static final int ROW_FULL_NUMBERS = 70;
    private static final int ROW_SECONDS_TIME = 71;
    private static final int ROW_NO_NOTIF_DELAY = 72;
    private static final int ROW_MAIN_INFO = 73;
    private static final int ROW_HIDE_FAB = 40;
    private static final int ROW_HIDE_STORIES = 41;
    private static final int ROW_CHATLIST_INFO = 42;
    private static final int ROW_MINI_AVATARS = 43;
    private static final int ROW_HIDE_SENDAS = 60;
    private static final int ROW_RESTART = 50;
    private static final int ROW_NAV_HEADER = 10;
    private static final int ROW_NAV_TOGGLE = 11;
    private static final int ROW_NAV_INFO = 12;
    private static final int ROW_AVATAR_HEADER = 13;
    private static final int ROW_AVATAR_SHAPES = 14;
    private static final int ROW_AVATAR_INFO = 15;
    private static final int ROW_COLOR_HEADER = 16;
    private static final int ROW_COLOR_PICKER = 17;
    private static final int ROW_COLOR_INFO = 18;
    private static final int ROW_INPUT_TOGGLE = 20;
    private static final int ROW_VOICE_TOGGLE = 21;
    private static final int ROW_INPUT_INFO = 22;
    private static final int ROW_PRIVACY_TOGGLE = 30;
    private static final int ROW_PRIVACY_INFO = 31;
    private static final int ROW_AMOLED_TOGGLE = 150;
    private static final int ROW_AMOLED_INFO = 151;
    private static final int ROW_STICKER_SIZE = 152;
    private static final int ROW_STICKER_INFO = 153;
    private static final int ROW_SEEK_DURATION = 154;

    private final int page;
    private final ArrayList<Integer> rows = new ArrayList<>();
    private RecyclerListView listView;
    private ListAdapter adapter;

    public MaterialGramSettingsActivity() {
        this(PAGE_HUB);
    }

    public MaterialGramSettingsActivity(int page) {
        super();
        this.page = page;
    }

    private void updateRows() {
        rows.clear();
        if (MaterialGramSettings.isRestartNeeded()) {
            rows.add(ROW_RESTART);
        }
        if (page == PAGE_APPEARANCE) {
            rows.add(ROW_NAV_HEADER);
            rows.add(ROW_NAV_TOGGLE);
            rows.add(ROW_NAV_INFO);
            rows.add(ROW_AVATAR_HEADER);
            rows.add(ROW_AVATAR_SHAPES);
            rows.add(ROW_AVATAR_INFO);
            rows.add(ROW_COLOR_HEADER);
            rows.add(ROW_COLOR_PICKER);
            rows.add(ROW_COLOR_INFO);
            rows.add(ROW_AMOLED_TOGGLE);
            rows.add(ROW_AMOLED_INFO);
        } else if (page == PAGE_CHATS) {
            rows.add(ROW_STICKER_SIZE);
            rows.add(ROW_STICKER_INFO);
            rows.add(ROW_INPUT_TOGGLE);
            rows.add(ROW_VOICE_TOGGLE);
            rows.add(ROW_HIDE_SENDAS);
            rows.add(ROW_NO_TAIL);
            rows.add(ROW_HIDE_SHARE);
            rows.add(ROW_INPUT_INFO);
        } else if (page == PAGE_PRIVACY) {
            rows.add(ROW_PRIVACY_TOGGLE);
            rows.add(ROW_PRIVACY_INFO);
        } else if (page == PAGE_MAIN) {
            rows.add(ROW_FULL_NUMBERS);
            rows.add(ROW_SECONDS_TIME);
            rows.add(ROW_NO_NOTIF_DELAY);
            rows.add(ROW_SEEK_DURATION);
            rows.add(ROW_MAIN_INFO);
        } else if (page == PAGE_CHATLIST) {
            rows.add(ROW_HIDE_FAB);
            rows.add(ROW_HIDE_STORIES);
            rows.add(ROW_MINI_AVATARS);
            rows.add(ROW_CHATLIST_INFO);
        } else {
            rows.add(ROW_CATEGORIES_HEADER);
            rows.add(ROW_CAT_APPEARANCE);
            rows.add(ROW_CAT_MAIN);
            rows.add(ROW_CAT_CHATLIST);
            rows.add(ROW_CAT_CHATS);
            rows.add(ROW_CAT_PRIVACY);
            rows.add(ROW_LINKS_HEADER);
            rows.add(ROW_LINK_SOURCE);
        }
    }

    private String pageTitle() {
        if (page == PAGE_APPEARANCE) {
            return LocaleController.getString(R.string.MaterialGramCatAppearance);
        } else if (page == PAGE_CHATS) {
            return LocaleController.getString(R.string.MaterialGramCatChats);
        } else if (page == PAGE_PRIVACY) {
            return LocaleController.getString(R.string.MaterialGramCatPrivacy);
        } else if (page == PAGE_CHATLIST) {
            return LocaleController.getString(R.string.MaterialGramCatChatList);
        } else if (page == PAGE_MAIN) {
            return LocaleController.getString(R.string.MaterialGramCatMain);
        }
        return LocaleController.getString(R.string.MaterialGramSettings);
    }

    @Override
    public boolean onFragmentCreate() {
        updateRows();
        return super.onFragmentCreate();
    }

    @Override
    protected boolean useSimpleActionBar() {
        return true;
    }

    @Override
    public View createView(Context context) {
        setHasOwnBackground(true);
        simpleActionBar.setBackButtonImage(R.drawable.ic_ab_back);
        simpleActionBar.setTitle(pageTitle());
        simpleActionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) {
                    finishFragment();
                }
            }
        });

        FrameLayout frameLayout = new FrameLayout(context);
        fragmentView = frameLayout;

        listView = new RecyclerListView(context);
        listView.setSectionsDrawBackground(true);
        listView.setSections();
        listView.setLayoutManager(new LinearLayoutManager(context));
        listView.setVerticalScrollBarEnabled(false);
        listView.setAdapter(adapter = new ListAdapter(context));
        listView.setOnItemClickListener((view, position) -> onRowClicked(position));
        frameLayout.addView(listView, LayoutHelper.createFrame(
                LayoutHelper.MATCH_PARENT,
                LayoutHelper.MATCH_PARENT
        ));
        return fragmentView;
    }

    private void onRowClicked(int position) {
        final int id = rows.get(position);
        if (id == ROW_CAT_APPEARANCE) {
            presentFragment(new MaterialGramSettingsActivity(PAGE_APPEARANCE));
        } else if (id == ROW_CAT_MAIN) {
            presentFragment(new MaterialGramSettingsActivity(PAGE_MAIN));
        } else if (id == ROW_CAT_CHATLIST) {
            presentFragment(new MaterialGramSettingsActivity(PAGE_CHATLIST));
        } else if (id == ROW_CAT_CHATS) {
            presentFragment(new MaterialGramSettingsActivity(PAGE_CHATS));
        } else if (id == ROW_CAT_PRIVACY) {
            presentFragment(new MaterialGramSettingsActivity(PAGE_PRIVACY));
        } else if (id == ROW_LINK_SOURCE) {
            Browser.openUrl(getParentActivity(), "https://t.me/MaterialGramm");
        } else if (id == ROW_NAV_TOGGLE) {
            MaterialGramSettings.setBottomNavigationEnabled(!MaterialGramSettings.isBottomNavigationEnabled());
            adapter.notifyItemChanged(position);
            updateMainTabs();
        } else if (id == ROW_INPUT_TOGGLE) {
            MaterialGramSettings.setMaterialInputEnabled(!MaterialGramSettings.isMaterialInputEnabled());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_VOICE_TOGGLE) {
            MaterialGramSettings.setMaterialVoiceEnabled(!MaterialGramSettings.isMaterialVoiceEnabled());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_SEEK_DURATION) {
            MaterialGramSettings.cycleSeekSeconds();
            adapter.notifyItemChanged(position);
        } else if (id == ROW_AMOLED_TOGGLE) {
            MaterialGramSettings.setAmoled(!MaterialGramSettings.isAmoled());
            needsRestart(position);
        } else if (id == ROW_FULL_NUMBERS) {
            MaterialGramSettings.setFullNumbers(!MaterialGramSettings.isFullNumbers());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_SECONDS_TIME) {
            MaterialGramSettings.setSecondsTime(!MaterialGramSettings.isSecondsTime());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_NO_NOTIF_DELAY) {
            MaterialGramSettings.setNoNotificationDelay(!MaterialGramSettings.isNoNotificationDelay());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_NO_TAIL) {
            MaterialGramSettings.setNoTail(!MaterialGramSettings.isNoTail());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_HIDE_SHARE) {
            MaterialGramSettings.setHideShare(!MaterialGramSettings.isHideShare());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_HIDE_SENDAS) {
            MaterialGramSettings.setHideSendAs(!MaterialGramSettings.isHideSendAs());
            adapter.notifyItemChanged(position);
        } else if (id == ROW_HIDE_FAB) {
            MaterialGramSettings.setHideFloatingButton(!MaterialGramSettings.isHideFloatingButton());
            needsRestart(position);
        } else if (id == ROW_MINI_AVATARS) {
            MaterialGramSettings.setMiniAvatars(!MaterialGramSettings.isMiniAvatars());
            needsRestart(position);
        } else if (id == ROW_HIDE_STORIES) {
            MaterialGramSettings.setHideStories(!MaterialGramSettings.isHideStories());
            needsRestart(position);
        } else if (id == ROW_PRIVACY_TOGGLE) {
            MaterialGramSettings.setScreenshotModeEnabled(!MaterialGramSettings.isScreenshotModeEnabled());
            adapter.notifyItemChanged(position);
            NotificationCenter.getInstance(currentAccount).postNotificationName(
                    NotificationCenter.updateInterfaces,
                    MessagesController.UPDATE_MASK_NAME | MessagesController.UPDATE_MASK_PHONE);
        }
    }

    /** Updates the toggle at position and shows the restart banner at the top if it was not there yet. */
    private void needsRestart(int position) {
        final boolean had = rows.contains(ROW_RESTART);
        MaterialGramSettings.setRestartNeeded(true);
        updateRows();
        if (had) {
            adapter.notifyItemChanged(position);
        } else {
            adapter.notifyItemInserted(0);
            adapter.notifyItemChanged(position + 1);
        }
    }

    private void onColorSelected(int preset, View view) {
        MaterialGramSettings.setAppColor(preset);
        MaterialGramThemeColors.apply(preset, view);
    }

    private void onShapeSelected(int shape) {
        MaterialGramSettings.setAvatarShape(shape);
        NotificationCenter.getInstance(currentAccount).postNotificationName(
                NotificationCenter.updateInterfaces, MessagesController.UPDATE_MASK_AVATAR);
    }

    private void updateMainTabs() {
        final INavigationLayout layout = getParentLayout();
        if (layout == null) {
            return;
        }
        final MainTabsActivity mainTabs = layout.findFragment(MainTabsActivity.class);
        if (mainTabs != null) {
            mainTabs.updateMaterialGramNavigation();
        }
    }

    private class ListAdapter extends RecyclerListView.SelectionAdapter {
        private final Context context;

        private ListAdapter(Context context) {
            this.context = context;
        }

        @Override
        public int getItemCount() {
            return rows.size();
        }

        @Override
        public boolean isEnabled(RecyclerView.ViewHolder holder) {
            final int position = holder.getAdapterPosition();
            if (position < 0 || position >= rows.size()) {
                return false;
            }
            final int id = rows.get(position);
            return id == ROW_NAV_TOGGLE || id == ROW_INPUT_TOGGLE || id == ROW_VOICE_TOGGLE || id == ROW_PRIVACY_TOGGLE
                    || id == ROW_HIDE_FAB || id == ROW_HIDE_STORIES || id == ROW_MINI_AVATARS || id == ROW_HIDE_SENDAS || id == ROW_NO_TAIL || id == ROW_HIDE_SHARE || id == ROW_AMOLED_TOGGLE
                    || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY || id == ROW_CAT_MAIN || id == ROW_SEEK_DURATION || id == ROW_CAT_CHATLIST || id == ROW_CAT_APPEARANCE || id == ROW_CAT_CHATS || id == ROW_CAT_PRIVACY || id == ROW_LINK_SOURCE;
        }

        @NonNull
        @Override
        public RecyclerView.ViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
            View view;
            if (viewType == TYPE_HEADER) {
                view = new HeaderCell(context);
            } else if (viewType == TYPE_TOGGLE) {
                view = new MaterialGramCategoryCell(context);
            } else if (viewType == TYPE_RESTART) {
                final MaterialGramRestartCell cell = new MaterialGramRestartCell(context);
                cell.setListener(MaterialGramRestart::restart);
                view = cell;
            } else if (viewType == TYPE_SLIDER) {
                final MaterialGramSliderCell cell = new MaterialGramSliderCell(context);
                cell.setListener(value -> MaterialGramSettings.setStickerSize(value));
                view = cell;
            } else if (viewType == TYPE_HUB) {
                view = new MaterialGramHubHeaderCell(context);
            } else if (viewType == TYPE_CATEGORY) {
                view = new MaterialGramCategoryCell(context);
            } else if (viewType == TYPE_COLORS) {
                final MaterialGramColorPickerCell cell = new MaterialGramColorPickerCell(context);
                cell.setListener(MaterialGramSettingsActivity.this::onColorSelected);
                view = cell;
            } else if (viewType == TYPE_SHAPES) {
                final MaterialGramShapePickerCell cell = new MaterialGramShapePickerCell(context);
                cell.setListener(MaterialGramSettingsActivity.this::onShapeSelected);
                view = cell;
            } else {
                view = new TextInfoPrivacyCell(context);
            }
            view.setLayoutParams(new RecyclerView.LayoutParams(
                    RecyclerView.LayoutParams.MATCH_PARENT,
                    RecyclerView.LayoutParams.WRAP_CONTENT
            ));
            return new RecyclerListView.Holder(view);
        }

        private boolean isToggleRow(int id) {
            return id == ROW_NAV_TOGGLE || id == ROW_INPUT_TOGGLE || id == ROW_VOICE_TOGGLE || id == ROW_PRIVACY_TOGGLE
                    || id == ROW_HIDE_FAB || id == ROW_HIDE_STORIES || id == ROW_MINI_AVATARS || id == ROW_HIDE_SENDAS
                    || id == ROW_NO_TAIL || id == ROW_HIDE_SHARE || id == ROW_AMOLED_TOGGLE
                    || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY;
        }

        private void toggle(RecyclerView.ViewHolder holder, int position, int title, int subtitle, int icon, int shape, boolean checked) {
            final boolean divider = position + 1 < rows.size() && isToggleRow(rows.get(position + 1));
            ((MaterialGramCategoryCell) holder.itemView).setToggle(
                    LocaleController.getString(title), LocaleController.getString(subtitle), icon, shape, checked, divider);
        }

        private void header(RecyclerView.ViewHolder holder, int text) {
            ((HeaderCell) holder.itemView).setText(LocaleController.getString(text));
        }

        private void info(RecyclerView.ViewHolder holder, int text) {
            ((TextInfoPrivacyCell) holder.itemView).setText(LocaleController.getString(text));
        }

        @Override
        public void onBindViewHolder(@NonNull RecyclerView.ViewHolder holder, int position) {
            final int id = rows.get(position);
            switch (id) {
                case ROW_CATEGORIES_HEADER: header(holder, R.string.MaterialGramCategories); break;
                case ROW_LINKS_HEADER: header(holder, R.string.MaterialGramLinks); break;
                case ROW_NAV_HEADER: header(holder, R.string.MaterialGramNavigationHeader); break;
                case ROW_AVATAR_HEADER: header(holder, R.string.MaterialGramAvatarsHeader); break;
                case ROW_COLOR_HEADER: header(holder, R.string.MaterialGramColorHeader); break;
                case ROW_NAV_TOGGLE: toggle(holder, position, R.string.MaterialGramNavigationEnabled, R.string.MaterialGramNavSub, R.drawable.mg_icon_appearance, MaterialGramShapes.COOKIE, MaterialGramSettings.isBottomNavigationEnabled()); break;
                case ROW_INPUT_TOGGLE: toggle(holder, position, R.string.MaterialGramInputButtons, R.string.MaterialGramInputSub, R.drawable.mg_icon_chats, MaterialGramShapes.CLOVER, MaterialGramSettings.isMaterialInputEnabled()); break;
                case ROW_VOICE_TOGGLE: toggle(holder, position, R.string.MaterialGramVoiceStyle, R.string.MaterialGramVoiceSub, R.drawable.mg_icon_chats, MaterialGramShapes.SUN, MaterialGramSettings.isMaterialVoiceEnabled()); break;
                case ROW_PRIVACY_TOGGLE: toggle(holder, position, R.string.MaterialGramPrivacyToggle, R.string.MaterialGramPrivacySub, R.drawable.mg_icon_privacy, MaterialGramShapes.SUN, MaterialGramSettings.isScreenshotModeEnabled()); break;
                case ROW_HIDE_FAB: toggle(holder, position, R.string.MaterialGramHideFab, R.string.MaterialGramHideFabSub, R.drawable.mg_icon_chats, MaterialGramShapes.CLOVER, MaterialGramSettings.isHideFloatingButton()); break;
                case ROW_FULL_NUMBERS: toggle(holder, position, R.string.MaterialGramFullNumbers, R.string.MaterialGramFullNumbersSub, R.drawable.mg_icon_source, MaterialGramShapes.CLOVER, MaterialGramSettings.isFullNumbers()); break;
                case ROW_SECONDS_TIME: toggle(holder, position, R.string.MaterialGramSecondsTime, R.string.MaterialGramSecondsTimeSub, R.drawable.mg_icon_source, MaterialGramShapes.COOKIE, MaterialGramSettings.isSecondsTime()); break;
                case ROW_NO_NOTIF_DELAY: toggle(holder, position, R.string.MaterialGramNoNotifDelay, R.string.MaterialGramNoNotifDelaySub, R.drawable.mg_icon_source, MaterialGramShapes.SUN, MaterialGramSettings.isNoNotificationDelay()); break;
                case ROW_NO_TAIL: toggle(holder, position, R.string.MaterialGramNoTail, R.string.MaterialGramNoTailSub, R.drawable.mg_icon_chats, MaterialGramShapes.CLOVER, MaterialGramSettings.isNoTail()); break;
                case ROW_HIDE_SHARE: toggle(holder, position, R.string.MaterialGramHideShare, R.string.MaterialGramHideShareSub, R.drawable.mg_icon_chats, MaterialGramShapes.BURST, MaterialGramSettings.isHideShare()); break;
                case ROW_MAIN_INFO: info(holder, R.string.MaterialGramMainInfo); break;
                case ROW_CAT_MAIN:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatMain), null, R.drawable.mg_icon_source, MaterialGramShapes.CLOVER, true, true);
                    break;
                case ROW_HIDE_SENDAS: toggle(holder, position, R.string.MaterialGramHideSendAs, R.string.MaterialGramHideSendAsSub, R.drawable.mg_icon_chats, MaterialGramShapes.SUN, MaterialGramSettings.isHideSendAs()); break;
                case ROW_MINI_AVATARS: toggle(holder, position, R.string.MaterialGramMiniAvatars, R.string.MaterialGramMiniAvatarsSub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, MaterialGramSettings.isMiniAvatars()); break;
                case ROW_HIDE_STORIES: toggle(holder, position, R.string.MaterialGramHideStories, R.string.MaterialGramHideStoriesSub, R.drawable.mg_icon_main, MaterialGramShapes.COOKIE, MaterialGramSettings.isHideStories()); break;
                case ROW_CHATLIST_INFO: info(holder, R.string.MaterialGramChatListInfo); break;
                case ROW_CAT_CHATLIST:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatChatList), null, R.drawable.mg_icon_chats, MaterialGramShapes.BURST, true, true);
                    break;
                case ROW_NAV_INFO: info(holder, R.string.MaterialGramNavigationInfo); break;
                case ROW_AVATAR_INFO: info(holder, R.string.MaterialGramAvatarsInfo); break;
                case ROW_COLOR_INFO: info(holder, R.string.MaterialGramColorInfo); break;
                case ROW_AMOLED_TOGGLE: toggle(holder, position, R.string.MaterialGramAmoled, R.string.MaterialGramAmoledSub, R.drawable.mg_icon_appearance, MaterialGramShapes.BURST, MaterialGramSettings.isAmoled()); break;
                case ROW_AMOLED_INFO: info(holder, R.string.MaterialGramAmoledInfo); break;
                case ROW_STICKER_INFO: info(holder, R.string.MaterialGramStickerInfo); break;
                case ROW_SEEK_DURATION:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramSeekDuration),
                            MaterialGramSettings.getSeekSeconds() + " " + LocaleController.getString(R.string.MaterialGramSeekSec),
                            R.drawable.mg_icon_source, MaterialGramShapes.SUN, false, false);
                    break;
                case ROW_STICKER_SIZE:
                    ((MaterialGramSliderCell) holder.itemView).setValue(MaterialGramSettings.getStickerSize());
                    break;
                case ROW_INPUT_INFO: info(holder, R.string.MaterialGramInputInfo); break;
                case ROW_PRIVACY_INFO: info(holder, R.string.MaterialGramPrivacyInfo); break;
                case ROW_AVATAR_SHAPES:
                    ((MaterialGramShapePickerCell) holder.itemView).setSelected(MaterialGramSettings.getAvatarShape(), false);
                    break;
                case ROW_COLOR_PICKER:
                    ((MaterialGramColorPickerCell) holder.itemView).setSelected(MaterialGramSettings.getAppColor());
                    break;
                case ROW_CAT_APPEARANCE:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatAppearance), null, R.drawable.mg_icon_appearance, MaterialGramShapes.COOKIE, true, true);
                    break;
                case ROW_CAT_CHATS:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatChats), null, R.drawable.mg_icon_chats, MaterialGramShapes.CLOVER, true, true);
                    break;
                case ROW_CAT_PRIVACY:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatPrivacy), null, R.drawable.mg_icon_privacy, MaterialGramShapes.SUN, true, false);
                    break;
                case ROW_LINK_SOURCE:
                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramChannel), "@MaterialGramm", R.drawable.mg_icon_main, MaterialGramShapes.COOKIE, true, false);
                    break;
                default:
                    break;
            }
        }

        @Override
        public int getItemViewType(int position) {
            final int id = rows.get(position);
            switch (id) {
                case ROW_HUB: return TYPE_HUB;
                case ROW_RESTART: return TYPE_RESTART;
                case ROW_CATEGORIES_HEADER:
                case ROW_LINKS_HEADER:
                case ROW_NAV_HEADER:
                case ROW_AVATAR_HEADER:
                case ROW_COLOR_HEADER:
                    return TYPE_HEADER;
                case ROW_NAV_TOGGLE:
                case ROW_INPUT_TOGGLE:
                case ROW_VOICE_TOGGLE:
                case ROW_PRIVACY_TOGGLE:
                case ROW_HIDE_FAB:
                case ROW_HIDE_STORIES:
                case ROW_MINI_AVATARS:
                case ROW_HIDE_SENDAS:
                case ROW_NO_TAIL:
                case ROW_HIDE_SHARE:
                case ROW_AMOLED_TOGGLE:
                case ROW_FULL_NUMBERS:
                case ROW_SECONDS_TIME:
                case ROW_NO_NOTIF_DELAY:
                    return TYPE_TOGGLE;
                case ROW_AVATAR_SHAPES: return TYPE_SHAPES;
                case ROW_STICKER_SIZE: return TYPE_SLIDER;
                case ROW_COLOR_PICKER: return TYPE_COLORS;
                case ROW_SEEK_DURATION:
                case ROW_CAT_MAIN:
                case ROW_CAT_CHATLIST:
                case ROW_CAT_APPEARANCE:
                case ROW_CAT_CHATS:
                case ROW_CAT_PRIVACY:
                case ROW_LINK_SOURCE:
                    return TYPE_CATEGORY;
                default: return TYPE_INFO;
            }
        }
    }

    @Override
    protected RecyclerListView getListViewForSimpleGlass() {
        return listView;
    }

    @Override
    public boolean isSupportEdgeToEdge() {
        return true;
    }
}
""")

    controller_path = ui_root / "MainTabsActivityController.java"
    write_text(controller_path, """package org.telegram.ui;

public interface MainTabsActivityController {
    void setTabsVisible(boolean visible);
    void setTabsScrollCollapsed(boolean collapsed);
    void onTabsScroll(int dy);
}
""")

    settings_path = ui_root / "SettingsActivity.java"
    settings = read_text(settings_path)
    settings = replace_once(
        settings,
        "        items.add(UItem.asCustomShadow(topView, 200 - 12));\n",
        "        items.add(UItem.asCustomShadow(topView, 200 - 12));\n"
        "        items.add(SettingCell.Factory.of(28, IconBackgroundColors.PURPLE.top, IconBackgroundColors.PURPLE.bottom, R.drawable.mg_icon_main, getString(R.string.MaterialGramSettings), getString(R.string.MaterialGramSettingsInfo)));\n"
        "        items.add(UItem.asShadow(null));\n",
        "the top MaterialGram settings row"
    )
    settings = replace_once(
        settings,
        "            case 23: {\n",
        "            case 28: {\n                presentSettingFragment(new MaterialGramSettingsActivity());\n                break;\n            }\n            case 23: {\n",
        "the MaterialGram settings navigation action"
    )
    write_text(settings_path, settings)

    main_tabs_path = ui_root / "MainTabsActivity.java"
    main_tabs = read_text(main_tabs_path)
    main_tabs = replace_once(
        main_tabs,
        "    private static final int ANIMATOR_ID_TABS_VISIBLE = 0;\n"
        "    private final BoolAnimator animatorTabsVisible = new BoolAnimator(ANIMATOR_ID_TABS_VISIBLE,\n"
        "        this, CubicBezierInterpolator.EASE_OUT_QUINT, 380, true);\n",
        "    private static final int ANIMATOR_ID_TABS_VISIBLE = 0;\n"
        "    private static final int ANIMATOR_ID_TABS_SCROLL_COLLAPSED = 1;\n"
        "    private final BoolAnimator animatorTabsVisible = new BoolAnimator(ANIMATOR_ID_TABS_VISIBLE,\n"
        "        this, CubicBezierInterpolator.EASE_OUT_QUINT, 380, true);\n"
        "    private final BoolAnimator animatorTabsScrollCollapsed = new BoolAnimator(ANIMATOR_ID_TABS_SCROLL_COLLAPSED,\n"
        "        this, CubicBezierInterpolator.EASE_OUT_QUINT, 240, false);\n",
        "the separate scroll-collapse animator"
    )
    main_tabs = replace_once(
        main_tabs,
        "        if (id == ANIMATOR_ID_TABS_VISIBLE) {\n"
        "            checkUi_tabsPosition();\n"
        "            checkUi_fadeView();\n"
        "        }\n",
        "        if (id == ANIMATOR_ID_TABS_VISIBLE || id == ANIMATOR_ID_TABS_SCROLL_COLLAPSED) {\n"
        "            checkUi_tabsPosition();\n"
        "            checkUi_fadeView();\n"
        "        }\n",
        "the scroll-collapse animation callback"
    )
    main_tabs = replace_once(
        main_tabs,
        "import android.widget.FrameLayout;\n",
        "import android.widget.FrameLayout;\nimport android.widget.ImageView;\n",
        "the MainTabsActivity ImageView import"
    )
    main_tabs = replace_once(
        main_tabs,
        "    private View fadeView;\n",
        "    private View fadeView;\n"
        "    private View materialGramSearchButton;\n",
        "the MaterialGram search button field"
    )
    # Selecting a tab always re-expands the capsule.
    main_tabs = replace_once(
        main_tabs,
        "    public void selectTab(int position, boolean animated) {\n"
        "        for (int a = 0; a < tabs.length; a++) {\n",
        "    public void selectTab(int position, boolean animated) {\n"
        "        animatorTabsScrollCollapsed.setValue(false, animated);\n"
        "        applyMaterialGramCollapse(false, animated);\n"
        "        materialGramCollapsedState = false;\n"
        "        materialGramScrollAccum = 0f;\n"
        "        for (int a = 0; a < tabs.length; a++) {\n",
        "the tab selection recovery"
    )
    main_tabs = replace_once(
        main_tabs,
        "        showAccountChangeHint();\n",
        "        showAccountChangeHint();\n"
        "        updateMaterialGramNavigation();\n",
        "the MainTabsActivity resume refresh"
    )
    main_tabs = replace_once(
        main_tabs,
        "        tabsViewBackground.setRadius(dp(DialogsActivity.MAIN_TABS_HEIGHT / 2f));\n"
        "        tabsViewBackground.setPadding(dp(DialogsActivity.MAIN_TABS_MARGIN - 0.334f));\n"
        "        tabsView.setBackground(tabsViewBackground);\n",
        "        tabsViewBackground.setRadius(dp(DialogsActivity.MAIN_TABS_HEIGHT / 2f));\n"
        "        tabsViewBackground.setPadding(dp(DialogsActivity.MAIN_TABS_MARGIN - 0.334f));\n"
        "        tabsView.setBackground(tabsViewBackground);\n"
        "\n"
        "        FrameLayout searchButton = new FrameLayout(context);\n"
        "        materialGramSearchButton = searchButton;\n"
        "        searchButton.setContentDescription(getString(R.string.Search));\n"
        "        ImageView searchIcon = new ImageView(context);\n"
        "        searchIcon.setImageResource(R.drawable.outline_header_search);\n"
        "        searchIcon.setColorFilter(getThemedColor(Theme.key_glass_tabUnselected));\n"
        "        searchButton.addView(searchIcon, LayoutHelper.createFrame(24, 24, Gravity.CENTER));\n"
        "        BlurredBackgroundDrawable searchButtonBackground = iBlur3FactoryGlass.create(searchButton, BlurredBackgroundProviderImpl.mainTabs(resourceProvider));\n"
        "        searchButtonBackground.setRadius(dp(22));\n"
        "        searchButton.setBackground(searchButtonBackground);\n"
        "        searchButton.setOnClickListener(v -> {\n"
        "            if (dialogsActivity == null) {\n"
        "                prepareDialogsActivity(null);\n"
        "            }\n"
        "            selectTab(positionChats(), true);\n"
        "            viewPager.scrollToPosition(positionChats());\n"
        "            if (dialogsActivity != null) {\n"
        "                dialogsActivity.search(\"\", true);\n"
        "            }\n"
        "        });\n",
        "the MaterialGram search button construction"
    )
    main_tabs = replace_once(
        main_tabs,
        "        tabsViewWrapper.addView(tabsView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, DialogsActivity.MAIN_TABS_HEIGHT_WITH_MARGINS, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));\n"
        "        tabsViewWrapper.setClipToPadding(false);\n"
        "        contentView.addView(tabsViewWrapper, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.BOTTOM));\n",
        "        tabsViewWrapper.addView(tabsView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, DialogsActivity.MAIN_TABS_HEIGHT_WITH_MARGINS, Gravity.BOTTOM | Gravity.LEFT, 8, 0, 60, 0));\n"
        "        tabsViewWrapper.addView(searchButton, LayoutHelper.createFrame(44, 44, Gravity.RIGHT | Gravity.CENTER_VERTICAL, 0, 0, 8, 0));\n"
        "        tabsViewWrapper.setClipToPadding(false);\n"
        "        contentView.addView(tabsViewWrapper, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.BOTTOM));\n",
        "the MainTabsActivity capsule and search-button layout"
    )
    # The refresh + collapse helpers. The native capsule is never hidden here.
    main_tabs = replace_once(
        main_tabs,
        "    private class MainTabsActivityControllerImpl implements MainTabsActivityController {\n",
        "    /** Collapsed: only the selected tab stays in the capsule (expanded with its label). */\n"
        "    private void applyMaterialGramCollapse(boolean collapsed, boolean animated) {\n"
        "        if (tabsView == null || tabs == null || viewPager == null) {\n"
        "            return;\n"
        "        }\n"
        "        final boolean showCalls = callsTabShown;\n"
        "        final int selected = viewPager.getCurrentPosition();\n"
        "        for (int i = 0; i < tabs.length; i++) {\n"
        "            if (tabs[i] == null) {\n"
        "                continue;\n"
        "            }\n"
        "            final boolean exists = i == INDEX_NEWS ? newsTabShown : i == INDEX_CONTACTS ? !newsTabShown : i == INDEX_SETTINGS ? !showCalls : (i == INDEX_CALLS ? showCalls : true);\n"
        "            final boolean isSelected = indexToPosition(i) == selected;\n"
        "            tabsView.setViewVisible(tabs[i], exists && (!collapsed || isSelected), animated);\n"
        "        }\n"
        "    }\n"
        "\n"
        "    public void updateMaterialGramNavigation() {\n"
        "        final boolean enabled = MaterialGramSettings.isBottomNavigationEnabled();\n"
        "        final Runnable refresh = () -> {\n"
        "            if (tabsView == null || tabsViewWrapper == null) {\n"
        "                return;\n"
        "            }\n"
        "            animatorTabsScrollCollapsed.setValue(false, false);\n"
        "            applyMaterialGramCollapse(false, false);\n"
        "            materialGramCollapsedState = false;\n"
        "            materialGramScrollAccum = 0f;\n"
        "            if (materialGramSearchButton != null) {\n"
        "                materialGramSearchButton.setVisibility(enabled ? View.VISIBLE : View.GONE);\n"
        "            }\n"
        "            final ViewGroup.LayoutParams rawLp = tabsView.getLayoutParams();\n"
        "            if (rawLp instanceof FrameLayout.LayoutParams) {\n"
        "                final FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) rawLp;\n"
        "                lp.gravity = Gravity.BOTTOM | (enabled ? Gravity.LEFT : Gravity.CENTER_HORIZONTAL);\n"
        "                lp.leftMargin = enabled ? dp(8) : 0;\n"
        "                lp.rightMargin = enabled ? dp(60) : 0;\n"
        "                tabsView.setLayoutParams(lp);\n"
        "            }\n"
        "            if (dialogsActivity != null) {\n"
        "                dialogsActivity.resetMaterialGramTabsScrollVisibility();\n"
        "            }\n"
        "            checkUi_tabsPosition();\n"
        "            checkUi_fadeView();\n"
        "            tabsViewWrapper.requestLayout();\n"
        "        };\n"
        "        if (tabsViewWrapper != null && tabsViewWrapper.isAttachedToWindow()) {\n"
        "            tabsViewWrapper.post(refresh);\n"
        "        } else {\n"
        "            refresh.run();\n"
        "        }\n"
        "    }\n"
        "\n"
        "    private class MainTabsActivityControllerImpl implements MainTabsActivityController {\n",
        "the MaterialGram navigation refresh method"
    )
    main_tabs = replace_once(
        main_tabs,
        "    private class MainTabsActivityControllerImpl implements MainTabsActivityController {\n"
        "        @Override\n"
        "        public void setTabsVisible(boolean visible) {\n"
        "            animatorTabsVisible.setValue(visible, true);\n"
        "        }\n"
        "    }\n",
        "    private class MainTabsActivityControllerImpl implements MainTabsActivityController {\n"
        "        @Override\n"
        "        public void setTabsVisible(boolean visible) {\n"
        "            animatorTabsVisible.setValue(visible, true);\n"
        "        }\n"
        "\n"
        "        @Override\n"
        "        public void setTabsScrollCollapsed(boolean collapsed) {\n"
        "            if (MaterialGramSettings.isBottomNavigationEnabled()) {\n"
        "                animatorTabsScrollCollapsed.setValue(collapsed, true);\n"
        "                applyMaterialGramCollapse(collapsed, true);\n"
        "            }\n"
        "        }\n"
        "    }\n",
        "the independent scroll-collapse controller method"
    )
    main_tabs = replace_once(
        main_tabs,
        "        updateLayout();\n        checkUnreadCount(false);\n        return contentView;\n",
        "        updateLayout();\n        updateMaterialGramNavigation();\n        checkUnreadCount(false);\n        return contentView;\n",
        "initial MaterialGram navigation synchronization"
    )

    # ---- Capsule width animation + scroll collapse on every tab -------------
    main_tabs = replace_once(
        main_tabs,
        '''    private View materialGramSearchButton;
''',
        '''    private View materialGramSearchButton;
    private android.animation.ValueAnimator materialGramWidthAnimator;
    private boolean materialGramCollapsedState;
    private boolean materialGramLayoutCollapsed;
    private float materialGramScrollAccum;
    private long materialGramLastToggle;
    private Runnable materialGramPendingStep;
    private final java.util.Set<BaseFragment> materialGramScrollHooked =
        java.util.Collections.newSetFromMap(new java.util.WeakHashMap<BaseFragment, Boolean>());
''',
        "the MaterialGram width animator fields"
    )
    main_tabs = replace_once(
        main_tabs,
        '''            tabsView.setViewVisible(tabs[i], exists && (!collapsed || isSelected), animated);
        }
    }
''',
        '''            tabsView.setViewVisible(tabs[i], exists && (!collapsed || isSelected), animated);
        }
        animateMaterialGramCapsuleWidth(collapsed, animated);
    }

    /** Collapsed capsule hugs the selected tab; expanded goes back to the full native width. */
    private void animateMaterialGramCapsuleWidth(boolean collapsed, boolean animated) {
        if (tabsView == null || tabsViewWrapper == null) {
            return;
        }
        tabsView.setMaterialGramCollapsed(collapsed);
        if (true) {
            return;
        }
        final ViewGroup.LayoutParams raw = tabsView.getLayoutParams();
        if (!(raw instanceof FrameLayout.LayoutParams)) {
            return;
        }
        final FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) raw;
        final int available = tabsViewWrapper.getWidth() - tabsViewWrapper.getPaddingLeft()
            - tabsViewWrapper.getPaddingRight() - lp.leftMargin - lp.rightMargin;
        if (available <= 0) {
            return;
        }
        final int expandedWidth = Math.min(available, dp(328 + DialogsActivity.MAIN_TABS_MARGIN * 2));
        final int target = collapsed ? Math.min(expandedWidth, dp(116)) : expandedWidth;
        if (!collapsed && lp.width == ViewGroup.LayoutParams.MATCH_PARENT) {
            return;
        }
        if (collapsed && lp.width == target) {
            return;
        }
        if (materialGramWidthAnimator != null) {
            materialGramWidthAnimator.cancel();
            materialGramWidthAnimator = null;
        }
        if (!animated) {
            lp.width = collapsed ? target : ViewGroup.LayoutParams.MATCH_PARENT;
            tabsView.setLayoutParams(lp);
            return;
        }
        final int from = lp.width > 0 ? lp.width : (tabsView.getWidth() > 0 ? tabsView.getWidth() : expandedWidth);
        final android.animation.ValueAnimator animator = android.animation.ValueAnimator.ofInt(from, target);
        animator.setDuration(240);
        animator.setInterpolator(CubicBezierInterpolator.EASE_OUT_QUINT);
        animator.addUpdateListener(a -> {
            lp.width = (int) a.getAnimatedValue();
            tabsView.setLayoutParams(lp);
        });
        animator.addListener(new android.animation.AnimatorListenerAdapter() {
            @Override
            public void onAnimationEnd(Animator animation) {
                if (!collapsed) {
                    lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
                    tabsView.setLayoutParams(lp);
                }
                if (materialGramWidthAnimator == animator) {
                    materialGramWidthAnimator = null;
                }
            }
        });
        materialGramWidthAnimator = animator;
        animator.start();
    }

    /** Scroll filter: needs a real swipe in one direction, and never flips faster than every 350 ms. */
    private void materialGramOnScroll(int dy) {
        if (dy == 0 || !MaterialGramSettings.isBottomNavigationEnabled()) {
            return;
        }
        if ((dy > 0) != (materialGramScrollAccum > 0)) {
            materialGramScrollAccum = 0;
        }
        materialGramScrollAccum += dy;
        final boolean wantCollapsed = materialGramScrollAccum > 0;
        final float needed = wantCollapsed ? dp(36) : dp(20);
        if (Math.abs(materialGramScrollAccum) < needed || wantCollapsed == materialGramCollapsedState) {
            return;
        }
        final long now = android.os.SystemClock.uptimeMillis();
        if (now - materialGramLastToggle < 350) {
            return;
        }
        materialGramLastToggle = now;
        materialGramScrollAccum = 0;
        materialGramSetCollapsed(wantCollapsed);
    }

    private void materialGramSetCollapsed(boolean collapsed) {
        if (!MaterialGramSettings.isBottomNavigationEnabled()) {
            return;
        }
        materialGramCollapsedState = collapsed;
        animatorTabsScrollCollapsed.setValue(collapsed, true);
        applyMaterialGramCollapse(collapsed, true);
    }

    private androidx.recyclerview.widget.RecyclerView materialGramFindList(View view) {
        if (view instanceof androidx.recyclerview.widget.RecyclerView) {
            return (androidx.recyclerview.widget.RecyclerView) view;
        }
        if (view instanceof ViewGroup) {
            final ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                final androidx.recyclerview.widget.RecyclerView found = materialGramFindList(group.getChildAt(i));
                if (found != null) {
                    return found;
                }
            }
        }
        return null;
    }

    /** Contacts, Settings and Profile pages: collapse the capsule while their list scrolls down. */
    private void hookMaterialGramScroll() {
        for (int a = 0, N = fragmentsArr.size(); a < N; a++) {
            final BaseFragment fragment = fragmentsArr.valueAt(a).fragment;
            if (fragment == null || fragment instanceof DialogsActivity || fragment.fragmentView == null) {
                continue;
            }
            if (materialGramScrollHooked.contains(fragment)) {
                continue;
            }
            final androidx.recyclerview.widget.RecyclerView list = materialGramFindList(fragment.fragmentView);
            if (list == null) {
                continue;
            }
            materialGramScrollHooked.add(fragment);
            list.addOnScrollListener(new androidx.recyclerview.widget.RecyclerView.OnScrollListener() {
                @Override
                public void onScrolled(@NonNull androidx.recyclerview.widget.RecyclerView rv, int dx, int dy) {
                    if (!MaterialGramSettings.isBottomNavigationEnabled() || getCurrentVisibleFragment() != fragment) {
                        return;
                    }
                    if (!rv.canScrollVertically(-1)) {
                        materialGramSetCollapsed(false);
                    } else {
                        materialGramOnScroll(dy);
                    }
                }
            });
        }
    }
''',
        "the MaterialGram capsule width and scroll hook methods"
    )
    main_tabs = replace_once(
        main_tabs,
        '''                animatorTabsScrollCollapsed.setValue(collapsed, true);
                applyMaterialGramCollapse(collapsed, true);
            }
        }
    }
''',
        '''                materialGramSetCollapsed(collapsed);
            }
        }

        @Override
        public void onTabsScroll(int dy) {
            materialGramOnScroll(dy);
        }
    }
''',
        "the controller collapse delegation"
    )
    main_tabs = replace_once(
        main_tabs,
        '''                blur3_updateFragmentsGlass();
            }

            @Override
            protected void dispatchDraw''',
        '''                blur3_updateFragmentsGlass();
                hookMaterialGramScroll();
            }

            @Override
            protected void dispatchDraw''',
        "the MaterialGram scroll hook trigger"
    )

    # ---- Sequence tabs and capsule width so labels are never squeezed ------
    main_tabs = replace_once(
        main_tabs,
        '''    private void applyMaterialGramCollapse(boolean collapsed, boolean animated) {
        if (tabsView == null || tabs == null || viewPager == null) {
            return;
        }
''',
        '''    private void applyMaterialGramCollapse(boolean collapsed, boolean animated) {
        if (tabsView == null || tabs == null || viewPager == null) {
            return;
        }
        if (materialGramPendingStep != null) {
            tabsView.removeCallbacks(materialGramPendingStep);
            materialGramPendingStep = null;
        }
        if (!animated || (!collapsed && !materialGramLayoutCollapsed)) {
            materialGramLayoutCollapsed = collapsed;
            applyMaterialGramTabs(collapsed, animated);
            animateMaterialGramCapsuleWidth(collapsed, animated);
            return;
        }
        materialGramLayoutCollapsed = collapsed;
        if (collapsed) {
            // other tabs leave first, then the capsule shrinks around the selected one
            applyMaterialGramTabs(true, true);
            materialGramPendingStep = () -> {
                materialGramPendingStep = null;
                animateMaterialGramCapsuleWidth(true, true);
            };
        } else {
            // the capsule widens first, then the other tabs come back
            animateMaterialGramCapsuleWidth(false, true);
            materialGramPendingStep = () -> {
                materialGramPendingStep = null;
                applyMaterialGramTabs(false, true);
            };
        }
        tabsView.postDelayed(materialGramPendingStep, 0);
    }

    private void applyMaterialGramTabs(boolean collapsed, boolean animated) {
        if (tabsView == null || tabs == null || viewPager == null) {
            return;
        }
''',
        "the sequenced MaterialGram collapse"
    )
    main_tabs = replace_once(
        main_tabs,
        '''            tabsView.setViewVisible(tabs[i], exists && (!collapsed || isSelected), animated);
        }
        animateMaterialGramCapsuleWidth(collapsed, animated);
    }
''',
        '''            tabsView.setViewVisible(tabs[i], exists && (!collapsed || isSelected), animated);
        }
    }
''',
        "the tab visibility without width side effect"
    )
    write_text(main_tabs_path, main_tabs)

    dialogs_path = ui_root / "DialogsActivity.java"
    dialogs = read_text(dialogs_path)
    dialogs = replace_once(
        dialogs,
        "    public void onBecomeFullyVisible() {\n"
        "        super.onBecomeFullyVisible();\n",
        "    public void onBecomeFullyVisible() {\n"
        "        super.onBecomeFullyVisible();\n"
        "        if (mainTabsActivityController != null) {\n"
        "            mainTabsActivityController.setTabsScrollCollapsed(false);\n"
        "            checkUi_mainTabsVisible();\n"
        "        }\n",
        "the chat screen navigation restore"
    )
    dialogs = replace_once(
        dialogs,
        "    public void setMainTabsActivityController(MainTabsActivityController controller) {\n"
        "        mainTabsActivityController = controller;\n"
        "    }\n",
        "    public void setMainTabsActivityController(MainTabsActivityController controller) {\n"
        "        mainTabsActivityController = controller;\n"
        "    }\n"
        "\n"
        "    public void resetMaterialGramTabsScrollVisibility() {\n"
        "        if (mainTabsActivityController != null) {\n"
        "            mainTabsActivityController.setTabsScrollCollapsed(false);\n"
        "        }\n"
        "        checkUi_mainTabsVisible();\n"
        "    }\n",
        "the chat-list navigation visibility reset"
    )
    dialogs = replace_once(
        dialogs,
        "                    viewPage.dialogsItemAnimator.onListScroll(-dy);\n",
        "                    viewPage.dialogsItemAnimator.onListScroll(-dy);\n"
        "                    if (dy != 0 && mainTabsActivityController != null && viewPages != null && viewPages.length > 0 && recyclerView == viewPages[0].listView && (viewPage.dialogsType == DIALOGS_TYPE_DEFAULT || viewPage.dialogsType == 7 || viewPage.dialogsType == 8) && !searching) {\n"
        "                        mainTabsActivityController.onTabsScroll(dy);\n"
        "                    }\n",
        "the chat-list scroll direction handler"
    )
    write_text(dialogs_path, dialogs)

    strings_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    strings = read_text(strings_path)
    additions = [
        ('MaterialGramSettings', 'Настройки MataGram'),
        ('MaterialGramSettingsInfo', 'Дополнительные настройки интерфейса MataGram'),
        ('MaterialGramNavigationHeader', 'Нижняя панель навигации'),
        ('MaterialGramNavigationEnabled', 'Включить панель MataGram'),
        ('MaterialGramNavigationInfo', 'Капсула с кнопкой поиска. При прокрутке чатов вниз она сворачивается до одной вкладки, при прокрутке вверх раскрывается. Если выключить, остаётся обычная панель Telegram.'),
        ('MaterialGramAvatarsHeader', 'Аватарки и иконки'),
        ('MaterialGramAvatarShapeTitle', 'Аватарки чатов'),
        ('MaterialGramAvatarShapeInfo', 'форма аватарок, видно только у тебя'),
        ('MaterialGramAvatarsInfo', 'Форма применяется только на этом устройстве и не видна другим людям.'),
        ('MaterialGramInputHeader', 'Панель ввода'),
        ('MaterialGramInputButtons', 'Панель ввода Material You'),
        ('MaterialGramCatChatList', 'Список чатов'),
        ('MaterialGramNavSub', 'Плавающая капсула с кнопкой поиска'),
        ('MaterialGramInputSub', 'Поле, скрепка и микрофон отдельно'),
        ('MaterialGramVoiceSub', 'Фигура и волна при записи'),
        ('MaterialGramPrivacySub', 'Прячет номер и юзернейм на экране'),
        ('MaterialGramHideFab', 'Скрыть кнопку создания чата'),
        ('MaterialGramHideFabSub', 'Убирает круглую кнопку в списке чатов'),
        ('MaterialGramAmoled', 'AMOLED-тема'),
        ('MaterialGramAmoledSub', 'Чисто чёрный фон в тёмной теме'),
        ('MaterialGramJumpToStart', 'В начало'),
        ('MaterialGramStickerSize', 'Размер стикеров'),
        ('MaterialGramStickerSmall', 'Маленький'),
        ('MaterialGramStickerBig', 'Большой'),
        ('MaterialGramSeekDuration', 'Перемотка двойным нажатием'),
        ('MaterialGramSeekSec', 'сек.'),
        ('MaterialGramStickerInfo', 'Размер стикеров в чатах. Обычный размер Telegram: 10. Новое значение применится, когда откроешь чат заново. Анимированные эмодзи не меняются.'),
        ('MaterialGramAmoledInfo', 'Работает, когда включена тёмная тема: фон списков, настроек и панелей становится полностью чёрным, как на AMOLED-экране. Обои чата остаются прежними. Применится после перезапуска.'),
        ('MaterialGramCatMain', 'Основные'),
        ('MaterialGramFullNumbers', 'Полные числа'),
        ('MaterialGramFullNumbersSub', '1 234 вместо 1,2K'),
        ('MaterialGramSecondsTime', 'Время с секундами'),
        ('MaterialGramSecondsTimeSub', '12:34:56 вместо 12:34'),
        ('MaterialGramNoNotifDelay', 'Уведомления без задержки'),
        ('MaterialGramNoNotifDelaySub', 'Убирает паузу перед показом уведомлений'),
        ('MaterialGramMainInfo', 'Числа и время обновятся при следующем открытии экрана. Уведомления без задержки включаются сразу.'),
        ('MaterialGramNoTail', 'Сообщения без хвоста'),
        ('MaterialGramNoTailSub', 'Пузыри без выступа у отправителя'),
        ('MaterialGramHideShare', 'Скрыть кнопку «Поделиться»'),
        ('MaterialGramHideShareSub', 'Убирает боковую кнопку пересылки у постов'),
        ('MaterialGramHideSendAs', 'Скрыть кнопку «Отправить как…»'),
        ('MaterialGramHideSendAsSub', 'Меню выбора отправителя остаётся по долгому нажатию'),
        ('MaterialGramMiniAvatars', 'Мини-аватарки отправителей'),
        ('MaterialGramMiniAvatarsSub', 'Маленькая аватарка перед сообщением в группах'),
        ('MaterialGramHideStories', 'Скрыть истории'),
        ('MaterialGramHideStoriesSub', 'Убирает ряд историй над чатами'),
        ('MaterialGramChatListInfo', 'Эти настройки применяются после перезахода в приложение.'),
        ('MaterialGramRestartText', 'Чтобы изменения применились, перезайди в приложение.'),
        ('MaterialGramRestartButton', 'Перезайти'),
        ('MaterialGramCategories', 'Категории'),
        ('MaterialGramLinks', 'Ссылки'),
        ('MaterialGramCatAppearance', 'Внешний вид'),
        ('MaterialGramCatChats', 'Чаты'),
        ('MaterialGramCatPrivacy', 'Приватность'),
        ('MaterialGramChannel', 'Официальный канал'),
        ('MaterialGramPrivacyHeader', 'Приватность'),
        ('MaterialGramPrivacyToggle', 'Режим скриншотов'),
        ('MaterialGramPrivacyInfo', 'Скрывает номер телефона и юзернейм на экранах настроек и профиля. Скрыто только на экране: копирование и ссылки работают как раньше.'),
        ('MaterialGramColorHeader', 'Цвет приложения'),
        ('MaterialGramColorBlue', 'Синий'),
        ('MaterialGramColorGreen', 'Зелёный'),
        ('MaterialGramColorPink', 'Розовый'),
        ('MaterialGramColorInfo', 'Цвет применяется к светлой и тёмной теме сразу. Если у тебя своя тема, цвет может не поменяться.'),
        ('MaterialGramVoiceStyle', 'Голосовое Material You'),
        ('MaterialGramInputInfo', 'Панель: поле ввода, скрепка и микрофон становятся отдельными элементами (только в обычных чатах). Голосовое: вместо красной точки меняющаяся фигура, рядом живая волна звука; подсказка «влево для отмены» скрывается, жест остаётся.'),
        ('MaterialGramShapeCircle', 'Круг'),
        ('MaterialGramShapeRounded', 'Скруглённый'),
        ('MaterialGramShapeSquare', 'Квадрат'),
        ('MaterialGramShapeCookie', 'Печенье'),
        ('MaterialGramShapeClover', 'Клевер'),
        ('MaterialGramShapeBurst', 'Вспышка'),
        ('MaterialGramShapeSun', 'Солнце'),
        ('MaterialGramShapePentagon', 'Пятиугольник'),
        ('MaterialGramShapeHexagon', 'Шестиугольник'),
        ('MaterialGramShapeHeart', 'Сердце'),
    ]
    for name, value in additions:
        if f'name="{name}"' not in strings:
            entry = f'    <string name="{name}">{value}</string>\n'
            strings = replace_once(strings, "</resources>", entry + "</resources>", f"the {name} string resource")
    write_text(strings_path, strings)

    print("MaterialGram adaptive navigation and its settings screen were applied.")


def patch_materialgram_avatars() -> None:
    """Make every circular avatar follow the shape chosen in MaterialGram settings."""
    java_root = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"

    # Photo avatars: ImageReceiver draws them through a bitmap shader at two places.
    receiver_path = java_root / "messenger" / "ImageReceiver.java"
    receiver = read_text(receiver_path)
    old_round = "                                        canvas.drawRoundRect(roundRect, roundRadius[0], roundRadius[0], roundPaint);\n"
    count = receiver.count(old_round)
    if count != 2:
        fail(f"Could not safely patch ImageReceiver avatar drawing: expected two matches, found {count}.")
    receiver = receiver.replace(
        old_round,
        "                                        if (!org.telegram.ui.MaterialGramShapes.drawAvatarRoundRect(canvas, roundRect, roundRadius[0], roundPaint)) {\n"
        "                                            canvas.drawRoundRect(roundRect, roundRadius[0], roundRadius[0], roundPaint);\n"
        "                                        }\n"
    )
    write_text(receiver_path, receiver)

    # Letter / colour avatars without a photo.
    drawable_path = java_root / "ui" / "Components" / "AvatarDrawable.java"
    drawable = read_text(drawable_path)
    drawable = replace_once(
        drawable,
        "                canvas.drawCircle(size / 2.0f, size / 2.0f, size / 2.0f, backgroundPaint);\n",
        "                if (!org.telegram.ui.MaterialGramShapes.drawAvatarCircle(canvas, size, backgroundPaint)) {\n"
        "                    canvas.drawCircle(size / 2.0f, size / 2.0f, size / 2.0f, backgroundPaint);\n"
        "                }\n",
        "the AvatarDrawable circle background"
    )
    # ImageReceiver hands avatars a round radius, so the usual path is this one.
    # The pinned upstream formats this line slightly differently from other versions, so match it loosely.
    pattern = re.compile(r"canvas\.drawRoundRect\(\s*([^,;()]+?)\s*,\s*roundRadius\s*,\s*roundRadius\s*,\s*backgroundPaint\s*\)\s*;")
    def wrap_round(match):
        rect = match.group(1)
        return (
            "if (!org.telegram.ui.MaterialGramShapes.drawAvatarRoundRect(canvas, " + rect + ", roundRadius, backgroundPaint)) {\n"
            "                    canvas.drawRoundRect(" + rect + ", roundRadius, roundRadius, backgroundPaint);\n"
            "                }"
        )
    drawable, wrapped = pattern.subn(wrap_round, drawable)
    if wrapped == 0:
        print("WARNING: no rounded avatar background found in AvatarDrawable; letter avatars may keep a round shape.")
        for number, line in enumerate(drawable.splitlines(), 1):
            if "drawRoundRect" in line or "roundRadius" in line or "drawCircle" in line:
                print(f"  AvatarDrawable:{number}: {line.strip()}")
    else:
        print(f"MaterialGram: wrapped {wrapped} rounded AvatarDrawable background(s).")
    write_text(drawable_path, drawable)

    print("MaterialGram avatar shapes were applied.")


def patch_materialgram_input() -> None:
    """Material You shaped mic/send buttons in the chat input panel (optional, off by default)."""
    enter_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "Components" / "ChatActivityEnterView.java"
    enter = read_text(enter_path)
    enter = replace_once(
        enter,
        "canvas.drawRoundRect(backgroundRect, r, r, paint);",
        "if (!org.telegram.ui.MaterialGramInputStyle.drawActionButton(canvas, backgroundRect, paint)) {\n"
        "                        canvas.drawRoundRect(backgroundRect, r, r, paint);\n"
        "                    }",
        "the mic button background in ChatActivityEnterView"
    )
    enter = replace_once(
        enter,
        "canvas.drawRoundRect(backgroundRect, dp(RADIUS), dp(RADIUS), backgroundPaint);",
        "if (!org.telegram.ui.MaterialGramInputStyle.drawActionButton(canvas, backgroundRect, backgroundPaint)) {\n"
        "                    canvas.drawRoundRect(backgroundRect, dp(RADIUS), dp(RADIUS), backgroundPaint);\n"
        "                }",
        "the send button background in ChatActivityEnterView"
    )
    write_text(enter_path, enter)
    print("MaterialGram input panel style was applied.")


def patch_materialgram_split_input() -> None:
    """Split the one glass island of the chat input into field | attach | mic (plain chats only)."""
    java_root = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"

    # 1) The enter view tells the container when a split is allowed and how visible the attach button is.
    enter_path = java_root / "Components" / "ChatActivityEnterView.java"
    enter = read_text(enter_path)
    enter = replace_once(
        enter,
        "    public ImageView getAttachButton() {\n",
        "    /** MaterialGram: attach button visibility 0..1 when the island may be split; -1 when it must stay whole. */\n"
        "    public float materialGramAttachProgress() {\n"
        "        if (attachButton == null || attachButton.getVisibility() != View.VISIBLE) {\n"
        "            return -1f;\n"
        "        }\n"
        "        if (recordInterfaceState != 0 || editingMessageObject != null || !isChat) {\n"
        "            return -1f;\n"
        "        }\n"
        "        final View[] others = new View[]{botButton, notifyButton, scheduledButton, giftButton, suggestButton, senderSelectView, botCommandsMenuButton, doneButton};\n"
        "        for (View other : others) {\n"
        "            if (other != null && other.getVisibility() == View.VISIBLE) {\n"
        "                return -1f;\n"
        "            }\n"
        "        }\n"
        "        return Math.max(0f, Math.min(1f, attachButton.getAlpha()));\n"
        "    }\n"
        "\n"
        "    public ImageView getAttachButton() {\n",
        "the MaterialGram attach progress method"
    )
    write_text(enter_path, enter)

    # 2) The container draws two glass pieces instead of one.
    container_path = java_root / "Components" / "chat" / "ChatInputViewsContainer.java"
    container = read_text(container_path)
    container = replace_once(
        container,
        "import org.telegram.ui.Components.inset.WindowInsetsProvider;\n",
        "import org.telegram.ui.Components.inset.WindowInsetsProvider;\n"
        "import org.telegram.ui.MaterialGramSettings;\n",
        "the container MaterialGramSettings import"
    )
    container = replace_once(
        container,
        "    public void setUnderKeyboardBackgroundDrawable(BlurredBackgroundDrawable drawable) {\n",
        "    public interface SplitProvider {\n"
        "        float getAttachProgress();\n"
        "    }\n"
        "\n"
        "    private SplitProvider splitProvider;\n"
        "    private BlurredBackgroundDrawable splitAttachDrawable;\n"
        "    private boolean splitApplied;\n"
        "    private int inputBubbleAlpha = 255;\n"
        "    private final Rect tmpRect2 = new Rect();\n"
        "\n"
        "    public void setMaterialGramSplitProvider(SplitProvider provider) {\n"
        "        splitProvider = provider;\n"
        "        invalidate();\n"
        "    }\n"
        "\n"
        "    public void setSplitAttachDrawable(BlurredBackgroundDrawable drawable) {\n"
        "        splitAttachDrawable = drawable;\n"
        "        splitAttachDrawable.setPadding(dp(7));\n"
        "        splitAttachDrawable.setRadius(dp(16), dp(8), dp(8), dp(22));\n"
        "    }\n"
        "\n"
        "    private float materialGramSplitProgress() {\n"
        "        if (splitProvider == null || !MaterialGramSettings.isMaterialInputEnabled()) {\n"
        "            return -1f;\n"
        "        }\n"
        "        if (inputBubbleOffsetLeft != 0f || inputBubbleOffsetRight != 0f) {\n"
        "            return -1f;\n"
        "        }\n"
        "        return splitProvider.getAttachProgress();\n"
        "    }\n"
        "\n"
        "    public void setUnderKeyboardBackgroundDrawable(BlurredBackgroundDrawable drawable) {\n",
        "the container split fields"
    )
    container = replace_once(
        container,
        "        if (underKeyboardBackgroundDrawable != null) {\n"
        "            underKeyboardBackgroundDrawable.updateColors();\n"
        "        }\n"
        "        invalidate();\n",
        "        if (underKeyboardBackgroundDrawable != null) {\n"
        "            underKeyboardBackgroundDrawable.updateColors();\n"
        "        }\n"
        "        if (splitAttachDrawable != null) {\n"
        "            splitAttachDrawable.updateColors();\n"
        "        }\n"
        "        invalidate();\n",
        "the container split colors"
    )
    container = replace_once(
        container,
        "        inputBubbleBaseAlpha = alpha;\n",
        "        inputBubbleAlpha = alpha;\n"
        "        inputBubbleBaseAlpha = alpha;\n",
        "the container bubble alpha"
    )
    container = replace_once(
        container,
        "        blurredBackgroundDrawable.setBounds(tmpRect);\n"
        "        if (drawInputBackground)\n"
        "            blurredBackgroundDrawable.draw(canvas);\n",
        "        final float splitProgress = materialGramSplitProgress();\n"
        "        final boolean split = splitProgress >= 0f;\n"
        "        if (split != splitApplied) {\n"
        "            splitApplied = split;\n"
        "            blurredBackgroundDrawable.setRadius(dp(split ? 16 : INPUT_BUBBLE_RADIUS));\n"
        "        }\n"
        "        if (split) {\n"
        "            final int visibleBottom = tmpRect.bottom - dp(7);\n"
        "            final int visibleRight = tmpRect.right - dp(7);\n"
        "            if (splitAttachDrawable != null && splitProgress > 0.01f) {\n"
        "                tmpRect2.set(\n"
        "                    visibleRight - dp(86) - dp(7),\n"
        "                    visibleBottom - dp(42) - dp(7),\n"
        "                    visibleRight - dp(46) + dp(7),\n"
        "                    visibleBottom - dp(2) + dp(7)\n"
        "                );\n"
        "                splitAttachDrawable.setBounds(tmpRect2);\n"
        "                splitAttachDrawable.setAlpha(Math.round(inputBubbleAlpha * splitProgress));\n"
        "                if (drawInputBackground) {\n"
        "                    splitAttachDrawable.draw(canvas);\n"
        "                }\n"
        "            }\n"
        "            tmpRect.right -= Math.round(dp(46) + dp(44) * splitProgress);\n"
        "        }\n"
        "\n"
        "        blurredBackgroundDrawable.setBounds(tmpRect);\n"
        "        if (drawInputBackground)\n"
        "            blurredBackgroundDrawable.draw(canvas);\n",
        "the container split drawing"
    )
    write_text(container_path, container)

    # 3) ChatActivity creates the second glass piece and connects the enter view.
    chat_path = java_root / "ChatActivity.java"
    chat = read_text(chat_path)
    chat = replace_once(
        chat,
        "        chatInputViewsContainer.setUnderKeyboardBackgroundDrawable(\n"
        "            glassBackgroundDrawableFactoryFrosted.create(chatInputViewsContainer, blurredBackgroundColorProvider));\n",
        "        chatInputViewsContainer.setUnderKeyboardBackgroundDrawable(\n"
        "            glassBackgroundDrawableFactoryFrosted.create(chatInputViewsContainer, blurredBackgroundColorProvider));\n"
        "        chatInputViewsContainer.setSplitAttachDrawable(\n"
        "            glassBackgroundDrawableFactory.create(chatInputViewsContainer, blurredBackgroundColorProvider));\n",
        "the ChatActivity split attach glass"
    )
    chat = replace_once(
        chat,
        "        chatInputBubbleContainer.addView(chatActivityEnterView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.LEFT | Gravity.BOTTOM, 7, 0, 7, 0));\n",
        "        chatInputBubbleContainer.addView(chatActivityEnterView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, Gravity.LEFT | Gravity.BOTTOM, 7, 0, 7, 0));\n"
        "        chatInputViewsContainer.setMaterialGramSplitProvider(chatActivityEnterView::materialGramAttachProgress);\n",
        "the ChatActivity split provider"
    )
    write_text(chat_path, chat)
    print("MaterialGram split input panel was applied.")


def patch_materialgram_voice() -> None:
    """Material You look for the voice recording panel (optional, off by default)."""
    enter_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "Components" / "ChatActivityEnterView.java"
    enter = read_text(enter_path)

    # 1) A morphing blob instead of the blinking red dot.
    enter = replace_once(
        enter,
        "                b.draw(canvas);\n"
        "                return;\n"
        "            }\n",
        "                b.draw(canvas);\n"
        "                return;\n"
        "            }\n"
        "            if (!playing && org.telegram.ui.MaterialGramSettings.isMaterialVoiceEnabled()) {\n"
        "                redDotPaint.setColor(getThemedColor(Theme.key_featuredStickers_addButton));\n"
        "                redDotPaint.setAlpha(255);\n"
        "                org.telegram.ui.MaterialGramVoiceStyle.drawBlob(canvas, getMeasuredWidth() / 2f, getMeasuredHeight() / 2f, dp(11), redDotPaint);\n"
        "                if (!externalFrameClock) {\n"
        "                    invalidate();\n"
        "                }\n"
        "                return;\n"
        "            }\n",
        "the record dot blob"
    )

    # 2) Field for the waveform view.
    enter = replace_once(
        enter,
        "    private RLottieImageView recordDeleteImageView;\n",
        "    private RLottieImageView recordDeleteImageView;\n"
        "    private org.telegram.ui.MaterialGramWaveView materialGramWave;\n",
        "the MaterialGram wave field"
    )

    # 3) The waveform lives in the record panel next to the timer.
    enter = replace_once(
        enter,
        "        recordPanel.addView(recordTimeContainer, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.MATCH_PARENT, Gravity.CENTER_VERTICAL));\n",
        "        recordPanel.addView(recordTimeContainer, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.MATCH_PARENT, Gravity.CENTER_VERTICAL));\n"
        "        if (org.telegram.ui.MaterialGramSettings.isMaterialVoiceEnabled()) {\n"
        "            materialGramWave = new org.telegram.ui.MaterialGramWaveView(getContext());\n"
        "            materialGramWave.setCancelProvider(() -> slideText != null ? slideText.cancelToProgress : 0f);\n"
        "            recordPanel.addView(materialGramWave, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, 28, Gravity.CENTER_VERTICAL));\n"
        "        }\n",
        "the MaterialGram wave view"
    )

    # 4) Feed it with the amplitude Telegram already reports.
    enter = replace_once(
        enter,
        "                recordCircle.setAmplitude((Double) args[1]);\n",
        "                recordCircle.setAmplitude((Double) args[1]);\n"
        "                if (materialGramWave != null) {\n"
        "                    materialGramWave.pushAmplitude(((Double) args[1]).floatValue());\n"
        "                }\n",
        "the MaterialGram wave amplitude feed"
    )

    # 5) The long "slide to cancel" hint makes room for the waveform; the gesture itself is unchanged.
    enter = replace_once(
        enter,
        "            if (cancelToProgress != 1) {\n"
        "                int slideDelta =",
        "            if (cancelToProgress != 1 && !org.telegram.ui.MaterialGramSettings.isMaterialVoiceEnabled()) {\n"
        "                int slideDelta =",
        "the slide to cancel hint"
    )
    write_text(enter_path, enter)
    print("MaterialGram voice recording style was applied.")


def patch_materialgram_privacy() -> None:
    """Screenshot mode: mask the phone number and username on the settings and profile screens."""
    ui = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"

    settings_path = ui / "SettingsActivity.java"
    settings = read_text(settings_path)
    settings = replace_once(
        settings,
        'sb.append(PhoneFormat.getInstance().format("+" + user.phone));',
        'sb.append(org.telegram.ui.MaterialGramPrivacy.phone(PhoneFormat.getInstance().format("+" + user.phone)));',
        "the SettingsActivity phone"
    )
    settings = replace_once(
        settings,
        "subtitleView.setText(sb);",
        "subtitleView.setText(org.telegram.ui.MaterialGramSettings.isScreenshotModeEnabled() ? (CharSequence) \"\" : (CharSequence) sb);",
        "the SettingsActivity subtitle"
    )
    settings = replace_once(
        settings,
        'sb.append(" • @").append(username);',
        'sb.append(" • @").append(org.telegram.ui.MaterialGramPrivacy.username(username));',
        "the SettingsActivity username"
    )
    write_text(settings_path, settings)

    profile_path = ui / "ProfileActivity.java"
    profile = read_text(profile_path)
    for old, new, desc in (
        ('text = PhoneFormat.getInstance().format("+" + vcardPhone);',
         'text = org.telegram.ui.MaterialGramPrivacy.phone(PhoneFormat.getInstance().format("+" + vcardPhone));',
         "the ProfileActivity vcard phone"),
        ('text = PhoneFormat.getInstance().format("+" + user.phone);',
         'text = org.telegram.ui.MaterialGramPrivacy.phone(PhoneFormat.getInstance().format("+" + user.phone));',
         "the ProfileActivity phone row"),
        ('value = PhoneFormat.getInstance().format("+" + user.phone);',
         'value = org.telegram.ui.MaterialGramPrivacy.phone(PhoneFormat.getInstance().format("+" + user.phone));',
         "the ProfileActivity phone value"),
        ('new SpannableString("@" + usernameRaw)',
         'new SpannableString("@" + org.telegram.ui.MaterialGramPrivacy.username(usernameRaw))',
         "the ProfileActivity extra usernames"),
    ):
        profile = replace_once(profile, old, new, desc)
    profile, count = re.subn(
        r'(?m)^(\s+)text = "@" \+ username;$',
        r'\1text = "@" + org.telegram.ui.MaterialGramPrivacy.username(username);',
        profile
    )
    if count < 2:
        fail(f"Could not safely patch the ProfileActivity username rows: found {count}.")
    own = "userId == org.telegram.messenger.UserConfig.getInstance(currentAccount).getClientUserId()"
    for method in ("phone", "username"):
        call = f"org.telegram.ui.MaterialGramPrivacy.{method}("
        profile = profile.replace(call, f"{call}{own}, ")
    write_text(profile_path, profile)
    print(f"MaterialGram screenshot mode was applied ({count} username rows).")


def patch_materialgram_tabs_layout() -> None:
    """The capsule wraps the selected tab by itself when collapsed, using the layout's own animation."""
    layout_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "MainTabsLayout.java"
    layout = read_text(layout_path)
    layout = replace_once(
        layout,
        "    private int maxWidthPx;\n",
        "    private int maxWidthPx;\n"
        "    private boolean materialGramCollapsed;\n"
        "\n"
        "    /** Collapsed: no minimum width, so a lone tab keeps its natural size instead of stretching. */\n"
        "    public void setMaterialGramCollapsed(boolean collapsed) {\n"
        "        if (materialGramCollapsed != collapsed) {\n"
        "            materialGramCollapsed = collapsed;\n"
        "            requestLayout();\n"
        "        }\n"
        "    }\n",
        "the MaterialGram collapsed flag"
    )
    layout = replace_once(
        layout,
        "        } else if (totalWidth < minTotalWidthForTabs) {",
        "        } else if (!materialGramCollapsed && totalWidth < minTotalWidthForTabs) {",
        "the minimum tabs width"
    )
    # The capsule width glides to its new size instead of snapping (collapse on scroll, calls tab, etc.).
    layout = replace_once(
        layout,
        "    private boolean materialGramCollapsed;\n",
        "    private boolean materialGramCollapsed;\n"
        "    private float materialGramWidth = -1f;\n"
        "    private int materialGramTargetWidth = -1;\n"
        "    private android.animation.ValueAnimator materialGramWidthAnimator;\n"
        "\n"
        "    private int materialGramAnimatedWidth(int target) {\n"
        "        if (materialGramWidth < 0f || !isAttachedToWindow()) {\n"
        "            materialGramWidth = target;\n"
        "            materialGramTargetWidth = target;\n"
        "            return target;\n"
        "        }\n"
        "        if (target != materialGramTargetWidth) {\n"
        "            materialGramTargetWidth = target;\n"
        "            if (materialGramWidthAnimator != null) {\n"
        "                materialGramWidthAnimator.cancel();\n"
        "            }\n"
        "            final android.animation.ValueAnimator animator = android.animation.ValueAnimator.ofFloat(materialGramWidth, target);\n"
        "            animator.setDuration(300);\n"
        "            animator.setInterpolator(org.telegram.ui.Components.CubicBezierInterpolator.EASE_OUT_QUINT);\n"
        "            animator.addUpdateListener(a -> {\n"
        "                materialGramWidth = (float) a.getAnimatedValue();\n"
        "                requestLayout();\n"
        "            });\n"
        "            materialGramWidthAnimator = animator;\n"
        "            animator.start();\n"
        "        }\n"
        "        return Math.round(materialGramWidth);\n"
        "    }\n",
        "the MaterialGram animated width"
    )
    layout = replace_once(
        layout,
        "        setMeasuredDimension(l + getPaddingLeft() + getPaddingRight(), height);",
        "        setMeasuredDimension(materialGramAnimatedWidth(l + getPaddingLeft() + getPaddingRight()), height);",
        "the tabs measured width"
    )
    write_text(layout_path, layout)
    print("MaterialGram tabs layout was patched.")


def patch_materialgram_chatlist() -> None:
    """Chat list options: hide the compose button and the stories row."""
    dialogs_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "DialogsActivity.java"
    dialogs = read_text(dialogs_path)
    dialogs = replace_once(
        dialogs,
        "        final boolean isVisible = !(onlySelect && initialDialogsType != 10",
        "        final boolean isVisible = !org.telegram.ui.MaterialGramSettings.isHideFloatingButton() && !(onlySelect && initialDialogsType != 10",
        "the floating button visibility"
    )
    dialogs = replace_once(
        dialogs,
        "        boolean onlySelfStories = !isArchive() && getStoriesController().hasOnlySelfStories();\n"
        "        boolean newVisibility;\n"
        "        if (communityId != 0) {\n",
        "        boolean onlySelfStories = !org.telegram.ui.MaterialGramSettings.isHideStories() && !isArchive() && getStoriesController().hasOnlySelfStories();\n"
        "        boolean newVisibility;\n"
        "        if (communityId != 0 || org.telegram.ui.MaterialGramSettings.isHideStories()) {\n",
        "the stories row visibility"
    )
    write_text(dialogs_path, dialogs)
    print("MaterialGram chat list options were applied.")


def patch_materialgram_chat_options() -> None:
    """Chat options: hide the "send as" button next to the input field."""
    enter_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "Components" / "ChatActivityEnterView.java"
    enter = read_text(enter_path)
    enter = replace_once(
        enter,
        "    public void updateSendAsButton(boolean forceHide, boolean animated) {\n"
        "        if (delegate == null) {\n"
        "            return;\n"
        "        }\n",
        "    public void updateSendAsButton(boolean forceHide, boolean animated) {\n"
        "        if (delegate == null) {\n"
        "            return;\n"
        "        }\n"
        "        forceHide = forceHide || org.telegram.ui.MaterialGramSettings.isHideSendAs();\n",
        "the send as button visibility"
    )
    write_text(enter_path, enter)
    print("MaterialGram chat options were applied.")


def patch_materialgram_main_options() -> None:
    """Numbers, time with seconds, notification delay, bubble tails, share button."""
    base = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"

    locale_path = base / "messenger" / "LocaleController.java"
    locale = read_text(locale_path)
    locale = replace_once(
        locale,
        "    public static String formatShortNumber(int number, int[] rounded) {\n"
        "        StringBuilder K = new StringBuilder();\n",
        "    public static String formatShortNumber(int number, int[] rounded) {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isFullNumbers()) {\n"
        "            if (rounded != null) {\n"
        "                rounded[0] = number;\n"
        "            }\n"
        "            return formatNumber(number, ',');\n"
        "        }\n"
        "        StringBuilder K = new StringBuilder();\n",
        "the short number format"
    )
    locale = replace_once(
        locale,
        "    public FastDateFormat getFormatterDay() {\n"
        "        if (formatterDay == null) {\n",
        "    public FastDateFormat getFormatterDay() {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isSecondsTime()) {\n"
        "            return getFormatterDayWithSeconds();\n"
        "        }\n"
        "        if (formatterDay == null) {\n",
        "the day time format"
    )
    write_text(locale_path, locale)

    notif_path = base / "messenger" / "NotificationsController.java"
    notif = read_text(notif_path)
    notif = replace_once(
        notif,
        "notificationsQueue.postRunnable(notificationDelayRunnable, (onlineReason ? 3 * 1000 : 1000));",
        "notificationsQueue.postRunnable(notificationDelayRunnable, org.telegram.ui.MaterialGramSettings.isNoNotificationDelay() ? 0 : (onlineReason ? 3 * 1000 : 1000));",
        "the notification delay"
    )
    write_text(notif_path, notif)

    cell_path = base / "ui" / "Cells" / "ChatMessageCell.java"
    cell = read_text(cell_path)
    cell = replace_once(
        cell,
        "    public void drawBackground(Canvas canvas, int left, int top, int right, int bottom, boolean pinnedTop, boolean pinnedBottom, boolean selected, int keyboardHeight) {\n",
        "    public void drawBackground(Canvas canvas, int left, int top, int right, int bottom, boolean pinnedTop, boolean pinnedBottom, boolean selected, int keyboardHeight) {\n"
        "        pinnedBottom = pinnedBottom || org.telegram.ui.MaterialGramSettings.isNoTail();\n",
        "the message bubble tail"
    )
    cell = replace_once(
        cell,
        "    protected boolean checkNeedDrawShareButton(MessageObject messageObject) {\n",
        "    protected boolean checkNeedDrawShareButton(MessageObject messageObject) {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isHideShare()) {\n"
        "            return false;\n"
        "        }\n",
        "the share button"
    )
    write_text(cell_path, cell)
    print("MaterialGram main options were applied.")


def patch_materialgram_mini_avatars() -> None:
    """Chat list: a small avatar of the last message's sender before the text in group chats."""
    cell_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "Cells" / "DialogCell.java"
    cell = read_text(cell_path)
    cell = replace_once(
        cell,
        "    private int messageTop;\n",
        "    private ImageReceiver mgMiniAvatar;\n"
        "    private AvatarDrawable mgMiniAvatarDrawable;\n"
        "    private long mgMiniAvatarId;\n"
        "\n"
        "    private boolean mgMiniAvatarActive() {\n"
        "        if (!org.telegram.ui.MaterialGramSettings.isMiniAvatars() || message == null || chat == null) {\n"
        "            return false;\n"
        "        }\n"
        "        if (message.isOutOwner() || isForumCell()) {\n"
        "            return false;\n"
        "        }\n"
        "        if (ChatObject.isChannel(chat) && !chat.megagroup) {\n"
        "            return false;\n"
        "        }\n"
        "        return message.getFromChatId() > 0;\n"
        "    }\n"
        "\n"
        "    private int mgMiniShift() {\n"
        "        return mgMiniAvatarActive() ? dp(22) : 0;\n"
        "    }\n"
        "\n"
        "    private void mgDrawMiniAvatar(Canvas canvas, float top) {\n"
        "        if (!mgMiniAvatarActive()) {\n"
        "            return;\n"
        "        }\n"
        "        if (mgMiniAvatar == null) {\n"
        "            mgMiniAvatar = new ImageReceiver(this);\n"
        "            mgMiniAvatar.setRoundRadius(dp(9));\n"
        "            mgMiniAvatarDrawable = new AvatarDrawable();\n"
        "            if (isAttachedToWindow()) {\n"
        "                mgMiniAvatar.onAttachedToWindow();\n"
        "            }\n"
        "        }\n"
        "        final long fromId = message.getFromChatId();\n"
        "        if (mgMiniAvatarId != fromId) {\n"
        "            final TLRPC.User user = MessagesController.getInstance(currentAccount).getUser(fromId);\n"
        "            if (user == null) {\n"
        "                return;\n"
        "            }\n"
        "            mgMiniAvatarId = fromId;\n"
        "            mgMiniAvatarDrawable.setInfo(currentAccount, user);\n"
        "            mgMiniAvatar.setForUserOrChat(user, mgMiniAvatarDrawable);\n"
        "        }\n"
        "        mgMiniAvatar.setImageCoords(messageLeft, top + dp(1), dp(18), dp(18));\n"
        "        mgMiniAvatar.draw(canvas);\n"
        "    }\n"
        "\n"
        "    private int messageTop;\n",
        "the DialogCell mini avatar helpers"
    )
    cell = replace_once(
        cell,
        "    protected void onDetachedFromWindow() {\n"
        "        super.onDetachedFromWindow();\n"
        "        isSliding = false;\n",
        "    protected void onDetachedFromWindow() {\n"
        "        super.onDetachedFromWindow();\n"
        "        if (mgMiniAvatar != null) {\n"
        "            mgMiniAvatar.onDetachedFromWindow();\n"
        "        }\n"
        "        isSliding = false;\n",
        "the DialogCell detach"
    )
    cell = replace_once(
        cell,
        "    protected void onAttachedToWindow() {\n"
        "        super.onAttachedToWindow();\n"
        "        avatarImage.onAttachedToWindow();\n",
        "    protected void onAttachedToWindow() {\n"
        "        super.onAttachedToWindow();\n"
        "        if (mgMiniAvatar != null) {\n"
        "            mgMiniAvatar.onAttachedToWindow();\n"
        "        }\n"
        "        avatarImage.onAttachedToWindow();\n",
        "the DialogCell attach"
    )
    cell = replace_once(
        cell,
        "        messageWidth = Math.max(dp(12), messageWidth);\n"
        "        buttonTop = dp(useForceThreeLines",
        "        messageWidth = Math.max(dp(12), messageWidth - mgMiniShift());\n"
        "        buttonTop = dp(useForceThreeLines",
        "the DialogCell message width"
    )
    cell = replace_once(
        cell,
        "                if (updateHelper.typingProgres != 1f) {\n"
        "                    canvas.save();\n"
        "                    canvas.translate(messageLeft, top);\n",
        "                if (updateHelper.typingProgres != 1f) {\n"
        "                    mgDrawMiniAvatar(canvas, top);\n"
        "                    canvas.save();\n"
        "                    canvas.translate(messageLeft + mgMiniShift(), top);\n",
        "the DialogCell message drawing"
    )
    write_text(cell_path, cell)
    print("MaterialGram mini avatars were applied.")


def patch_materialgram_badges() -> None:
    """Load the public badge list and draw a tappable developer hammer after sender names."""
    base = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = base / "ui"
    drawable_dir = UPSTREAM / "TMessagesProj" / "src" / "main" / "res" / "drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)
    write_text(drawable_dir / "ic_badge_dev.xml", """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="M13.84,12.93 L16.53,10.24 L12.99,6.70 L9.24,4.37 L8.46,5.15 L9.60,8.68 Z M9.74,8.82 L3.30,15.26 L3.03,15.71 L3.00,16.25 L3.21,16.78 L3.62,17.19 L4.15,17.40 L4.69,17.37 L5.14,17.10 L11.58,10.66 Z" />
    <path
        android:fillColor="@android:color/transparent"
        android:strokeColor="#FFFFFFFF"
        android:strokeWidth="1.5"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M15.4,15.6 L13.2,17.9 L15.4,20.2 M19.6,15.6 L21.8,17.9 L19.6,20.2 M18.2,15.2 L16.8,20.6" />
</vector>
""")
    write_text(ui / "MaterialGramBadges.java", """package org.telegram.ui;

import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.graphics.Typeface;
import android.view.MotionEvent;
import android.view.View;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.telegram.messenger.ApplicationLoader;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.ref.WeakReference;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.util.WeakHashMap;

import static org.telegram.messenger.AndroidUtilities.dp;

/** Public MaterialGram badge list with a six-hour local cache. */
public final class MaterialGramBadges {
    private static final String PREFS = "materialgram_badges";
    private static final String CLOUDFLARE_URL = "https://materialgram-badges.arturuseinov67.workers.dev/badges.json";
    private static final String GITHUB_URL = "https://raw.githubusercontent.com/v0idty/materialgram-badges/main/badges.json";
    private static final long CACHE_MS = 6L * 60L * 60L * 1000L;
    private static final long RETRY_MS = 10L * 60L * 1000L;
    private static final Object LOCK = new Object();
    private static final Paint BADGE_PAINT = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static volatile Set<Long> developers = Collections.emptySet();
    private static volatile Set<Long> supporters = Collections.emptySet();
    private static volatile boolean cacheLoaded;
    private static volatile boolean loading;
    private static volatile long lastSuccess;
    private static volatile long lastAttempt;
    private static volatile WeakReference<View> lastCell;
    private static Drawable hammerDrawable;
    private static final WeakHashMap<View, BadgeTouchState> TOUCH_STATES = new WeakHashMap<>();

    private static final class BadgeTouchState {
        final RectF bounds = new RectF();
        boolean pressed;
    }

    private MaterialGramBadges() {
    }

    private static Set<Long> parseIds(JSONArray values) throws JSONException {
        Set<Long> result = new HashSet<>();
        for (int i = 0; i < values.length(); i++) {
            try {
                long id = Long.parseLong(String.valueOf(values.get(i)));
                if (id > 0) {
                    result.add(id);
                }
            } catch (NumberFormatException ignored) {
            }
        }
        return Collections.unmodifiableSet(result);
    }

    private static Set<Long> readCachedIds(SharedPreferences preferences, String key) {
        Set<String> stored = preferences.getStringSet(key, Collections.<String>emptySet());
        Set<Long> result = new HashSet<>();
        for (String value : stored) {
            try {
                long id = Long.parseLong(value);
                if (id > 0) {
                    result.add(id);
                }
            } catch (NumberFormatException ignored) {
            }
        }
        return Collections.unmodifiableSet(result);
    }

    private static Set<String> toStrings(Set<Long> ids) {
        Set<String> result = new HashSet<>();
        for (Long id : ids) {
            result.add(String.valueOf(id));
        }
        return result;
    }

    private static void loadCache(Context context) {
        if (cacheLoaded) {
            return;
        }
        synchronized (LOCK) {
            if (cacheLoaded) {
                return;
            }
            SharedPreferences preferences = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            developers = readCachedIds(preferences, "dev");
            supporters = readCachedIds(preferences, "supporter");
            lastSuccess = preferences.getLong("updated", 0L);
            cacheLoaded = true;
        }
    }

    private static JSONObject download(String address) throws Exception {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(address).openConnection();
            connection.setConnectTimeout(5000);
            connection.setReadTimeout(5000);
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("User-Agent", "MaterialGram");
            int status = connection.getResponseCode();
            if (status < 200 || status >= 300) {
                throw new java.io.IOException("HTTP " + status);
            }
            StringBuilder body = new StringBuilder();
            try (InputStream input = connection.getInputStream();
                 BufferedReader reader = new BufferedReader(new InputStreamReader(input, StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    body.append(line);
                    if (body.length() > 65536) {
                        throw new java.io.IOException("Badge list is too large");
                    }
                }
            }
            return new JSONObject(body.toString());
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private static void refresh(Context context) {
        long now = System.currentTimeMillis();
        if (now - lastSuccess < CACHE_MS || now - lastAttempt < RETRY_MS) {
            return;
        }
        synchronized (LOCK) {
            now = System.currentTimeMillis();
            if (loading || now - lastSuccess < CACHE_MS || now - lastAttempt < RETRY_MS) {
                return;
            }
            loading = true;
            lastAttempt = now;
        }
        new Thread(() -> {
            boolean updated = false;
            try {
                JSONObject data;
                try {
                    data = download(CLOUDFLARE_URL);
                } catch (Exception cloudflareError) {
                    data = download(GITHUB_URL);
                }
                Set<Long> newDevelopers = parseIds(data.getJSONArray("dev"));
                Set<Long> newSupporters = parseIds(data.getJSONArray("supporter"));
                developers = newDevelopers;
                supporters = newSupporters;
                Context appContext = ApplicationLoader.applicationContext;
                if (appContext != null) {
                    appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                        .putStringSet("dev", toStrings(newDevelopers))
                        .putStringSet("supporter", toStrings(newSupporters))
                        .putLong("updated", System.currentTimeMillis())
                        .apply();
                }
                lastSuccess = System.currentTimeMillis();
                updated = true;
            } catch (Exception ignored) {
                // Keep the last known list if both public endpoints are unavailable.
            } finally {
                loading = false;
                WeakReference<View> reference = lastCell;
                View view = reference == null ? null : reference.get();
                if (updated && view != null) {
                    view.postInvalidate();
                }
            }
        }, "MaterialGramBadges").start();
    }

    public static void draw(Canvas canvas, long userId, float x, float centerY, float alpha, View cell, float originX, float originY) {
        if (canvas == null || userId <= 0 || cell == null) {
            return;
        }
        Context context = ApplicationLoader.applicationContext;
        if (context == null) {
            return;
        }
        lastCell = new WeakReference<>(cell);
        loadCache(context);
        refresh(context);

        BadgeTouchState touchState;
        synchronized (TOUCH_STATES) {
            touchState = TOUCH_STATES.get(cell);
            if (touchState == null) {
                touchState = new BadgeTouchState();
                TOUCH_STATES.put(cell, touchState);
            }
            if (developers.contains(userId)) {
                float size = dp(16);
                touchState.bounds.set(
                    originX + x - dp(6),
                    originY + centerY - dp(16),
                    originX + x + size + dp(6),
                    originY + centerY + dp(16)
                );
            } else {
                touchState.bounds.setEmpty();
                touchState.pressed = false;
            }
        }

        float size = dp(16);
        float gap = dp(3);
        if (developers.contains(userId)) {
            drawHammer(canvas, x, centerY, size, alpha);
            x += size + gap;
        }
        if (supporters.contains(userId)) {
            drawMark(canvas, x, centerY, dp(15), alpha, 0xFF8A63D2, "★");
        }
    }

    private static Drawable getHammerDrawable(Context context) {
        if (hammerDrawable == null) {
            Drawable drawable = context.getDrawable(org.telegram.messenger.R.drawable.ic_badge_dev);
            if (drawable != null) {
                hammerDrawable = drawable.mutate();
            }
        }
        return hammerDrawable;
    }

    private static void drawHammer(Canvas canvas, float x, float centerY, float size, float alpha) {
        Drawable drawable = getHammerDrawable(ApplicationLoader.applicationContext);
        if (drawable == null) {
            return;
        }
        int left = Math.round(x);
        int top = Math.round(centerY - size / 2f);
        drawable.setAlpha(Math.round(255 * alpha));
        drawable.setBounds(left, top, left + Math.round(size), top + Math.round(size));
        drawable.draw(canvas);
        drawable.setAlpha(255);
    }

    public static boolean checkTouch(View cell, MotionEvent event, float x, float y) {
        if (cell == null || event == null) {
            return false;
        }
        BadgeTouchState state;
        synchronized (TOUCH_STATES) {
            state = TOUCH_STATES.get(cell);
            if (event.getActionMasked() == MotionEvent.ACTION_DOWN) {
                if (state == null || !state.bounds.contains(x, y)) {
                    return false;
                }
                state.pressed = true;
                return true;
            }
            if (state == null || !state.pressed) {
                return false;
            }
            if (event.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                state.pressed = false;
                return true;
            }
            if (event.getActionMasked() == MotionEvent.ACTION_UP) {
                boolean clicked = state.bounds.contains(x, y);
                state.pressed = false;
                if (clicked) {
                    new AlertDialog.Builder(cell.getContext())
                        .setTitle("Молоток разработчика")
                        .setMessage("Этот значок показывает, что пользователь участвует в разработке MataGram.")
                        .setPositiveButton("Понятно", null)
                        .show();
                }
                return true;
            }
            return true;
        }
    }

    private static void drawMark(Canvas canvas, float x, float centerY, float width, float alpha, int color, String label) {
        float height = dp(13);
        float radius = dp(4);
        BADGE_PAINT.setStyle(Paint.Style.FILL);
        BADGE_PAINT.setColor(color);
        BADGE_PAINT.setAlpha(Math.round(Color.alpha(color) * alpha));
        canvas.drawRoundRect(new RectF(x, centerY - height / 2f, x + width, centerY + height / 2f), radius, radius, BADGE_PAINT);

        BADGE_PAINT.setColor(Color.WHITE);
        BADGE_PAINT.setAlpha(Math.round(255 * alpha));
        BADGE_PAINT.setTextAlign(Paint.Align.CENTER);
        BADGE_PAINT.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));
        BADGE_PAINT.setTextSize(dp(8));
        float baseline = centerY - (BADGE_PAINT.ascent() + BADGE_PAINT.descent()) / 2f;
        canvas.drawText(label, x + width / 2f, baseline, BADGE_PAINT);
    }
}

""")

    cell_path = ui / "Cells" / "ChatMessageCell.java"
    cell = read_text(cell_path)
    cell = replace_once(
        cell,
        "            nameLayout.draw(canvas);\n"
        "            Theme.chat_namePaint.setAlpha(oldAlpha);\n",
        "            nameLayout.draw(canvas);\n"
        "            org.telegram.ui.MaterialGramBadges.draw(canvas, currentMessageObject.getFromChatId(), nameLayoutWidth + dp(4), nameLayout.getHeight() / 2f, nameAlpha, this, nx, ny);\n"
        "            Theme.chat_namePaint.setAlpha(oldAlpha);\n",
        "the group sender name badge"
    )
    cell = replace_once(
        cell,
        "        if (!result) {\n"
        "            result = checkNameMotionEvent(event);\n"
        "        }\n"
        "        if (!result) {\n"
        "            result = checkNameStatusMotionEvent(event);\n",
        "        if (!result) {\n"
        "            result = org.telegram.ui.MaterialGramBadges.checkTouch(this, event, getEventX(event), getEventY(event));\n"
        "        }\n"
        "        if (!result) {\n"
        "            result = checkNameMotionEvent(event);\n"
        "        }\n"
        "        if (!result) {\n"
        "            result = checkNameStatusMotionEvent(event);\n",
        "the clickable developer badge"
    )
    write_text(cell_path, cell)


def patch_materialgram_ghost() -> None:
    """Ghost update: hidden online, no read receipts, no typing, kept deleted messages, approximate last seen.

    * Ghost mode: the pinned client never sends "online" to Telegram (and sends
      "offline" once when the mode is switched on while the app is open).
    * Kept deleted messages: when Telegram says a message was deleted, the local copy
      (text, media files) stays and gets a "deleted" mark. Only local data is kept.
    * Approximate online: if a user hides the last seen time, the status line gets
      the last moment this client noticed activity of that user.
    """
    base = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = base / "ui"

    # ---- settings getters -------------------------------------------------
    settings_path = ui / "MaterialGramSettings.java"
    settings = read_text(settings_path)
    settings = replace_once(
        settings,
        "    private MaterialGramSettings() {\n    }\n",
        "    private MaterialGramSettings() {\n    }\n"
        "\n"
        "    /** Never tell Telegram that we are online. Off by default. */\n"
        "    public static boolean isGhostMode() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"ghost_mode\", false);\n"
        "    }\n"
        "\n"
        "    public static void setGhostMode(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"ghost_mode\", value).apply();\n"
        "        }\n"
        "    }\n"
        "\n"
        "    /** Keep messages that were deleted by the other side (local copy only). Off by default. */\n"
        "    public static boolean isSaveDeleted() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"save_deleted\", false);\n"
        "    }\n"
        "\n"
        "    public static void setSaveDeleted(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"save_deleted\", value).apply();\n"
        "        }\n"
        "    }\n"
        "\n"
        "    /** Show when this client last noticed a user whose last seen time is hidden. Off by default. */\n"
        "    public static boolean isApproxOnline() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"approx_online\", false);\n"
        "    }\n"
        "\n"
        "    public static void setApproxOnline(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"approx_online\", value).apply();\n"
        "        }\n"
        "    }\n"
        "\n"
        "    /** Do not tell the other side that we read the chat. Off by default. */\n"
        "    public static boolean isGhostNoRead() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"ghost_no_read\", false);\n"
        "    }\n"
        "\n"
        "    public static void setGhostNoRead(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"ghost_no_read\", value).apply();\n"
        "        }\n"
        "    }\n"
        "\n"
        "    /** Do not send typing, recording and other chat actions. Off by default. */\n"
        "    public static boolean isGhostNoTyping() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"ghost_no_typing\", false);\n"
        "    }\n"
        "\n"
        "    public static void setGhostNoTyping(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"ghost_no_typing\", value).apply();\n"
        "        }\n"
        "    }\n",
        "the MaterialGramSettings constructor"
    )
    write_text(settings_path, settings)

    # ---- helper class -----------------------------------------------------
    write_text(ui / "MaterialGramGhost.java", """package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.text.TextUtils;

import org.telegram.SQLite.SQLiteCursor;
import org.telegram.SQLite.SQLiteDatabase;
import org.telegram.SQLite.SQLitePreparedStatement;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.MessagesStorage;
import org.telegram.messenger.R;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.Date;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Ghost update helpers owned by the MaterialGram fork. Everything here is local to this device. */
public final class MaterialGramGhost {
    private static final String CREATE_TABLE = "CREATE TABLE IF NOT EXISTS mg_deleted(uid INTEGER, mid INTEGER, PRIMARY KEY(uid, mid))";
    private static final HashMap<Integer, Set<String>> deleted = new HashMap<>();
    private static final Set<Integer> started = Collections.synchronizedSet(new HashSet<Integer>());
    private static final HashMap<String, Long> lastWrite = new HashMap<>();

    private MaterialGramGhost() {
    }

    private static String keyOf(long dialogId, int mid) {
        return dialogId + ":" + mid;
    }

    private static Set<String> setFor(int account) {
        synchronized (deleted) {
            Set<String> set = deleted.get(account);
            if (set == null) {
                set = Collections.synchronizedSet(new HashSet<String>());
                deleted.put(account, set);
            }
            return set;
        }
    }

    /** Loads the kept-deleted marks of an account once (called from the periodic timer, cheap afterwards). */
    public static void ensureLoaded(int account) {
        if (!MaterialGramSettings.isSaveDeleted() || !started.add(account)) {
            return;
        }
        final MessagesStorage storage = MessagesStorage.getInstance(account);
        storage.getStorageQueue().postRunnable(() -> {
            final Set<String> loaded = Collections.synchronizedSet(new HashSet<String>());
            try {
                final SQLiteDatabase db = storage.getDatabase();
                db.executeFast(CREATE_TABLE).stepThis().dispose();
                final SQLiteCursor cursor = db.queryFinalized("SELECT uid, mid FROM mg_deleted");
                while (cursor.next()) {
                    loaded.add(keyOf(cursor.longValue(0), cursor.intValue(1)));
                }
                cursor.dispose();
            } catch (Throwable ignore) {
            }
            synchronized (deleted) {
                final Set<String> old = deleted.get(account);
                if (old != null) {
                    loaded.addAll(old);
                }
                deleted.put(account, loaded);
            }
        });
    }

    public static boolean isDeleted(int account, long dialogId, int mid) {
        final Set<String> set;
        synchronized (deleted) {
            set = deleted.get(account);
        }
        return set != null && set.contains(keyOf(dialogId, mid));
    }

    /**
     * Instead of deleting the messages from the local database, only remembers that the other side
     * deleted them. Must run on the storage queue. key == 0 means ids of the common message box.
     */
    public static void keepDeleted(int account, long key, ArrayList<Integer> mids) {
        if (mids == null || mids.isEmpty()) {
            return;
        }
        try {
            final SQLiteDatabase db = MessagesStorage.getInstance(account).getDatabase();
            db.executeFast(CREATE_TABLE).stepThis().dispose();
            final String ids = TextUtils.join(",", mids);
            final String sql = key != 0
                    ? String.format(Locale.US, "SELECT uid, mid FROM messages_v2 WHERE mid IN(%s) AND uid = %d", ids, key)
                    : String.format(Locale.US, "SELECT uid, mid FROM messages_v2 WHERE mid IN(%s) AND is_channel = 0", ids);
            final ArrayList<long[]> found = new ArrayList<>();
            final SQLiteCursor cursor = db.queryFinalized(sql);
            while (cursor.next()) {
                found.add(new long[]{cursor.longValue(0), cursor.intValue(1)});
            }
            cursor.dispose();
            if (found.isEmpty()) {
                return;
            }
            final Set<String> set = setFor(account);
            final SQLitePreparedStatement state = db.executeFast("REPLACE INTO mg_deleted VALUES(?, ?)");
            for (long[] row : found) {
                state.requery();
                state.bindLong(1, row[0]);
                state.bindInteger(2, (int) row[1]);
                state.step();
                set.add(keyOf(row[0], (int) row[1]));
            }
            state.dispose();
        } catch (Throwable ignore) {
        }
    }

    private static SharedPreferences seenPrefs() {
        final Context context = ApplicationLoader.applicationContext;
        return context == null ? null : context.getSharedPreferences("materialgram_seen", Context.MODE_PRIVATE);
    }

    /** Remembers when this client noticed activity of a user. expires is the raw status value. */
    public static void onUserStatus(int account, long userId, int expires) {
        if (!MaterialGramSettings.isApproxOnline() || expires == 0) {
            return;
        }
        final long now = System.currentTimeMillis();
        final long seen = expires > now / 1000 || expires < 0 ? now : expires * 1000L;
        final String key = account + "_" + userId;
        synchronized (lastWrite) {
            final Long last = lastWrite.get(key);
            if (last != null && Math.abs(seen - last) < 30000) {
                return;
            }
            lastWrite.put(key, seen);
        }
        final SharedPreferences p = seenPrefs();
        if (p != null) {
            p.edit().putLong(key, seen).apply();
        }
    }

    /** Adds the last noticed time to a vague status line ("recently", "within a week"...). */
    public static String approx(int account, long userId, String base) {
        if (!MaterialGramSettings.isApproxOnline()) {
            return base;
        }
        final SharedPreferences p = seenPrefs();
        if (p == null) {
            return base;
        }
        final long seen = p.getLong(account + "_" + userId, 0);
        if (seen <= 0) {
            return base;
        }
        final Calendar now = Calendar.getInstance();
        final Calendar then = Calendar.getInstance();
        then.setTimeInMillis(seen);
        final boolean today = now.get(Calendar.YEAR) == then.get(Calendar.YEAR) && now.get(Calendar.DAY_OF_YEAR) == then.get(Calendar.DAY_OF_YEAR);
        final String time = new SimpleDateFormat(today ? "HH:mm" : "d MMM, HH:mm", Locale.getDefault()).format(new Date(seen));
        return base + " \\u00b7 " + LocaleController.formatString(R.string.MaterialGramSeenApprox, time);
    }
}
""")

    # ---- settings screen rows (privacy page) ------------------------------
    screen_path = ui / "MaterialGramSettingsActivity.java"
    screen = read_text(screen_path)
    screen = replace_once(
        screen,
        "    private static final int ROW_PRIVACY_INFO = 31;\n",
        "    private static final int ROW_PRIVACY_INFO = 31;\n"
        "    private static final int ROW_GHOST_MODE = 80;\n"
        "    private static final int ROW_SAVE_DELETED = 81;\n"
        "    private static final int ROW_APPROX_ONLINE = 82;\n"
        "    private static final int ROW_GHOST_INFO = 83;\n"
        "    private static final int ROW_CAT_GHOST = 84;\n"
        "    private static final int ROW_GHOST_NO_READ = 85;\n"
        "    private static final int ROW_GHOST_NO_TYPING = 86;\n",
        "the ghost row ids"
    )
    screen = replace_once(
        screen,
        "    public static final int PAGE_MAIN = 5;\n",
        "    public static final int PAGE_MAIN = 5;\n    public static final int PAGE_GHOST = 6;\n",
        "the ghost page id"
    )
    screen = replace_once(
        screen,
        "        } else if (page == PAGE_MAIN) {\n            rows.add(ROW_FULL_NUMBERS);\n",
        "        } else if (page == PAGE_GHOST) {\n"
        "            rows.add(ROW_GHOST_MODE);\n"
        "            rows.add(ROW_GHOST_NO_READ);\n"
        "            rows.add(ROW_GHOST_NO_TYPING);\n"
        "            rows.add(ROW_SAVE_DELETED);\n"
        "            rows.add(ROW_APPROX_ONLINE);\n"
        "            rows.add(ROW_GHOST_INFO);\n"
        "        } else if (page == PAGE_MAIN) {\n            rows.add(ROW_FULL_NUMBERS);\n",
        "the ghost page rows"
    )
    screen = replace_once(
        screen,
        "            rows.add(ROW_CAT_PRIVACY);\n            rows.add(ROW_LINKS_HEADER);\n",
        "            rows.add(ROW_CAT_PRIVACY);\n            rows.add(ROW_CAT_GHOST);\n            rows.add(ROW_LINKS_HEADER);\n",
        "the hub ghost category"
    )
    screen = replace_once(
        screen,
        "        } else if (page == PAGE_MAIN) {\n            return LocaleController.getString(R.string.MaterialGramCatMain);\n",
        "        } else if (page == PAGE_GHOST) {\n            return LocaleController.getString(R.string.MaterialGramCatGhost);\n"
        "        } else if (page == PAGE_MAIN) {\n            return LocaleController.getString(R.string.MaterialGramCatMain);\n",
        "the ghost page title"
    )
    screen = replace_once(
        screen,
        "        } else if (id == ROW_CAT_PRIVACY) {\n            presentFragment(new MaterialGramSettingsActivity(PAGE_PRIVACY));\n",
        "        } else if (id == ROW_CAT_PRIVACY) {\n            presentFragment(new MaterialGramSettingsActivity(PAGE_PRIVACY));\n"
        "        } else if (id == ROW_CAT_GHOST) {\n            presentFragment(new MaterialGramSettingsActivity(PAGE_GHOST));\n",
        "the ghost category click"
    )
    screen = replace_once(
        screen,
        "                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatPrivacy), null, R.drawable.mg_icon_privacy, MaterialGramShapes.SUN, true, false);\n                    break;\n",
        "                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatPrivacy), null, R.drawable.mg_icon_privacy, MaterialGramShapes.SUN, true, true);\n                    break;\n"
        "                case ROW_CAT_GHOST:\n"
        "                    ((MaterialGramCategoryCell) holder.itemView).set(LocaleController.getString(R.string.MaterialGramCatGhost), null, R.drawable.mg_icon_privacy, MaterialGramShapes.HEART, true, false);\n                    break;\n",
        "the ghost category binding"
    )
    screen = replace_once(
        screen,
        "                case ROW_CAT_PRIVACY:\n                case ROW_LINK_SOURCE:\n                    return TYPE_CATEGORY;\n",
        "                case ROW_CAT_PRIVACY:\n                case ROW_CAT_GHOST:\n                case ROW_LINK_SOURCE:\n                    return TYPE_CATEGORY;\n",
        "the ghost category view type"
    )
    screen = replace_once(
        screen,
        "        } else if (id == ROW_NO_TAIL) {\n            MaterialGramSettings.setNoTail(!MaterialGramSettings.isNoTail());\n",
        "        } else if (id == ROW_GHOST_MODE) {\n"
        "            MaterialGramSettings.setGhostMode(!MaterialGramSettings.isGhostMode());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_SAVE_DELETED) {\n"
        "            MaterialGramSettings.setSaveDeleted(!MaterialGramSettings.isSaveDeleted());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_APPROX_ONLINE) {\n"
        "            MaterialGramSettings.setApproxOnline(!MaterialGramSettings.isApproxOnline());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_GHOST_NO_READ) {\n"
        "            MaterialGramSettings.setGhostNoRead(!MaterialGramSettings.isGhostNoRead());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_GHOST_NO_TYPING) {\n"
        "            MaterialGramSettings.setGhostNoTyping(!MaterialGramSettings.isGhostNoTyping());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_NO_TAIL) {\n            MaterialGramSettings.setNoTail(!MaterialGramSettings.isNoTail());\n",
        "the ghost toggle clicks"
    )
    screen = replace_once(
        screen,
        "|| id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY || id == ROW_CAT_MAIN",
        "|| id == ROW_GHOST_MODE || id == ROW_SAVE_DELETED || id == ROW_APPROX_ONLINE || id == ROW_GHOST_NO_READ || id == ROW_GHOST_NO_TYPING || id == ROW_CAT_GHOST\n"
        "                    || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY || id == ROW_CAT_MAIN",
        "the enabled rows"
    )
    screen = replace_once(
        screen,
        "                    || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY;\n",
        "                    || id == ROW_GHOST_MODE || id == ROW_SAVE_DELETED || id == ROW_APPROX_ONLINE || id == ROW_GHOST_NO_READ || id == ROW_GHOST_NO_TYPING\n"
        "                    || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY;\n",
        "the toggle rows"
    )
    screen = replace_once(
        screen,
        "                case ROW_NO_TAIL: toggle(holder, position, R.string.MaterialGramNoTail,",
        "                case ROW_GHOST_MODE: toggle(holder, position, R.string.MaterialGramGhostMode, R.string.MaterialGramGhostModeSub, R.drawable.mg_icon_privacy, MaterialGramShapes.HEART, MaterialGramSettings.isGhostMode()); break;\n"
        "                case ROW_SAVE_DELETED: toggle(holder, position, R.string.MaterialGramSaveDeleted, R.string.MaterialGramSaveDeletedSub, R.drawable.mg_icon_chats, MaterialGramShapes.BURST, MaterialGramSettings.isSaveDeleted()); break;\n"
        "                case ROW_APPROX_ONLINE: toggle(holder, position, R.string.MaterialGramApproxOnline, R.string.MaterialGramApproxOnlineSub, R.drawable.mg_icon_source, MaterialGramShapes.SUN, MaterialGramSettings.isApproxOnline()); break;\n"
        "                case ROW_GHOST_NO_READ: toggle(holder, position, R.string.MaterialGramGhostNoRead, R.string.MaterialGramGhostNoReadSub, R.drawable.mg_icon_chats, MaterialGramShapes.PENTAGON, MaterialGramSettings.isGhostNoRead()); break;\n"
        "                case ROW_GHOST_NO_TYPING: toggle(holder, position, R.string.MaterialGramGhostNoTyping, R.string.MaterialGramGhostNoTypingSub, R.drawable.mg_icon_chats, MaterialGramShapes.HEXAGON, MaterialGramSettings.isGhostNoTyping()); break;\n"
        "                case ROW_GHOST_INFO: info(holder, R.string.MaterialGramGhostInfo); break;\n"
        "                case ROW_NO_TAIL: toggle(holder, position, R.string.MaterialGramNoTail,",
        "the ghost row binding"
    )
    screen = replace_once(
        screen,
        "                case ROW_NO_NOTIF_DELAY:\n                    return TYPE_TOGGLE;\n",
        "                case ROW_NO_NOTIF_DELAY:\n"
        "                case ROW_GHOST_MODE:\n"
        "                case ROW_SAVE_DELETED:\n"
        "                case ROW_APPROX_ONLINE:\n"
        "                case ROW_GHOST_NO_READ:\n"
        "                case ROW_GHOST_NO_TYPING:\n"
        "                    return TYPE_TOGGLE;\n",
        "the ghost row view types"
    )
    write_text(screen_path, screen)

    # ---- strings ----------------------------------------------------------
    strings_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    strings = read_text(strings_path)
    for name, value in [
        ('MaterialGramGhostMode', 'Режим призрака'),
        ('MaterialGramGhostModeSub', 'Не показывать, что ты в сети'),
        ('MaterialGramSaveDeleted', 'Сохранять удалённые'),
        ('MaterialGramSaveDeletedSub', 'Сообщения и медиа, удалённые собеседником, остаются у тебя с пометкой'),
        ('MaterialGramApproxOnline', 'Примерный онлайн'),
        ('MaterialGramApproxOnlineSub', 'Если время захода скрыто, показывать, когда человека последний раз замечали'),
        ('MaterialGramCatGhost', 'Призрак'),
        ('MaterialGramGhostNoRead', 'Не читать'),
        ('MaterialGramGhostNoReadSub', 'Собеседник не увидит, что ты прочитал сообщения'),
        ('MaterialGramGhostNoTyping', 'Не печатать'),
        ('MaterialGramGhostNoTypingSub', 'Не отправлять «печатает…», «записывает голосовое» и похожие статусы'),
        ('MaterialGramGhostInfo', 'У «Не читать» на сервере чат остаётся непрочитанным, поэтому после перезапуска счётчик может вернуться. Удалённые сообщения хранятся лишь на этом устройстве. Примерный онлайн это не настоящее время захода, а момент, когда приложение заметило активность человека.'),
        ('MaterialGramDeletedMark', 'удалено'),
        ('MaterialGramSeenApprox', 'замечен ~%1$s'),
    ]:
        if f'name="{name}"' not in strings:
            entry = f'    <string name="{name}">{value}</string>\n'
            strings = replace_once(strings, "</resources>", entry + "</resources>", f"the {name} string resource")
    write_text(strings_path, strings)

    # ---- ghost mode: never send "online" ---------------------------------
    controller_path = base / "messenger" / "MessagesController.java"
    controller = read_text(controller_path)
    controller = replace_once(
        controller,
        "if (!ignoreSetOnline && getConnectionsManager().getPauseTime() == 0 && ApplicationLoader.isScreenOn && !ApplicationLoader.mainInterfacePausedStageQueue) {",
        "if (!ignoreSetOnline && !org.telegram.ui.MaterialGramSettings.isGhostMode() && getConnectionsManager().getPauseTime() == 0 && ApplicationLoader.isScreenOn && !ApplicationLoader.mainInterfacePausedStageQueue) {",
        "the online status sending"
    )
    controller = replace_once(
        controller,
        "    public boolean sendTyping(long dialogId, long threadMsgId, int action, String emojicon, int classGuid) {\n",
        "    public boolean sendTyping(long dialogId, long threadMsgId, int action, String emojicon, int classGuid) {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isGhostNoTyping()) {\n"
        "            return false;\n"
        "        }\n",
        "the typing status sending"
    )
    controller = replace_once(
        controller,
        "    private void completeReadTask(ReadTask task) {\n",
        "    private void completeReadTask(ReadTask task) {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isGhostNoRead()) {\n"
        "            return;\n"
        "        }\n",
        "the read receipt sending"
    )
    controller = replace_once(
        controller,
        "    public void updateTimerProc() {\n        long currentTime = System.currentTimeMillis();\n",
        "    public void updateTimerProc() {\n        long currentTime = System.currentTimeMillis();\n"
        "        org.telegram.ui.MaterialGramGhost.ensureLoaded(currentAccount);\n",
        "the periodic timer"
    )

    # ---- kept deleted messages -------------------------------------------
    controller = replace_once(
        controller,
        "                getMessagesStorage().getStorageQueue().postRunnable(() -> {\n"
        "                    ArrayList<Long> dialogIds = getMessagesStorage().markMessagesAsDeleted(key, arrayList, false, true, 0, 0);\n"
        "                    getMessagesStorage().updateDialogsWithDeletedMessages(key, -key, arrayList, dialogIds);\n"
        "                });\n",
        "                getMessagesStorage().getStorageQueue().postRunnable(() -> {\n"
        "                    if (org.telegram.ui.MaterialGramSettings.isSaveDeleted()) {\n"
        "                        org.telegram.ui.MaterialGramGhost.keepDeleted(currentAccount, key, arrayList);\n"
        "                        return;\n"
        "                    }\n"
        "                    ArrayList<Long> dialogIds = getMessagesStorage().markMessagesAsDeleted(key, arrayList, false, true, 0, 0);\n"
        "                    getMessagesStorage().updateDialogsWithDeletedMessages(key, -key, arrayList, dialogIds);\n"
        "                });\n",
        "the server side message deletion"
    )
    controller = replace_once(
        controller,
        "    protected void deleteMessagesByPush(long dialogId, ArrayList<Integer> ids, long channelId) {\n",
        "    protected void deleteMessagesByPush(long dialogId, ArrayList<Integer> ids, long channelId) {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isSaveDeleted()) {\n"
        "            getMessagesStorage().getStorageQueue().postRunnable(() -> {\n"
        "                getMessagesStorage().deletePushMessages(dialogId, ids);\n"
        "                org.telegram.ui.MaterialGramGhost.keepDeleted(currentAccount, dialogId, ids);\n"
        "            });\n"
        "            return;\n"
        "        }\n",
        "the push message deletion"
    )

    # ---- approximate online ----------------------------------------------
    controller = replace_once(
        controller,
        "                        toDbUser.status = update.status;\n"
        "                        dbUsersStatus.add(toDbUser);\n",
        "                        toDbUser.status = update.status;\n"
        "                        org.telegram.ui.MaterialGramGhost.onUserStatus(currentAccount, update.user_id, update.status != null ? update.status.expires : 0);\n"
        "                        dbUsersStatus.add(toDbUser);\n",
        "the user status update"
    )
    write_text(controller_path, controller)

    locale_path = base / "messenger" / "LocaleController.java"
    locale = read_text(locale_path)
    for key, resource, label in (
        ("Lately", "Lately", "the lately status"),
        ("WithinAWeek", "WithinAWeek", "the within a week status"),
        ("WithinAMonth", "WithinAMonth", "the within a month status"),
    ):
        locale = replace_once(
            locale,
            f'                    return getString("{key}", R.string.{resource});\n',
            f'                    return org.telegram.ui.MaterialGramGhost.approx(currentAccount, user.id, getString("{key}", R.string.{resource}));\n',
            label
        )
    write_text(locale_path, locale)

    # ---- "deleted" mark in the message time line ---------------------------
    cell_path = ui / "Cells" / "ChatMessageCell.java"
    cell = read_text(cell_path)
    cell = replace_once(
        cell,
        "        if (currentMessageObject.isStakedDice()) {\n"
        "            currentTimeString = TextUtils.concat(\"\U0001F48E\"",
        "        if (org.telegram.ui.MaterialGramSettings.isSaveDeleted() && org.telegram.ui.MaterialGramGhost.isDeleted(currentAccount, currentMessageObject.getDialogId(), currentMessageObject.getId())) {\n"
        "            currentTimeString = TextUtils.concat(getString(R.string.MaterialGramDeletedMark), \", \", currentTimeString);\n"
        "        }\n"
        "        if (currentMessageObject.isStakedDice()) {\n"
        "            currentTimeString = TextUtils.concat(\"\U0001F48E\"",
        "the message time line"
    )
    write_text(cell_path, cell)
    print("MaterialGram ghost update was applied.")


def patch_materialgram_extras() -> None:
    """Extras on the ghost page: no ads, no story views.

    * No ads: sponsored messages in channels and bot chats, video ads and the ads in
      chat search are never requested, so nothing is shown.
    * No story views: stories can be watched without telling the author. The story is
      marked as seen on this device only, the server never gets the read/view request.
    """
    base = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = base / "ui"

    # ---- settings getters -------------------------------------------------
    settings_path = ui / "MaterialGramSettings.java"
    settings = read_text(settings_path)
    settings = replace_once(
        settings,
        "    private MaterialGramSettings() {\n    }\n",
        "    private MaterialGramSettings() {\n    }\n"
        "\n"
        "    /** Never request or show sponsored messages. Off by default. */\n"
        "    public static boolean isNoAds() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"no_ads\", false);\n"
        "    }\n"
        "\n"
        "    public static void setNoAds(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"no_ads\", value).apply();\n"
        "        }\n"
        "    }\n"
        "\n"
        "    /** Do not tell the author that we watched a story. Off by default. */\n"
        "    public static boolean isGhostNoStories() {\n"
        "        final SharedPreferences p = prefs();\n"
        "        return p != null && p.getBoolean(\"ghost_no_stories\", false);\n"
        "    }\n"
        "\n"
        "    public static void setGhostNoStories(boolean value) {\n"
        "        final SharedPreferences p = prefs();\n"
        "        if (p != null) {\n"
        "            p.edit().putBoolean(\"ghost_no_stories\", value).apply();\n"
        "        }\n"
        "    }\n",
        "the extras settings getters"
    )
    write_text(settings_path, settings)

    # ---- settings screen rows (ghost page) --------------------------------
    screen_path = ui / "MaterialGramSettingsActivity.java"
    screen = read_text(screen_path)
    screen = replace_once(
        screen,
        "    private static final int ROW_GHOST_NO_TYPING = 86;\n",
        "    private static final int ROW_GHOST_NO_TYPING = 86;\n"
        "    private static final int ROW_NO_ADS = 87;\n"
        "    private static final int ROW_GHOST_NO_STORIES = 88;\n",
        "the extras row ids"
    )
    screen = replace_once(
        screen,
        "            rows.add(ROW_APPROX_ONLINE);\n            rows.add(ROW_GHOST_INFO);\n",
        "            rows.add(ROW_APPROX_ONLINE);\n"
        "            rows.add(ROW_GHOST_NO_STORIES);\n"
        "            rows.add(ROW_NO_ADS);\n"
        "            rows.add(ROW_GHOST_INFO);\n",
        "the extras page rows"
    )
    screen = replace_once(
        screen,
        "        } else if (id == ROW_GHOST_NO_TYPING) {\n"
        "            MaterialGramSettings.setGhostNoTyping(!MaterialGramSettings.isGhostNoTyping());\n"
        "            adapter.notifyItemChanged(position);\n",
        "        } else if (id == ROW_GHOST_NO_TYPING) {\n"
        "            MaterialGramSettings.setGhostNoTyping(!MaterialGramSettings.isGhostNoTyping());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_NO_ADS) {\n"
        "            MaterialGramSettings.setNoAds(!MaterialGramSettings.isNoAds());\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_GHOST_NO_STORIES) {\n"
        "            MaterialGramSettings.setGhostNoStories(!MaterialGramSettings.isGhostNoStories());\n"
        "            adapter.notifyItemChanged(position);\n",
        "the extras toggle clicks"
    )
    screen = replace_once(
        screen,
        "|| id == ROW_GHOST_NO_READ || id == ROW_GHOST_NO_TYPING || id == ROW_CAT_GHOST",
        "|| id == ROW_GHOST_NO_READ || id == ROW_GHOST_NO_TYPING || id == ROW_NO_ADS || id == ROW_GHOST_NO_STORIES || id == ROW_CAT_GHOST",
        "the extras enabled rows"
    )
    screen = replace_once(
        screen,
        "|| id == ROW_GHOST_NO_READ || id == ROW_GHOST_NO_TYPING\n",
        "|| id == ROW_GHOST_NO_READ || id == ROW_GHOST_NO_TYPING || id == ROW_NO_ADS || id == ROW_GHOST_NO_STORIES\n",
        "the extras toggle rows"
    )
    screen = replace_once(
        screen,
        "                case ROW_GHOST_INFO: info(holder, R.string.MaterialGramGhostInfo); break;\n",
        "                case ROW_NO_ADS: toggle(holder, position, R.string.MaterialGramNoAds, R.string.MaterialGramNoAdsSub, R.drawable.mg_icon_chats, MaterialGramShapes.CLOVER, MaterialGramSettings.isNoAds()); break;\n"
        "                case ROW_GHOST_NO_STORIES: toggle(holder, position, R.string.MaterialGramGhostNoStories, R.string.MaterialGramGhostNoStoriesSub, R.drawable.mg_icon_privacy, MaterialGramShapes.COOKIE, MaterialGramSettings.isGhostNoStories()); break;\n"
        "                case ROW_GHOST_INFO: info(holder, R.string.MaterialGramGhostInfo); break;\n",
        "the extras row binding"
    )
    screen = replace_once(
        screen,
        "                case ROW_GHOST_NO_TYPING:\n                    return TYPE_TOGGLE;\n",
        "                case ROW_GHOST_NO_TYPING:\n"
        "                case ROW_NO_ADS:\n"
        "                case ROW_GHOST_NO_STORIES:\n"
        "                    return TYPE_TOGGLE;\n",
        "the extras row view types"
    )
    write_text(screen_path, screen)

    # ---- strings ----------------------------------------------------------
    strings_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    strings = read_text(strings_path)
    for name, value in [
        ('MaterialGramNoAds', 'Убрать рекламу'),
        ('MaterialGramNoAdsSub', 'Спонсорские сообщения в каналах и ботах, реклама в видео и в поиске'),
        ('MaterialGramGhostNoStories', 'Не читать истории'),
        ('MaterialGramGhostNoStoriesSub', 'Смотреть истории так, чтобы автор не видел тебя в просмотрах'),
    ]:
        if f'name="{name}"' not in strings:
            entry = f'    <string name="{name}">{value}</string>\n'
            strings = replace_once(strings, "</resources>", entry + "</resources>", f"the {name} string resource")
    write_text(strings_path, strings)

    # ---- no ads -----------------------------------------------------------
    controller_path = base / "messenger" / "MessagesController.java"
    controller = read_text(controller_path)
    controller = replace_once(
        controller,
        "    public SponsoredMessagesInfo getSponsoredMessages(long dialogId) {\n",
        "    public SponsoredMessagesInfo getSponsoredMessages(long dialogId) {\n"
        "        if (org.telegram.ui.MaterialGramSettings.isNoAds()) {\n"
        "            return null;\n"
        "        }\n",
        "the sponsored messages request"
    )
    write_text(controller_path, controller)

    video_ads_path = base / "messenger" / "video" / "VideoAds.java"
    video_ads = read_text(video_ads_path)
    video_ads = replace_once(
        video_ads,
        "        if (loading || loaded) return;\n",
        "        if (loading || loaded) return;\n"
        "        if (org.telegram.ui.MaterialGramSettings.isNoAds()) return;\n",
        "the video ads request"
    )
    write_text(video_ads_path, video_ads)

    search_path = ui / "Adapters" / "DialogsSearchAdapter.java"
    search = read_text(search_path)
    search = replace_once(
        search,
        "            if (query == null || query.length() < 4 || UserConfig.getInstance(currentAccount).isPremium()",
        "            if (query == null || query.length() < 4 || org.telegram.ui.MaterialGramSettings.isNoAds() || UserConfig.getInstance(currentAccount).isPremium()",
        "the search ads request"
    )
    write_text(search_path, search)

    # ---- no story views ---------------------------------------------------
    stories_path = ui / "Stories" / "StoriesController.java"
    stories = read_text(stories_path)
    stories = replace_once(
        stories,
        "            req.max_id = storyItem.id;\n"
        "            ConnectionsManager.getInstance(currentAccount).sendRequest(req, null);\n",
        "            req.max_id = storyItem.id;\n"
        "            if (!org.telegram.ui.MaterialGramSettings.isGhostNoStories()) {\n"
        "                ConnectionsManager.getInstance(currentAccount).sendRequest(req, null);\n"
        "            }\n",
        "the story read request"
    )
    stories = replace_once(
        stories,
        "            req.id.add(storyId);\n"
        "            ConnectionsManager.getInstance(currentAccount).sendRequest(req, (response, error) -> {});\n",
        "            req.id.add(storyId);\n"
        "            if (!org.telegram.ui.MaterialGramSettings.isGhostNoStories()) {\n"
        "                ConnectionsManager.getInstance(currentAccount).sendRequest(req, (response, error) -> {});\n"
        "            }\n",
        "the story view request"
    )
    write_text(stories_path, stories)
    print("MaterialGram extras (no ads, no story views) were applied.")


def patch_materialgram_performance() -> None:
    """Speed-ups that are always on, plus the "weak device" mode.

    Always on:
    * MaterialGramSettings keeps its SharedPreferences object instead of asking the
      Context for it on every single read (these reads happen while drawing and scrolling).
    * Non-circle avatar shapes: the outline is built once per shape and only moved/scaled
      per draw. Before, 360 path points were computed (and sent to native code one by one)
      for every avatar on every frame.
    * Badges: cells without a badge no longer create objects or touch state while drawing.
    * Start-up: no network stack for empty account slots, no billing connection (billing is
      switched off in this fork) and no pre-started widget engine process.

    Weak device mode (Settings -> Main): Telegram's own low-end paths (performance class LOW and
    the low lite-mode preset), shaped avatars, mini avatars and the animated voice style are off.
    What was set before is remembered and restored when the mode is switched off.
    """
    base = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = base / "ui"

    # ---- settings: cached preferences and the weak device flag -------------
    settings_path = ui / "MaterialGramSettings.java"
    settings = read_text(settings_path)
    settings = replace_once(
        settings,
        """    private static SharedPreferences prefs() {
        final Context context = ApplicationLoader.applicationContext;
        return context == null ? null : context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE);
    }
""",
        """    private static SharedPreferences prefs() {
        final SharedPreferences cached = cachedPrefs;
        if (cached != null) {
            return cached;
        }
        final Context context = ApplicationLoader.applicationContext;
        if (context == null) {
            return null;
        }
        final SharedPreferences fresh = context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE);
        cachedPrefs = fresh;
        return fresh;
    }
""",
        "the settings preferences access"
    )
    settings = replace_once(
        settings,
        "    private static volatile int cachedAvatarShape = -1;\n",
        """    private static volatile int cachedAvatarShape = -1;
    private static volatile SharedPreferences cachedPrefs;
    private static volatile int cachedLowEnd = -1;

    /** Weak device mode: lighter effects, no shaped or mini avatars, no animated voice style. Off by default. */
    public static boolean isLowEnd() {
        final int cached = cachedLowEnd;
        if (cached >= 0) {
            return cached == 1;
        }
        final SharedPreferences p = prefs();
        if (p == null) {
            return false;
        }
        final boolean value = p.getBoolean("low_end", false);
        cachedLowEnd = value ? 1 : 0;
        return value;
    }

    public static void setLowEnd(boolean value) {
        final SharedPreferences p = prefs();
        if (p != null) {
            cachedLowEnd = value ? 1 : 0;
            p.edit().putBoolean("low_end", value).apply();
        }
    }
""",
        "the weak device setting"
    )
    settings = replace_once(
        settings,
        "    public static int getAvatarShape() {\n        final int cached = cachedAvatarShape;\n",
        "    public static int getAvatarShape() {\n        if (isLowEnd()) {\n            return MaterialGramShapes.CIRCLE;\n        }\n        final int cached = cachedAvatarShape;\n",
        "the avatar shape getter"
    )
    settings = replace_once(
        settings,
        "        return p != null && p.getBoolean(KEY_MINI_AVATARS, false);",
        "        return p != null && !isLowEnd() && p.getBoolean(KEY_MINI_AVATARS, false);",
        "the mini avatars getter"
    )
    settings = replace_once(
        settings,
        "        return p != null && p.getBoolean(KEY_MATERIAL_VOICE, false);",
        "        return p != null && !isLowEnd() && p.getBoolean(KEY_MATERIAL_VOICE, false);",
        "the material voice getter"
    )
    write_text(settings_path, settings)

    # ---- weak device helper: Telegram's own low-end paths -------------------
    write_text(ui / "MaterialGramPerformance.java", """package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.LiteMode;
import org.telegram.messenger.MessagesController;
import org.telegram.messenger.SharedConfig;

/** Weak device mode helper owned by the MaterialGram fork. Remembers what it changed and puts it back. */
public final class MaterialGramPerformance {
    private static final String PREFS = "materialgram_perf";

    private MaterialGramPerformance() {
    }

    public static void apply(boolean enable) {
        try {
            final Context context = ApplicationLoader.applicationContext;
            if (context == null) {
                return;
            }
            final SharedPreferences mine = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            final SharedPreferences main = MessagesController.getGlobalMainSettings();
            if (enable) {
                if (!mine.getBoolean("saved", false)) {
                    mine.edit()
                            .putBoolean("saved", true)
                            .putInt("prev_class", main.getInt("overrideDevicePerformanceClass", -1))
                            .putInt("prev_lite", LiteMode.getValue(true))
                            .apply();
                }
                SharedConfig.overrideDevicePerformanceClass(SharedConfig.PERFORMANCE_CLASS_LOW);
                LiteMode.setAllFlags(LiteMode.PRESET_LOW);
            } else if (mine.getBoolean("saved", false)) {
                SharedConfig.overrideDevicePerformanceClass(mine.getInt("prev_class", -1));
                LiteMode.setAllFlags(mine.getInt("prev_lite", LiteMode.PRESET_HIGH));
                mine.edit().clear().apply();
            }
        } catch (Throwable ignore) {
        }
    }
}
""")

    # ---- settings screen: the toggle on the Main page -----------------------
    screen_path = ui / "MaterialGramSettingsActivity.java"
    screen = read_text(screen_path)
    screen = replace_once(
        screen,
        "    private static final int ROW_FULL_NUMBERS = 70;\n",
        "    private static final int ROW_FULL_NUMBERS = 70;\n    private static final int ROW_LOW_END = 89;\n",
        "the weak device row id"
    )
    screen = replace_once(
        screen,
        "            rows.add(ROW_FULL_NUMBERS);\n",
        "            rows.add(ROW_LOW_END);\n            rows.add(ROW_FULL_NUMBERS);\n",
        "the weak device page row"
    )
    screen = replace_once(
        screen,
        "        } else if (id == ROW_FULL_NUMBERS) {\n",
        "        } else if (id == ROW_LOW_END) {\n"
        "            final boolean lowEnd = !MaterialGramSettings.isLowEnd();\n"
        "            MaterialGramSettings.setLowEnd(lowEnd);\n"
        "            MaterialGramPerformance.apply(lowEnd);\n"
        "            adapter.notifyItemChanged(position);\n"
        "        } else if (id == ROW_FULL_NUMBERS) {\n",
        "the weak device toggle click"
    )
    screen = replace_once(
        screen,
        "|| id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY || id == ROW_CAT_MAIN",
        "|| id == ROW_LOW_END || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY || id == ROW_CAT_MAIN",
        "the weak device enabled row"
    )
    screen = replace_once(
        screen,
        "                    || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY;\n",
        "                    || id == ROW_LOW_END || id == ROW_FULL_NUMBERS || id == ROW_SECONDS_TIME || id == ROW_NO_NOTIF_DELAY;\n",
        "the weak device toggle row"
    )
    screen = replace_once(
        screen,
        "                case ROW_FULL_NUMBERS: toggle(holder, position, R.string.MaterialGramFullNumbers,",
        "                case ROW_LOW_END: toggle(holder, position, R.string.MaterialGramLowEnd, R.string.MaterialGramLowEndSub, R.drawable.mg_icon_source, MaterialGramShapes.SUN, MaterialGramSettings.isLowEnd()); break;\n"
        "                case ROW_FULL_NUMBERS: toggle(holder, position, R.string.MaterialGramFullNumbers,",
        "the weak device row binding"
    )
    screen = replace_once(
        screen,
        "                case ROW_FULL_NUMBERS:\n                case ROW_SECONDS_TIME:\n",
        "                case ROW_LOW_END:\n                case ROW_FULL_NUMBERS:\n                case ROW_SECONDS_TIME:\n",
        "the weak device row view type"
    )
    write_text(screen_path, screen)

    strings_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    strings = read_text(strings_path)
    for name, value in [
        ('MaterialGramLowEnd', 'Слабое устройство'),
        ('MaterialGramLowEndSub', 'Меньше анимаций и эффектов, без фигурных и мини-аватарок. Для полного эффекта перезапусти приложение'),
    ]:
        if f'name="{name}"' not in strings:
            entry = f'    <string name="{name}">{value}</string>\n'
            strings = replace_once(strings, "</resources>", entry + "</resources>", f"the {name} string resource")
    write_text(strings_path, strings)

    # ---- avatar shapes: build each outline once ------------------------------
    shapes_path = ui / "MaterialGramShapes.java"
    shapes = read_text(shapes_path)
    shapes = replace_once(
        shapes,
        "    public static void fillPath(Path out, int shape, float left, float top, float size) {\n        out.reset();\n",
        """    private static final Path[] UNIT_PATHS = new Path[COUNT];
    private static final ThreadLocal<android.graphics.Matrix> PATH_MATRIX = new ThreadLocal<android.graphics.Matrix>() {
        @Override
        protected android.graphics.Matrix initialValue() {
            return new android.graphics.Matrix();
        }
    };

    /** Same as before, but the complex shapes are built once at size 1 and then only moved and scaled. */
    public static void fillPath(Path out, int shape, float left, float top, float size) {
        if (shape == CIRCLE || shape == ROUNDED || shape == SQUARE || shape < 0 || shape >= COUNT) {
            buildPath(out, shape, left, top, size);
            return;
        }
        final Path unit;
        synchronized (UNIT_PATHS) {
            Path cached = UNIT_PATHS[shape];
            if (cached == null) {
                cached = new Path();
                buildPath(cached, shape, 0f, 0f, 1f);
                UNIT_PATHS[shape] = cached;
            }
            unit = cached;
        }
        final android.graphics.Matrix matrix = PATH_MATRIX.get();
        matrix.setScale(size, size);
        matrix.postTranslate(left, top);
        out.reset();
        unit.transform(matrix, out);
    }

    private static void buildPath(Path out, int shape, float left, float top, float size) {
        out.reset();
""",
        "the avatar shape outline"
    )
    shapes = replace_once(shapes, "        final int steps = 360;\n", "        final int steps = 240;\n", "the shape smoothness")
    write_text(shapes_path, shapes)

    # ---- badges: nothing to allocate for cells without a badge ---------------
    badges_path = ui / "MaterialGramBadges.java"
    badges = read_text(badges_path)
    badges = replace_once(
        badges,
        """        lastCell = new WeakReference<>(cell);
        loadCache(context);
        refresh(context);

        BadgeTouchState touchState;
""",
        """        final WeakReference<View> previousCell = lastCell;
        if (previousCell == null || previousCell.get() != cell) {
            lastCell = new WeakReference<>(cell);
        }
        loadCache(context);
        refresh(context);

        if (!developers.contains(userId) && !supporters.contains(userId)) {
            synchronized (TOUCH_STATES) {
                final BadgeTouchState stale = TOUCH_STATES.get(cell);
                if (stale != null) {
                    stale.bounds.setEmpty();
                    stale.pressed = false;
                }
            }
            return;
        }

        BadgeTouchState touchState;
""",
        "the badge drawing"
    )
    write_text(badges_path, badges)

    # ---- start-up ---------------------------------------------------------------
    loader_path = base / "messenger" / "ApplicationLoader.java"
    loader = read_text(loader_path)
    loader = replace_once(
        loader,
        """                    for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) {
                        ConnectionsManager.getInstance(a).checkConnection();
""",
        """                    for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) {
                        if (a != 0 && !UserConfig.getInstance(a).isClientActivated()) {
                            continue;
                        }
                        ConnectionsManager.getInstance(a).checkConnection();
""",
        "the network change loop"
    )
    loader = replace_once(
        loader,
        """            UserConfig.getInstance(a).loadConfig();
            MessagesController.getInstance(a);
""",
        """            UserConfig.getInstance(a).loadConfig();
            if (a != 0 && !UserConfig.getInstance(a).isClientActivated()) {
                continue; // MaterialGram: no network stack for empty account slots
            }
            MessagesController.getInstance(a);
""",
        "the account start-up loop"
    )
    loader = replace_once(
        loader,
        """        for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) { //TODO improve account
            ContactsController.getInstance(a).checkAppAccount();
""",
        """        for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) { //TODO improve account
            if (a != 0 && !UserConfig.getInstance(a).isClientActivated()) {
                continue;
            }
            ContactsController.getInstance(a).checkAppAccount();
""",
        "the account sync loop"
    )
    loader = replace_once(
        loader,
        "        BillingController.getInstance().startConnection();\n",
        "        if (!BuildVars.IS_BILLING_UNAVAILABLE) {\n            BillingController.getInstance().startConnection();\n        }\n",
        "the billing start-up"
    )
    loader = replace_once(
        loader,
        "            org.telegram.utils.twidget.WidgetSandboxSession.prewarmEngine(applicationContext);\n",
        "            // MaterialGram: the widget engine process starts when a widget needs it, not at every launch.\n",
        "the widget engine pre-start"
    )
    write_text(loader_path, loader)
    print("MaterialGram performance patch was applied.")


def patch_materialgram_amoled() -> None:
    """Pure black backgrounds for AMOLED screens.

    Theme.getColor is wrapped: the original colour is computed as before and then
    MaterialGramAmoled turns dark background colours into pure black (only when the
    AMOLED switch is on).
    """
    theme_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "ActionBar" / "Theme.java"
    theme = read_text(theme_path)
    theme = replace_once(
        theme,
        "    public static int getColor(int key, boolean[] isDefault, boolean ignoreAnimation) {\n"
        "        if (SharedConfig.compactMode) {\n",
        "    public static int getColor(int key, boolean[] isDefault, boolean ignoreAnimation) {\n"
        "        return org.telegram.ui.MaterialGramAmoled.apply(key, getColorMgOriginal(key, isDefault, ignoreAnimation));\n"
        "    }\n"
        "\n"
        "    private static int getColorMgOriginal(int key, boolean[] isDefault, boolean ignoreAnimation) {\n"
        "        if (SharedConfig.compactMode) {\n",
        "the Theme.getColor AMOLED hook"
    )
    write_text(theme_path, theme)


def patch_materialgram_jump_to_start() -> None:
    """Adds \"Jump to the beginning\" to the three-dot menu of every chat, group and channel."""
    chat_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "ChatActivity.java"
    chat = read_text(chat_path)
    chat = replace_once(
        chat,
        "private final static int clear_history = 15;",
        "private final static int clear_history = 15;\n"
        "    private final static int mg_jump_to_start = 94731;",
        "the MaterialGram jump-to-start menu id"
    )
    chat = replace_once(
        chat,
        "R.string.ClearHistory));\n"
        "            }\n"
        "            boolean addedSettings = false;",
        "R.string.ClearHistory));\n"
        "            }\n"
        "            headerItem.lazilyAddSubItem(mg_jump_to_start, R.drawable.msg_go_up, LocaleController.getString(R.string.MaterialGramJumpToStart));\n"
        "            boolean addedSettings = false;",
        "the MaterialGram jump-to-start menu item"
    )
    chat = replace_once(
        chat,
        "} else if (id == clear_history || id == delete_chat || id == auto_delete_timer) {",
        "} else if (id == mg_jump_to_start) {\n"
        "                    scrollToMessageId(1, 0, false, 0, true, 0);\n"
        "                } else if (id == clear_history || id == delete_chat || id == auto_delete_timer) {",
        "the MaterialGram jump-to-start menu action"
    )
    write_text(chat_path, chat)


def patch_materialgram_stickers() -> None:
    """Sticker size slider: scales the maximum size of stickers in the chat."""
    cell_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "Cells" / "ChatMessageCell.java"
    cell = read_text(cell_path)
    cell = replace_once(
        cell,
        "                    int maxWidth;\n"
        "                    if (AndroidUtilities.isTablet()) {\n"
        "                        maxHeight = maxWidth = (int) (AndroidUtilities.getMinTabletSide() * 0.4f);\n"
        "                    } else {\n"
        "                        maxHeight = maxWidth = (int) (Math.min(getParentWidth(), AndroidUtilities.displaySize.y) * 0.5f);\n"
        "                    }\n",
        "                    int maxWidth;\n"
        "                    final float mgStickerScale = org.telegram.ui.MaterialGramSettings.getStickerMultiplier(messageObject);\n"
        "                    if (AndroidUtilities.isTablet()) {\n"
        "                        maxHeight = maxWidth = (int) (AndroidUtilities.getMinTabletSide() * 0.4f * mgStickerScale);\n"
        "                    } else {\n"
        "                        maxHeight = maxWidth = (int) (Math.min(getParentWidth(), AndroidUtilities.displaySize.y) * 0.5f * mgStickerScale);\n"
        "                    }\n",
        "the MaterialGram sticker size"
    )
    write_text(cell_path, cell)


def patch_materialgram_video() -> None:
    """Double-tap seek length in the media viewer: 5, 10, 15 or 30 seconds."""
    viewer_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui" / "PhotoViewer.java"
    viewer = read_text(viewer_path)
    viewer = replace_once(
        viewer,
        "                if (x >= width / 3 * 2) {\n"
        "                    current += 10000;\n"
        "                } else if (x < width / 3) {\n"
        "                    current -= 10000;\n",
        "                if (x >= width / 3 * 2) {\n"
        "                    current += org.telegram.ui.MaterialGramSettings.getSeekMillis();\n"
        "                } else if (x < width / 3) {\n"
        "                    current -= org.telegram.ui.MaterialGramSettings.getSeekMillis();\n",
        "the MaterialGram double-tap seek step"
    )
    viewer = replace_once(
        viewer,
        "                        videoForwardDrawable.setLeftSide(x < width / 3);\n"
        "                        videoForwardDrawable.addTime(10000);\n",
        "                        videoForwardDrawable.setLeftSide(x < width / 3);\n"
        "                        videoForwardDrawable.addTime(org.telegram.ui.MaterialGramSettings.getSeekMillis());\n",
        "the MaterialGram double-tap seek animation"
    )
    write_text(viewer_path, viewer)


def main() -> None:
    if not UPSTREAM.is_dir():
        fail("Telegram submodule is not checked out. Use actions/checkout with submodules: recursive.")

    api_id_raw = os.environ.get("TELEGRAM_API_ID", "").strip()
    api_hash = os.environ.get("TELEGRAM_API_HASH", "").strip()
    if not api_id_raw or not api_hash:
        fail(
            "Telegram API credentials are missing. Add TELEGRAM_API_ID and TELEGRAM_API_HASH "
            "as GitHub Actions repository secrets; do not paste them into source files or chat."
        )
    if not api_id_raw.isdecimal() or int(api_id_raw) <= 0:
        fail("TELEGRAM_API_ID must be a positive integer.")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", api_hash):
        fail("TELEGRAM_API_HASH must be a 32-character hexadecimal value.")

    props_path = UPSTREAM / "gradle.properties"
    props = read_text(props_path)
    props = replace_line(props, r"^APP_PACKAGE=.*$", f"APP_PACKAGE={PACKAGE}", "APP_PACKAGE")
    write_text(props_path, props)

    app_gradle_path = UPSTREAM / "TMessagesProj_App" / "build.gradle"
    app_gradle = read_text(app_gradle_path)
    app_gradle, suffix_count = re.subn(
        r'(?m)^\s*applicationIdSuffix\s+"\.beta"\s*\n', "", app_gradle, count=1
    )
    if suffix_count != 1 and 'applicationIdSuffix ".beta"' in app_gradle:
        fail("Could not remove the upstream .beta applicationId suffix safely.")

    stable_keystore = 'storeFile file("../TMessagesProj/config/release.keystore")'
    stable_debug_signer = "signingConfig signingConfigs.debug"
    if stable_keystore not in app_gradle or stable_debug_signer not in app_gradle:
        fail("The pinned Telegram build no longer uses MaterialGram's stable signing configuration.")

    firebase_b64 = os.environ.get("MATERIALGRAM_GOOGLE_SERVICES_JSON_BASE64", "").strip()
    firebase_config_path = UPSTREAM / "TMessagesProj_App" / "google-services.json"
    upstream_firebase_path = UPSTREAM / "TMessagesProj" / "google-services.json"
    if firebase_b64:
        try:
            firebase_raw = base64.b64decode(firebase_b64, validate=True)
            firebase_config = json.loads(firebase_raw.decode("utf-8"))
        except Exception:
            fail("MATERIALGRAM_GOOGLE_SERVICES_JSON_BASE64 is not valid base64-encoded Firebase JSON.")
        packages = {
            client.get("client_info", {}).get("android_client_info", {}).get("package_name")
            for client in firebase_config.get("client", [])
        }
        if PACKAGE not in packages:
            fail("The supplied Firebase config must contain an Android app with package org.materialgram.")
        write_text(firebase_config_path, json.dumps(firebase_config, indent=2) + "\n")
        write_text(upstream_firebase_path, json.dumps(firebase_config, indent=2) + "\n")
    else:
        app_gradle, _ = re.subn(
            r"(?m)^apply plugin: 'com\.google\.gms\.google-services'\s*\n?", "",
            app_gradle
        )
        firebase_config_path.unlink(missing_ok=True)
        upstream_firebase_path.unlink(missing_ok=True)
        print("Firebase config not supplied: the APK will build without Firebase push notifications.")

    write_text(app_gradle_path, app_gradle)

    build_vars_path = UPSTREAM / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "messenger" / "BuildVars.java"
    build_vars = read_text(build_vars_path)
    build_vars = set_java_value(build_vars, "APP_ID", api_id_raw)
    build_vars = set_java_value(build_vars, "APP_HASH", json.dumps(api_hash))
    build_vars = set_java_value(build_vars, "SAFETYNET_KEY", json.dumps(""))
    build_vars = set_java_value(build_vars, "GOOGLE_AUTH_CLIENT_ID", json.dumps(""))
    build_vars = set_java_value(build_vars, "HUAWEI_APP_ID", json.dumps(""))
    build_vars = set_java_value(build_vars, "HUAWEI_STORE_URL", json.dumps(""))
    build_vars = set_java_value(build_vars, "PLAYSTORE_APP_URL", json.dumps("https://github.com/v0idty/MaterialGram"))
    build_vars = set_java_value(build_vars, "CHECK_UPDATES", "false")
    build_vars = set_java_value(build_vars, "IS_BILLING_UNAVAILABLE", "true")
    build_vars = set_java_value(build_vars, "SUPPORTS_PASSKEYS", "false")
    build_vars = set_java_value(build_vars, "SUPPORTS_FPNV", "false")
    write_text(build_vars_path, build_vars)

    resource_root = UPSTREAM / "TMessagesProj" / "src" / "main" / "res"
    for strings_path in resource_root.glob("values*/strings.xml"):
        strings = read_text(strings_path)
        strings, _ = re.subn(
            r'(<string\s+name="AppName"[^>]*>).*?(</string>)',
            rf"\g<1>MataGram\g<2>", strings, count=1
        )
        strings, _ = re.subn(
            r'(<string\s+name="AppNameBeta"[^>]*>).*?(</string>)',
            rf"\g<1>MataGram\g<2>", strings, count=1
        )
        write_text(strings_path, strings)

    icon_path = resource_root / "drawable" / "ic_materialgram_icon.xml"
    icon_path.parent.mkdir(parents=True, exist_ok=True)
    icon = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#10B574"
        android:pathData="M0,0H108V108H0Z" />
    <path
        android:fillColor="#F5FFFA"
        android:pathData="M27.4,45.6L70.4,30.9C74.8,29.4 79,33.6 77.5,37.9L62.9,81C61.5,85.3 55.7,85.8 53.8,81.7C47.5,67.5 41,60 27.4,55C22.8,53.2 22.9,47.1 27.4,45.6Z" />
</vector>
"""
    write_text(icon_path, icon)

    manifest_paths = [
        UPSTREAM / "TMessagesProj" / "src" / "main" / "AndroidManifest.xml",
        UPSTREAM / "TMessagesProj" / "config" / "debug" / "AndroidManifest.xml",
        UPSTREAM / "TMessagesProj" / "config" / "debug" / "AndroidManifest_SDK23.xml",
        UPSTREAM / "TMessagesProj" / "config" / "release" / "AndroidManifest.xml",
        UPSTREAM / "TMessagesProj" / "config" / "release" / "AndroidManifest_SDK23.xml",
        UPSTREAM / "TMessagesProj" / "config" / "release" / "AndroidManifest_standalone.xml",
    ]
    for manifest_path in manifest_paths:
        if not manifest_path.is_file():
            continue
        manifest = read_text(manifest_path)
        manifest = manifest.replace(
            'android:icon="@mipmap/ic_launcher"',
            'android:icon="@drawable/ic_materialgram_icon"'
        )
        manifest = manifest.replace(
            'android:roundIcon="@mipmap/ic_launcher_round"',
            'android:roundIcon="@drawable/ic_materialgram_icon"'
        )
        manifest = re.sub(
            r'\s*<meta-data\s+android:name="com\.google\.android\.maps\.v2\.API_KEY"[^>]*/>',
            "", manifest
        )
        write_text(manifest_path, manifest)

    patch_materialgram_features()
    patch_materialgram_avatars()
    patch_materialgram_input()
    patch_materialgram_split_input()
    patch_materialgram_voice()
    patch_materialgram_privacy()
    patch_materialgram_tabs_layout()
    patch_materialgram_chatlist()
    patch_materialgram_chat_options()
    patch_materialgram_main_options()
    patch_materialgram_mini_avatars()
    patch_materialgram_badges()
    patch_materialgram_ghost()
    patch_materialgram_extras()
    patch_materialgram_performance()
    patch_materialgram_amoled()
    patch_materialgram_jump_to_start()
    patch_materialgram_stickers()
    patch_materialgram_video()
    import mata_plugins
    mata_plugins.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_appearance
    mata_appearance.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_monet
    mata_monet.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_sliders
    mata_sliders.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_group
    mata_group.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_splash
    mata_splash.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_chats
    mata_chats.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_preview
    mata_preview.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_media
    mata_media.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_nav
    mata_nav.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_tabs
    mata_tabs.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_update
    mata_update.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_passcode
    mata_passcode.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_glass
    mata_glass.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_ios
    mata_ios.patch(UPSTREAM, read_text, write_text, replace_once, fail)
    import mata_i18n
    mata_i18n.patch(UPSTREAM, read_text, write_text, replace_once, fail)

    print("MaterialGram branding and package ID applied.")
    print("Telegram API credentials injected into the temporary build checkout (values hidden).")
    print("Unofficial-app-only features tied to Telegram's official package have been disabled.")


if __name__ == "__main__":
    main()
