"""Плеер в стиле Material 3: волнистая полоса и крупные кнопки. По умолчанию выключен."""

FLAG = 'org.telegram.ui.MaterialGramSettings.flag("material_player")'

WAVE = r'''package org.telegram.ui.Components;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import org.telegram.messenger.AndroidUtilities;

public final class MataWave {
    private static final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Path path = new Path();

    public static void draw(Canvas canvas, float left, float right, float x, float cy, int color) {
        final float dp = AndroidUtilities.dp(1);
        paint.setStrokeCap(Paint.Cap.ROUND);
        paint.setStrokeWidth(4 * dp);
        paint.setStyle(Paint.Style.STROKE);
        paint.setColor(color);
        path.reset();
        path.moveTo(left, cy);
        for (float i = left; i <= x - 6 * dp; i += 2 * dp) {
            path.lineTo(i, cy + (float) Math.sin((i - left) / (40 * dp) * 2 * Math.PI) * 3 * dp);
        }
        canvas.drawPath(path, paint);
        // the rest of the track is straight and faded
        paint.setAlpha(70);
        if (x + 8 * dp < right) canvas.drawLine(x + 8 * dp, cy, right, cy, paint);
        paint.setColor(color);
        canvas.drawLine(x, cy - 9 * dp, x, cy + 9 * dp, paint);
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    components = ui / "Components"
    write_text(components / "MataWave.java", WAVE)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    # music player: wavy seek bar
    bar = components / "SeekBarView.java"
    edit(bar, "protected void onDraw(Canvas canvas) {",
         "protected void onDraw(Canvas canvas) {\n"
         "        if (mataWave) {\n"
         "            final float from = selectorWidth / 2f, to = getMeasuredWidth() - selectorWidth / 2f;\n"
         "            MataWave.draw(canvas, from, to, from + (to - from) * getProgress(), getMeasuredHeight() / 2f,\n"
         "                    org.telegram.ui.ActionBar.Theme.getColor(org.telegram.ui.ActionBar.Theme.key_player_progress));\n"
         "            return;\n"
         "        }",
         "the music seek bar")
    edit(bar, "    private int thumbX;\n", "    private int thumbX;\n    public boolean mataWave;\n", "the wave switch")

    alert = components / "AudioPlayerAlert.java"
    edit(alert, "        seekBarView.setLineWidth(4);\n",
         "        seekBarView.setLineWidth(4);\n        seekBarView.mataWave = " + FLAG + ";\n",
         "the wave in the music player")

    # music player: rounded buttons
    def round_button(name, radius, fill, icon):
        line = "        bottomView.addView(%s, LayoutHelper.createFrame(48, 48, Gravity.LEFT | Gravity.TOP));\n" % name
        code = ("        if (" + FLAG + ") {\n"
                "            %s.setBackground(Theme.createSimpleSelectorRoundRectDrawable(AndroidUtilities.dp(%d), %s, getThemedColor(Theme.key_listSelector)));\n"
                % (name, radius, fill))
        if icon:
            code += "            %s.setColorFilter(0xffffffff, PorterDuff.Mode.SRC_IN);\n" % name
        edit(alert, line, line + code + "        }\n", "the " + name)

    accent = "getThemedColor(Theme.key_player_progress)"
    soft = "(" + accent + " & 0x00ffffff) | 0x33000000"
    round_button("prevButton", 24, soft, False)
    round_button("playButton", 16, accent, True)
    round_button("nextButton", 24, soft, False)

    # video player: the same wavy seek bar
    video = components / "VideoPlayerSeekBar.java"
    edit(video, "        drawProgressBar(canvas, rect, paint);\n\n        // circle\n",
         "        if (" + FLAG + " && transitionProgress == 0f) {\n"
         "            final float from = horizontalPadding + thumbWidth / 2f;\n"
         "            MataWave.draw(canvas, from, horizontalPadding + width - thumbWidth / 2f, rect.right, rect.centerY(), circleColor);\n"
         "            drawTimestampLabel(canvas);\n"
         "            return;\n"
         "        }\n"
         "        drawProgressBar(canvas, rect, paint);\n\n        // circle\n",
         "the video seek bar")
    # the switch in MataGram settings, off by default
    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def every(old, new):
        nonlocal text
        if old not in text:
            fail("Settings screen anchor not found: " + old)
        text = text.replace(old, new)

    every("    private static final int ROW_VIDEO_WALL = 135;\n",
          "    private static final int ROW_VIDEO_WALL = 135;\n    private static final int ROW_PLAYER = 136;\n")
    # both switches live on the Appearance page, under AMOLED
    every("            rows.add(ROW_VIDEO_WALL);\n", "")
    every("            rows.add(ROW_AMOLED_INFO);\n",
          "            rows.add(ROW_AMOLED_INFO);\n            rows.add(ROW_PLAYER);\n            rows.add(ROW_VIDEO_WALL);\n")
    every("} else if (id == ROW_VIDEO_WALL) {\n",
          "} else if (id == ROW_PLAYER) {\n"
          "            MaterialGramSettings.toggleFlag(\"material_player\");\n"
          "            adapter.notifyItemChanged(position);\n"
          "        } else if (id == ROW_VIDEO_WALL) {\n")
    every("id == ROW_VIDEO_WALL ||", "id == ROW_VIDEO_WALL || id == ROW_PLAYER ||")
    every("case ROW_VIDEO_WALL:\n", "case ROW_VIDEO_WALL:\n                case ROW_PLAYER:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_PLAYER: toggle(holder, position, R.string.MataPlayer, R.string.MataPlayerSub, R.drawable.mg_icon_main, MaterialGramShapes.COOKIE, MaterialGramSettings.flag(\"material_player\")); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    edit(strings, "</resources>",
         '    <string name="MataPlayer">Плеер Material 3</string>\n'
         '    <string name="MataPlayerSub">Волнистая полоса и крупные кнопки</string>\n</resources>',
         "player strings")
    print("MataGram Material 3 player was applied.")
    import mata_badges
    mata_badges.patch(upstream, read_text, write_text, replace_once, fail)
