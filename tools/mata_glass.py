"""Liquid Glass: включение, размытие, преломление, толщина и прозрачность стекла."""

GLASS = r'''package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.widget.Toast;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.LiteMode;
import org.telegram.ui.ActionBar.AlertDialog;

public final class MataGlass {
    private static final String[] KEYS = {"glass_refraction", "glass_thickness", "glass_tint"};
    private static final float[][] SCALES = {{0.5f, 1f, 1.5f}, {0.6f, 1f, 1.6f}, {0.6f, 1f, 1.15f}};
    private static final int[] cache = {-1, -1, -1}; // read on every frame

    private MataGlass() {
    }

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("mata_glass", Context.MODE_PRIVATE);
    }

    private static int level(int i) {
        if (cache[i] < 0) cache[i] = prefs().getInt(KEYS[i], 1);
        return cache[i];
    }

    public static float refraction(float value) {
        return value * SCALES[0][level(0)];
    }

    public static int thickness(int value) {
        return Math.max(1, Math.round(value * SCALES[1][level(1)]));
    }

    public static int tint(int color) {
        final int alpha = Math.min(255, Math.round((color >>> 24) * SCALES[2][level(2)]));
        return (color & 0x00ffffff) | (alpha << 24);
    }

    public static boolean navLens() {
        return prefs().getBoolean("nav_lens", false);
    }

    public static String hint() {
        if (Build.VERSION.SDK_INT < 33) return "Нужен Android 13 или новее";
        return LiteMode.isEnabled(LiteMode.FLAG_LIQUID_GLASS) ? "Включено" : "Выключено";
    }

    public static void open(Context context, Runnable changed) {
        final String[] levels = {"Слабо", "Обычно", "Сильно"};
        final String[] tints = {"Прозрачнее", "Обычно", "Плотнее"};
        final CharSequence[] items = {
                (LiteMode.isEnabled(LiteMode.FLAG_LIQUID_GLASS) ? "✓ " : "    ") + "Жидкое стекло",
                (LiteMode.isEnabled(LiteMode.FLAG_CHAT_BLUR) ? "✓ " : "    ") + "Размытие",
                "Преломление: " + levels[level(0)],
                "Толщина стекла: " + levels[level(1)],
                "Прозрачность: " + tints[level(2)],
                (navLens() ? "✓ " : "    ") + "Линза в нижней панели",
        };
        new AlertDialog.Builder(context).setTitle("Liquid Glass").setItems(items, (dialog, which) -> {
            if (which == 0 && Build.VERSION.SDK_INT < 33) {
                Toast.makeText(context, "Нужен Android 13 или новее", Toast.LENGTH_SHORT).show();
            } else if (which == 5) {
                prefs().edit().putBoolean("nav_lens", !navLens()).apply();
            } else if (which < 2) {
                LiteMode.toggleFlag(which == 0 ? LiteMode.FLAG_LIQUID_GLASS : LiteMode.FLAG_CHAT_BLUR);
            } else {
                final int i = which - 2;
                cache[i] = (level(i) + 1) % 3;
                prefs().edit().putInt(KEYS[i], cache[i]).apply();
            }
            changed.run();
            Toast.makeText(context, "Перезапусти приложение", Toast.LENGTH_SHORT).show();
        }).setNegativeButton("Закрыть", null).show();
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataGlass.java", GLASS)
    path = ui / "Components" / "blur3" / "drawable" / "BlurredBackgroundDrawable.java"
    old = ("                    thickness,\n"
           "                    boundProps.liquidIntensity,\n"
           "                    boundProps.liquidIndex,\n"
           "                    backgroundColor,\n")
    new = ("                    org.telegram.ui.MataGlass.thickness(thickness),\n"
           "                    org.telegram.ui.MataGlass.refraction(boundProps.liquidIntensity),\n"
           "                    boundProps.liquidIndex,\n"
           "                    org.telegram.ui.MataGlass.tint(backgroundColor),\n")
    write_text(path, replace_once(read_text(path), old, new, "the liquid glass parameters"))
    add_lens(ui, read_text, write_text, replace_once)
    print("MataGram Liquid Glass settings applied.")


# стеклянная «капля» под пальцем: увеличивает то, что под ней, и растягивается в движении
LENS = '''    private float mataLens, mataStretch, mataLastX;
    private View mataKeepMenu;
    private final Path mataPath = new Path();
    private final Paint mataPaint = new Paint(Paint.ANTI_ALIAS_FLAG);

    public void setMataKeepMenu(View view) {
        mataKeepMenu = view;
    }

    private void mataDrawLens(Canvas canvas) {
        final float x = animatedLongSelectedViewCenterX + animatedLongSelectedViewOffsetX;
        mataLens += ((isInLongPress ? 1f : 0f) - mataLens) * 0.22f;
        final float target = Math.min(1f, Math.abs(x - mataLastX) / dp(24)) * 0.18f;
        mataStretch += (target - mataStretch) * 0.25f;
        mataLastX = x;

        final float w = getInterpolatedWidthByX(x, this) * (1f + 0.08f * mataLens + mataStretch);
        final float h = (getHeight() - getPaddingTop() - getPaddingBottom() + dp(8) * mataLens) * (1f - mataStretch * 0.4f);
        final float cy = getHeight() / 2f;
        final float left = x - w / 2f, top = cy - h / 2f, right = x + w / 2f, bottom = cy + h / 2f;
        mataPath.rewind();
        mataPath.addRoundRect(left, top, right, bottom, h / 2f, h / 2f, Path.Direction.CW);

        canvas.save();
        canvas.clipOutPath(mataPath);
        super.dispatchDraw(canvas);
        canvas.restore();

        canvas.save();
        canvas.clipPath(mataPath);
        canvas.scale(1f + 0.18f * mataLens, 1f + 0.18f * mataLens, x, cy);
        super.dispatchDraw(canvas);
        canvas.restore();

        // блик и цветная кромка, как у стекла
        mataPaint.setStyle(Paint.Style.FILL);
        mataPaint.setShader(new LinearGradient(0, top, 0, bottom,
                new int[]{0x38ffffff, 0x08ffffff, 0x22ffffff}, null, Shader.TileMode.CLAMP));
        canvas.drawPath(mataPath, mataPaint);
        mataPaint.setStyle(Paint.Style.STROKE);
        mataPaint.setStrokeWidth(dp(1.33f));
        mataPaint.setShader(new LinearGradient(left, top, right, bottom,
                new int[]{0xccffffff, 0x3380d8ff, 0x22ffffff, 0x33ff9ecf, 0x99ffffff}, null, Shader.TileMode.CLAMP));
        canvas.drawPath(mataPath, mataPaint);

        if (isInLongPress || mataLens > 0.02f) postInvalidateOnAnimation();
    }

'''


def add_lens(ui, read_text, write_text, replace_once):
    layout = ui / "MainTabsLayout.java"

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    edit(layout, "import android.graphics.Canvas;\n",
         "import android.graphics.Canvas;\nimport android.graphics.LinearGradient;\nimport android.graphics.Shader;\n",
         "the lens imports")
    edit(layout, "    @Override\n    protected void dispatchDraw(@NonNull Canvas canvas) {\n        if (drawCustomSelector) {\n",
         LENS + "    @Override\n    protected void dispatchDraw(@NonNull Canvas canvas) {\n"
         "        if (drawCustomSelector && android.os.Build.VERSION.SDK_INT >= 26 && MataGlass.navLens()) {\n"
         "            mataDrawLens(canvas);\n"
         "            return;\n"
         "        }\n"
         "        if (drawCustomSelector) {\n", "the lens drawing")
    edit(layout, "            return found != null && !tabsWithIgnoreClick.contains(found);\n",
         "            return found != null && (!tabsWithIgnoreClick.contains(found)\n"
         "                    || MataGlass.navLens() && found != mataKeepMenu);\n", "the lens long press")
    edit(layout, "        clickHelper.onTouchEvent(this, ev);\n",
         "        if (ev.getActionMasked() == MotionEvent.ACTION_DOWN) {\n"
         "            final View mataTab = findChildUnder(this, ev.getX(), ev.getY());\n"
         "            if (mataTab != null && mataTab != mataKeepMenu && tabsWithIgnoreClick.contains(mataTab)) {\n"
         "                mataTab.setLongClickable(!MataGlass.navLens()); // при линзе удержание таскает её, а не открывает меню\n"
         "            }\n"
         "        }\n"
         "        clickHelper.onTouchEvent(this, ev);\n", "the tab menus")
    edit(ui / "MainTabsActivity.java", "        tabsView.addTabToIgnoreClick(tabs[INDEX_PROFILE]);\n",
         "        tabsView.addTabToIgnoreClick(tabs[INDEX_PROFILE]);\n        tabsView.setMataKeepMenu(tabs[INDEX_PROFILE]);\n",
         "the account switcher")
