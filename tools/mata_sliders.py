"""Слайдеры в стиле Material 3: толстая дорожка и вертикальная ручка. По умолчанию выключены."""

FLAG = 'org.telegram.ui.MaterialGramSettings.flag("m3_slider")'

SLIDER = r'''package org.telegram.ui.Components;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.widget.SeekBar;
import androidx.core.graphics.ColorUtils;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.ui.ActionBar.Theme;

public final class MataSlider {
    private static final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Path path = new Path();
    private static final RectF rect = new RectF();
    private static final float[] radii = new float[8];

    public static void draw(Canvas canvas, float left, float right, float x, float cy, int color, boolean pressed) {
        final float dp = AndroidUtilities.dpf2(1);
        final float half = 6 * dp, round = 6 * dp, inner = 2 * dp;
        final float handle = (pressed ? 1 : 2) * dp;
        final float gap = handle + 4 * dp;
        paint.setColor(color);
        track(canvas, left - 2 * dp, x - gap, cy, half, round, inner);
        paint.setColor(ColorUtils.setAlphaComponent(color, 64));
        track(canvas, x + gap, right + 2 * dp, cy, half, inner, round);
        paint.setColor(color);
        rect.set(x - handle, cy - 16 * dp, x + handle, cy + 16 * dp);
        canvas.drawRoundRect(rect, handle, handle, paint);
        if (right - 4 * dp > x + gap) {
            canvas.drawCircle(right - 4 * dp, cy, 2 * dp, paint);
        }
    }

    // a piece of the track: big corners on the outer end, small ones next to the handle
    private static void track(Canvas canvas, float from, float to, float cy, float half, float start, float end) {
        if (to - from < 1) return;
        radii[0] = radii[1] = radii[6] = radii[7] = start;
        radii[2] = radii[3] = radii[4] = radii[5] = end;
        rect.set(from, cy - half, to, cy + half);
        path.rewind();
        path.addRoundRect(rect, radii, Path.Direction.CW);
        canvas.drawPath(path, paint);
    }

    /** The system SeekBar with the same look, for the sticker size setting. */
    public static final class Bar extends SeekBar {
        public Bar(Context context) {
            super(context);
        }

        @Override
        protected synchronized void onDraw(Canvas canvas) {
            if (!org.telegram.ui.MaterialGramSettings.flag("m3_slider")) {
                super.onDraw(canvas);
                return;
            }
            final float left = getPaddingLeft(), right = getWidth() - getPaddingRight();
            final float x = left + (right - left) * getProgress() / Math.max(1, getMax());
            MataSlider.draw(canvas, left, right, x, getHeight() / 2f,
                    Theme.getColor(Theme.key_featuredStickers_addButton), isPressed());
        }
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    components = ui / "Components"
    write_text(components / "MataSlider.java", SLIDER)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    # two-sided bars and bars with a minimum or timestamps keep Telegram's own drawing
    at = "        int y = (getMeasuredHeight() - thumbSize) / 2;\n        innerPaint1.setColor("
    edit(components / "SeekBarView.java", at,
         "        if (" + FLAG + " && !twoSided && minProgress < 0 && (timestamps == null || timestamps.isEmpty())) {\n"
         "            final float from = selectorWidth / 2f, to = getMeasuredWidth() - selectorWidth / 2f;\n"
         "            MataSlider.draw(canvas, from, to, from + thumbX, getMeasuredHeight() / 2f, outerPaint1.getColor(), pressed);\n"
         "            drawTimestampLabel(canvas);\n"
         "            return;\n"
         "        }\n" + at,
         "the slider")

    edit(ui / "MaterialGramSliderCell.java", "seekBar = new SeekBar(context);",
         "seekBar = new org.telegram.ui.Components.MataSlider.Bar(context);", "the sticker size slider")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def every(old, new):
        nonlocal text
        if old not in text:
            fail("Settings screen anchor not found: " + old)
        text = text.replace(old, new)

    every("    private static final int ROW_MATERIAL_YOU = 138;\n",
          "    private static final int ROW_MATERIAL_YOU = 138;\n    private static final int ROW_M3_SLIDER = 139;\n")
    every("            rows.add(ROW_M3_LOADING);\n",
          "            rows.add(ROW_M3_LOADING);\n            rows.add(ROW_M3_SLIDER);\n")
    every("} else if (id == ROW_M3_LOADING) {\n",
          "} else if (id == ROW_M3_SLIDER) {\n"
          "            MaterialGramSettings.toggleFlag(\"m3_slider\");\n"
          "            adapter.notifyItemChanged(position);\n"
          "        } else if (id == ROW_M3_LOADING) {\n")
    every("id == ROW_M3_LOADING ||", "id == ROW_M3_LOADING || id == ROW_M3_SLIDER ||")
    every("case ROW_M3_LOADING:\n", "case ROW_M3_LOADING:\n                case ROW_M3_SLIDER:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_M3_SLIDER: toggle(holder, position, R.string.MataM3Slider, R.string.MataM3SliderSub, R.drawable.mg_icon_appearance, MaterialGramShapes.BURST, MaterialGramSettings.flag(\"m3_slider\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    edit(strings, "</resources>",
         '    <string name="MataM3Slider">Слайдеры Material 3</string>\n'
         '    <string name="MataM3SliderSub">Толстая дорожка и тонкая ручка</string>\n</resources>',
         "slider strings")
    print("MataGram Material 3 sliders were applied.")
