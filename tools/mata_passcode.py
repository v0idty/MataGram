"""Экран пароля в стиле Material 3: клавиши-печеньки и случайные фигуры вместо точек."""

JAVA = r'''package org.telegram.ui;

import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.drawable.Drawable;
import android.os.Build;

import org.telegram.messenger.ApplicationLoader;

import java.util.Random;

public final class MataShape extends Drawable {
    private static final Random RANDOM = new Random();
    // lobes and depth: cookie, clover, flower, triangle, pentagon, burst, soft square, circle
    private static final float[][] SHAPES = {
            {9, .07f}, {4, .17f}, {8, .09f}, {3, .12f}, {5, .08f}, {12, .12f}, {4, -.07f}, {0, 0}};
    private static int last = -1;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final float lobes, depth, size;

    private MataShape(int shape, int color, float size) {
        lobes = SHAPES[shape][0];
        depth = SHAPES[shape][1];
        this.size = size;
        paint.setColor(color);
    }

    // Material You colors from the wallpaper on Android 12+, baseline Material 3 below
    private static int color(String system, int fallback) {
        if (Build.VERSION.SDK_INT >= 31) {
            android.content.res.Resources res = ApplicationLoader.applicationContext.getResources();
            int id = res.getIdentifier(system, "color", "android");
            if (id != 0) return res.getColor(id, null);
        }
        return fallback;
    }

    public static int surface() {
        return color("system_neutral1_900", 0xff141218);
    }

    /** Background of a keypad key; action keys (fingerprint, erase) are brighter. */
    public static Drawable key(boolean action) {
        int color = action ? color("system_accent1_600", 0xff6750a4) : color("system_accent2_700", 0xff4a4458);
        return new MataShape(0, color, 1f);
    }

    /** A random shape for one typed digit, never the same twice in a row. */
    public static Drawable symbol() {
        int shape;
        do {
            shape = RANDOM.nextInt(SHAPES.length);
        } while (shape == last);
        last = shape;
        int[] colors = {color("system_accent1_200", 0xffd0bcff), color("system_accent2_200", 0xffccc2dc),
                color("system_accent3_200", 0xffefb8c8)};
        return new MataShape(shape, colors[RANDOM.nextInt(colors.length)], .5f);
    }

    /** Fingerprint of broken rounded ridges, drawn on a 108 x 108 grid. */
    public static Drawable fingerprint() {
        // ridge radius, then the visible pieces as fractions of its length
        final float[][] ridges = {
                {6, 0, 1}, {13.5f, 0, .66f, .75f, 1}, {21, 0, .2f, .27f, .72f, .8f, 1},
                {28.5f, 0, .34f, .41f, .62f, .69f, 1}, {36, .02f, .17f, .23f, .53f, .59f, .84f, .9f, 1},
                {44, .08f, .2f, .27f, .45f, .52f, .68f, .76f, .9f}};
        final Paint line = new Paint(Paint.ANTI_ALIAS_FLAG);
        line.setColor(0xffffffff);
        line.setStyle(Paint.Style.STROKE);
        line.setStrokeCap(Paint.Cap.ROUND);
        line.setStrokeJoin(Paint.Join.ROUND);
        line.setStrokeWidth(4);
        return new Drawable() {
            @Override
            public void draw(Canvas canvas) {
                canvas.save();
                canvas.translate(getBounds().left, getBounds().top);
                canvas.scale(getBounds().width() / 108f, getBounds().height() / 108f);
                for (float[] ridge : ridges) {
                    float[][] points = ridge(ridge[0]);
                    int count = points.length - 1;
                    for (int i = 1; i < ridge.length; i += 2) {
                        Path piece = new Path();
                        int from = Math.round(ridge[i] * count), to = Math.round(ridge[i + 1] * count);
                        piece.moveTo(points[from][0], points[from][1]);
                        for (int p = from + 1; p <= to; p++) piece.lineTo(points[p][0], points[p][1]);
                        canvas.drawPath(piece, line);
                    }
                }
                canvas.restore();
            }

            @Override
            public int getIntrinsicWidth() {
                return org.telegram.messenger.AndroidUtilities.dp(36);
            }

            @Override
            public int getIntrinsicHeight() {
                return org.telegram.messenger.AndroidUtilities.dp(36);
            }

            @Override
            public void setAlpha(int alpha) {
                line.setAlpha(alpha);
            }

            @Override
            public void setColorFilter(ColorFilter filter) {
                line.setColorFilter(filter);
            }

            @Override
            public int getOpacity() {
                return PixelFormat.TRANSLUCENT;
            }
        };
    }

    // left leg leaning down-left, the arch, right leg; clipped to a circle
    private static float[][] ridge(float r) {
        java.util.ArrayList<float[]> points = new java.util.ArrayList<>();
        for (int i = 0; i <= 140; i++) {
            double x, y;
            if (i < 40) {
                double t = 1 - i / 40.0;
                x = 54 - r - 14 * t * t;
                y = 52 + 44 * t;
            } else if (i <= 100) {
                double a = Math.PI * (1 + (i - 40) / 60.0);
                x = 54 + r * Math.cos(a);
                y = 52 + r * Math.sin(a);
            } else {
                double t = (i - 100) / 40.0;
                x = 54 + r - 5 * t * t;
                y = 52 + 44 * t;
            }
            if (Math.hypot(x - 54, y - 54) <= 48) points.add(new float[]{(float) x, (float) y});
        }
        return points.toArray(new float[0][]);
    }

    @Override
    public void draw(Canvas canvas) {
        final float cx = getBounds().exactCenterX(), cy = getBounds().exactCenterY();
        final float radius = Math.min(getBounds().width(), getBounds().height()) / 2f * size;
        path.rewind();
        for (int i = 0; i < 180; i++) {
            double angle = Math.PI * 2 * i / 180 - Math.PI / 2;
            double r = radius * (1 + depth * Math.cos(lobes * (angle + Math.PI / 2))) / (1 + Math.abs(depth));
            float x = cx + (float) (r * Math.cos(angle)), y = cy + (float) (r * Math.sin(angle));
            if (i == 0) path.moveTo(x, y);
            else path.lineTo(x, y);
        }
        path.close();
        canvas.drawPath(path, paint);
    }

    @Override
    public void setAlpha(int alpha) {
        paint.setAlpha(alpha);
        invalidateSelf();
    }

    @Override
    public void setColorFilter(ColorFilter filter) {
        paint.setColorFilter(filter);
    }

    @Override
    public int getOpacity() {
        return PixelFormat.TRANSLUCENT;
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataShape.java", JAVA)
    screen = ui / "Components" / "PasscodeView.java"
    code = read_text(screen)

    glass = "frameLayout.setBackground(createGlass(frameLayout));"
    if code.count(glass) != 3:
        fail("MataGram: expected three passcode keys, found %d" % code.count(glass))
    # in file order: erase, fingerprint, digits
    for action in ("true", "true", "false"):
        code = code.replace(glass, "frameLayout.setBackground(org.telegram.ui.MataShape.key(%s));" % action, 1)

    head = "            private void drawBackground(Canvas canvas) {\n"
    code = replace_once(code, head, head
                        + "                canvas.drawColor(org.telegram.ui.MataShape.surface());\n"
                        + "                if (true) return;\n", "the passcode background")

    code = replace_once(code, "                textView.setText(DOT);\n", "", "the passcode dot")

    # a new shape every time a digit is typed
    typed = "            textView = dotTextViews.get(newPos);\n            textView.setTranslationX(getXForTextView(newPos));\n"
    code = replace_once(code, typed, typed
                        + "            textView.setBackground(org.telegram.ui.MataShape.symbol());\n", "the typed shape")
    # our own fingerprint icon on the keypad and next to the password field
    code = replace_once(code, "frameLayout.setImage(R.drawable.fingerprint);\n",
                        "frameLayout.setImage(R.drawable.fingerprint);\n"
                        "                frameLayout.imageView.setImageDrawable(org.telegram.ui.MataShape.fingerprint());\n",
                        "the fingerprint key")
    code = replace_once(code, "fingerprintImage.setImageResource(R.drawable.fingerprint);",
                        "fingerprintImage.setImageDrawable(org.telegram.ui.MataShape.fingerprint());", "the fingerprint button")
    write_text(screen, code)
    print("MataGram Material 3 passcode screen was applied.")
