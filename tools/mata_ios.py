"""Как на iOS: меню со значками справа и пружинные переходы. Оба переключателя по умолчанию выключены."""

IOS = r'''package org.telegram.ui;

import android.view.animation.Interpolator;

public final class MataIos {
    /** Мягкая пружина: быстро разгоняется и плавно садится на место. */
    public static final Interpolator SPRING = t ->
            (float) ((1 - (1 + 9 * t) * Math.exp(-9 * t)) / (1 - 10 * Math.exp(-9)));

    private MataIos() {
    }

    public static boolean menu() {
        return MataFeatures.on("f_ios_menu");
    }

    public static boolean spring() {
        return MataFeatures.on("f_ios_spring");
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataIos.java", IOS)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    layout = ui / "ActionBar" / "ActionBarLayout.java"
    edit(layout, "float duration = preview && open ? 190.0f : 150.0f;",
         "float duration = preview && open ? 190.0f : !preview && org.telegram.ui.MataIos.spring() ? 420.0f : 150.0f;",
         "the transition duration")
    edit(layout, "                    interpolated = decelerateInterpolator.getInterpolation(animationProgress);\n",
         "                    interpolated = (org.telegram.ui.MataIos.spring() ? org.telegram.ui.MataIos.SPRING\n"
         "                            : decelerateInterpolator).getInterpolation(animationProgress);\n",
         "the transition spring")

    # значок справа, как в контекстном меню iOS
    item = ui / "ActionBar" / "ActionBarMenuSubItem.java"
    edit(item, "            imageView.setVisibility(VISIBLE);\n            textView.setPadding(checkViewLeft",
         "            imageView.setVisibility(VISIBLE);\n"
         "            if (checkView == null && !LocaleController.isRTL && org.telegram.ui.MataIos.menu()) {\n"
         "                ((LayoutParams) imageView.getLayoutParams()).gravity = Gravity.CENTER_VERTICAL | Gravity.RIGHT;\n"
         "                textView.setPadding(0, 0, dp(43), 0);\n"
         "                return;\n"
         "            }\n"
         "            textView.setPadding(checkViewLeft", "the menu icon side")

    popup = ui / "ActionBar" / "ActionBarPopupWindow.java"
    edit(popup, "        windowAnimatorSet.setDuration(150 + 16 * visibleCount);\n        windowAnimatorSet.addListener(",
         "        windowAnimatorSet.setDuration(150 + 16 * visibleCount);\n"
         "        if (org.telegram.ui.MataIos.menu()) {\n"
         "            final ValueAnimator pop = ValueAnimator.ofFloat(0, 1);\n"
         "            pop.addUpdateListener(anm -> {\n"
         "                final float s = 0.7f + 0.3f * org.telegram.ui.MataIos.SPRING.getInterpolation((float) anm.getAnimatedValue());\n"
         "                content.setScaleX(s);\n"
         "                content.setScaleY(s);\n"
         "            });\n"
         "            pop.setDuration(380);\n"
         "            pop.start();\n"
         "        }\n"
         "        windowAnimatorSet.addListener(", "the menu pop")
    print("MataGram iOS options applied.")
