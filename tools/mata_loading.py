"""Индикатор загрузки Material 3: фигуры перетекают одна в другую. По умолчанию выключен."""

SHAPES = r'''package org.telegram.ui.Components;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.os.SystemClock;

public final class MataShapeLoader {
    private static final int SHAPES = 7;
    private static final int POINTS = 120;
    private static final long STEP = 650;
    private static final float[][] radius = new float[SHAPES][POINTS];
    private static final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Path path = new Path();

    static {
        for (int i = 0; i < POINTS; i++) {
            final double a = 2 * Math.PI * i / POINTS;
            final double side = 2 * Math.PI / 5;
            final double pentagon = Math.cos(side / 2) / Math.cos(a % side - side / 2);
            radius[0][i] = (float) (0.89 + 0.11 * Math.cos(10 * a));          // soft burst
            radius[1][i] = (float) (0.93 + 0.07 * Math.cos(9 * a));           // cookie, 9 sides
            radius[2][i] = (float) (0.75 * pentagon + 0.22);                  // pentagon
            radius[3][i] = (float) Math.pow(Math.pow(Math.abs(Math.cos(a)), 4) + Math.pow(Math.abs(Math.sin(a) / 0.62), 4), -0.25); // pill
            radius[4][i] = (float) (0.91 + 0.09 * Math.cos(8 * a));           // sunny
            radius[5][i] = (float) (0.84 + 0.16 * Math.cos(4 * a));           // cookie, 4 sides
            radius[6][i] = (float) (1 / Math.hypot(Math.cos(a), Math.sin(a) / 0.72)); // oval
        }
    }

    public static void draw(Canvas canvas, float cx, float cy, float size, int color) {
        final long time = SystemClock.uptimeMillis();
        final int from = (int) (time / STEP % SHAPES);
        final int to = (from + 1) % SHAPES;
        final float t = (time % STEP) / (float) STEP;
        // quick start with a small overshoot, close to the Material 3 spring
        final float u = t - 1;
        final float morph = 1 + u * u * (2.2f * u + 1.2f);
        final float turn = (time % 4000) * 360f / 4000 + (time / STEP % 4) * 90 + 90 * morph;
        path.rewind();
        for (int i = 0; i < POINTS; i++) {
            final float r = (radius[from][i] + (radius[to][i] - radius[from][i]) * morph) * size / 2f;
            final double a = 2 * Math.PI * i / POINTS;
            final float x = cx + (float) Math.cos(a) * r;
            final float y = cy + (float) Math.sin(a) * r;
            if (i == 0) path.moveTo(x, y);
            else path.lineTo(x, y);
        }
        path.close();
        paint.setColor(color);
        canvas.save();
        canvas.rotate(turn % 360, cx, cy);
        canvas.drawPath(path, paint);
        canvas.restore();
    }
}
'''

# only the endless spinner is replaced; real progress and the "close the circle" animation stay
CHECK = 'noProgress && !toCircle && toCircleProgress == 0 && org.telegram.ui.MaterialGramSettings.flag("m3_loading")'


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    components = ui / "Components"
    write_text(components / "MataShapeLoader.java", SHAPES)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    spinner = components / "RadialProgressView.java"
    on_draw = "    protected void onDraw(Canvas canvas) {\n        int x = (getMeasuredWidth() - size) / 2;\n"
    edit(spinner, on_draw,
         "    protected void onDraw(Canvas canvas) {\n"
         "        if (" + CHECK + ") {\n"
         "            MataShapeLoader.draw(canvas, getMeasuredWidth() / 2f, getMeasuredHeight() / 2f, size, progressPaint.getColor());\n"
         "            updateAnimation();\n"
         "            return;\n"
         "        }\n"
         "        int x = (getMeasuredWidth() - size) / 2;\n",
         "the loading spinner")
    at = "    public void draw(Canvas canvas, float cx, float cy) {\n"
    edit(spinner, at,
         at + "        if (" + CHECK + ") {\n"
         "            MataShapeLoader.draw(canvas, cx, cy, size, progressPaint.getColor());\n"
         "            updateAnimation();\n"
         "            return;\n"
         "        }\n",
         "the inline loading spinner")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def every(old, new):
        nonlocal text
        if old not in text:
            fail("Settings screen anchor not found: " + old)
        text = text.replace(old, new)

    every("    private static final int ROW_PLAYER = 136;\n",
          "    private static final int ROW_PLAYER = 136;\n    private static final int ROW_M3_LOADING = 137;\n")
    every("            rows.add(ROW_PLAYER);\n",
          "            rows.add(ROW_M3_LOADING);\n            rows.add(ROW_PLAYER);\n")
    every("} else if (id == ROW_PLAYER) {\n",
          "} else if (id == ROW_M3_LOADING) {\n"
          "            MaterialGramSettings.toggleFlag(\"m3_loading\");\n"
          "            adapter.notifyItemChanged(position);\n"
          "        } else if (id == ROW_PLAYER) {\n")
    every("id == ROW_PLAYER ||", "id == ROW_PLAYER || id == ROW_M3_LOADING ||")
    every("case ROW_PLAYER:\n", "case ROW_PLAYER:\n                case ROW_M3_LOADING:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_M3_LOADING: toggle(holder, position, R.string.MataM3Loading, R.string.MataM3LoadingSub, R.drawable.mg_icon_appearance, MaterialGramShapes.SUN, MaterialGramSettings.flag(\"m3_loading\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    edit(strings, "</resources>",
         '    <string name="MataM3Loading">Загрузка Material 3</string>\n'
         '    <string name="MataM3LoadingSub">Перетекающие фигуры вместо кружка</string>\n</resources>',
         "loading indicator strings")
    print("MataGram Material 3 loading indicator was applied.")
