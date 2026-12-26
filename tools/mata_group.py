"""Весь Material в одном раскрывающемся блоке на странице «Внешний вид»."""
import re

CELL = r'''package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.util.TypedValue;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.TextView;

import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;
import org.telegram.ui.Components.Switch;

/** The header of the group (switch, counter, arrow) or one of its items (round check mark). */
public class MataGroupCell extends FrameLayout {
    private final TextView title;
    private final Switch master;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private boolean header, checked, open;
    private float check, turn;
    private ValueAnimator animator;
    private int row;

    public MataGroupCell(Context context) {
        super(context);
        setWillNotDraw(false);
        title = new TextView(context);
        title.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16);
        title.setSingleLine(true);
        addView(title, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, LayoutHelper.WRAP_CONTENT, Gravity.CENTER_VERTICAL | Gravity.LEFT, 21, 0, 70, 0));
        master = new Switch(context);
        master.setColors(Theme.key_switchTrack, Theme.key_switchTrackChecked, Theme.key_windowBackgroundWhite, Theme.key_windowBackgroundWhite);
        addView(master, LayoutHelper.createFrame(37, 20, Gravity.CENTER_VERTICAL | Gravity.RIGHT, 0, 0, 21, 0));
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(dp(50), MeasureSpec.EXACTLY));
    }

    public void setHeader(int id, String text, boolean on, boolean expanded) {
        set(id, true, text, on, expanded);
    }

    public void setItem(int id, String text, boolean on) {
        set(id, false, text, on, false);
    }

    private void set(int id, boolean isHeader, String text, boolean on, boolean expanded) {
        final boolean animated = row == id; // the same row again: it was tapped
        row = id;
        header = isHeader;
        checked = on;
        open = expanded;
        title.setText(text);
        title.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        ((LayoutParams) title.getLayoutParams()).leftMargin = dp(header ? 21 : 72);
        title.requestLayout();
        master.setVisibility(header ? VISIBLE : GONE);
        master.setChecked(on, animated);
        if (animator != null) animator.cancel();
        final float checkFrom = check, turnFrom = turn;
        final float checkTo = checked ? 1f : 0f, turnTo = open ? 1f : 0f;
        if (!animated) {
            check = checkTo;
            turn = turnTo;
        } else {
            animator = ValueAnimator.ofFloat(0f, 1f);
            animator.setDuration(200);
            animator.addUpdateListener(a -> {
                final float t = (float) a.getAnimatedValue();
                check = checkFrom + (checkTo - checkFrom) * t;
                turn = turnFrom + (turnTo - turnFrom) * t;
                invalidate();
            });
            animator.start();
        }
        invalidate();
    }

    @Override
    protected void onDraw(Canvas canvas) {
        final float cy = getHeight() / 2f;
        if (header) {
            final float x = dp(21) + Math.min(title.getMeasuredWidth(), getWidth() - dp(110)) + dp(10);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(dp(2));
            paint.setStrokeCap(Paint.Cap.ROUND);
            paint.setColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2));
            canvas.save();
            canvas.rotate(180 * turn, x, cy);
            path.rewind();
            path.moveTo(x - dp(4), cy - dp(2));
            path.lineTo(x, cy + dp(2));
            path.lineTo(x + dp(4), cy - dp(2));
            canvas.drawPath(path, paint);
            canvas.restore();
            return;
        }
        final float x = dp(42);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(dp(2));
        paint.setColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText2));
        canvas.drawCircle(x, cy, dp(9), paint);
        if (check <= 0f) return;
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(Theme.getColor(Theme.key_featuredStickers_addButton));
        canvas.drawCircle(x, cy, dp(10) * check, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setColor(Theme.getColor(Theme.key_featuredStickers_buttonText));
        path.rewind();
        path.moveTo(x - dp(4) * check, cy);
        path.lineTo(x - dp(1) * check, cy + dp(3) * check);
        path.lineTo(x + dp(4.5f) * check, cy - dp(3) * check);
        canvas.drawPath(path, paint);
    }
}
'''

ITEMS = ("Индикаторы загрузки", "Стиль слайдера", "Плеер", "Нижняя панель навигации",
         "Панель ввода", "Голосовые сообщения", "Цвета под обои (Material You)")

METHODS = """
    private static final String[] M3_NAMES = {%s};
    private boolean m3Open;

    // Material You needs Android 12, so the last item is hidden on older phones
    private int m3Count() {
        return android.os.Build.VERSION.SDK_INT >= 31 ? M3_NAMES.length : M3_NAMES.length - 1;
    }

    private boolean m3On(int item) {
        switch (item) {
            case 0: return MaterialGramSettings.flag("m3_loading");
            case 1: return MaterialGramSettings.flag("m3_slider");
            case 2: return MaterialGramSettings.flag("material_player");
            case 3: return MaterialGramSettings.isBottomNavigationEnabled();
            case 4: return MaterialGramSettings.isMaterialInputEnabled();
            case 5: return MaterialGramSettings.isMaterialVoiceEnabled();
            default: return MaterialGramSettings.flag("material_you");
        }
    }

    private void m3Toggle(int item) {
        switch (item) {
            case 0: MaterialGramSettings.toggleFlag("m3_loading"); break;
            case 1: MaterialGramSettings.toggleFlag("m3_slider"); break;
            case 2: MaterialGramSettings.toggleFlag("material_player"); break;
            case 3:
                MaterialGramSettings.setBottomNavigationEnabled(!MaterialGramSettings.isBottomNavigationEnabled());
                updateMainTabs();
                break;
            case 4: MaterialGramSettings.setMaterialInputEnabled(!MaterialGramSettings.isMaterialInputEnabled()); break;
            case 5: MaterialGramSettings.setMaterialVoiceEnabled(!MaterialGramSettings.isMaterialVoiceEnabled()); break;
            default:
                MaterialGramSettings.toggleFlag("material_you");
                MaterialGramSettings.setRestartNeeded(true);
        }
    }

    private int m3Enabled() {
        int on = 0;
        for (int i = 0; i < m3Count(); i++) if (m3On(i)) on++;
        return on;
    }

    private void m3Click(int position, boolean onSwitch) {
        final int id = rows.get(position);
        if (id == ROW_M3_GROUP && !onSwitch) {
            m3Open = !m3Open;
            updateRows();
            adapter.notifyItemChanged(position, ROW_M3_GROUP);
            if (m3Open) {
                adapter.notifyItemRangeInserted(position + 1, m3Count());
            } else {
                adapter.notifyItemRangeRemoved(position + 1, m3Count());
            }
            return;
        }
        final boolean hadRestart = rows.contains(ROW_RESTART);
        if (id == ROW_M3_GROUP) {
            final boolean turnOn = m3Enabled() < m3Count();
            for (int i = 0; i < m3Count(); i++) if (m3On(i) != turnOn) m3Toggle(i);
        } else {
            m3Toggle(id - ROW_M3_GROUP - 1);
        }
        updateRows();
        if (!hadRestart && rows.contains(ROW_RESTART)) {
            adapter.notifyItemInserted(0);
        }
        // the payload keeps the same views, so the switch and the marks animate
        adapter.notifyItemRangeChanged(rows.indexOf(ROW_M3_GROUP), m3Open ? m3Count() + 1 : 1, ROW_M3_GROUP);
    }

    private void m3Bind(MataGroupCell cell, int id) {
        if (id == ROW_M3_GROUP) {
            final int on = m3Enabled();
            cell.setHeader(id, "Material 3  " + on + "/" + m3Count(), on > 0, m3Open);
        } else {
            final int item = id - ROW_M3_GROUP - 1;
            cell.setItem(id, M3_NAMES[item], m3On(item));
        }
    }
""" % ", ".join('"%s"' % name for name in ITEMS)


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataGroupCell.java", CELL)
    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the Material group: " + old.strip())

    # the separate switches leave their old places
    for name in ("NAV_HEADER", "NAV_TOGGLE", "INPUT_TOGGLE", "VOICE_TOGGLE", "MATERIAL_YOU", "M3_LOADING", "M3_SLIDER", "PLAYER"):
        once("            rows.add(ROW_%s);\n" % name, "")
    once("            rows.add(ROW_NAV_INFO);\n",
         "            rows.add(ROW_M3_GROUP);\n"
         "            if (m3Open) {\n"
         "                for (int i = 0; i < m3Count(); i++) rows.add(ROW_M3_GROUP + 1 + i);\n"
         "            }\n"
         "            rows.add(ROW_NAV_INFO);\n")
    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n"
         "    private static final int ROW_M3_GROUP = 160;\n"
         "    private static final int ROW_M3_LAST = ROW_M3_GROUP + %d;\n"
         "    private static final int TYPE_M3 = 20;\n" % len(ITEMS))
    once("    private void updateRows() {\n", METHODS.lstrip("\n") + "\n    private void updateRows() {\n")
    once("listView.setOnItemClickListener((view, position) -> onRowClicked(position));",
         "listView.setOnItemClickListener((view, position, x, y) -> {\n"
         "            if (rows.get(position) == ROW_M3_GROUP && x > view.getWidth() - org.telegram.messenger.AndroidUtilities.dp(80)) {\n"
         "                m3Click(position, true);\n"
         "            } else {\n"
         "                onRowClicked(position);\n"
         "            }\n"
         "        });")
    once("        if (id == ROW_CAT_APPEARANCE) {\n",
         "        if (id >= ROW_M3_GROUP && id <= ROW_M3_LAST) {\n"
         "            m3Click(position, false);\n"
         "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("            } else if (viewType == TYPE_SLIDER) {\n",
         "            } else if (viewType == TYPE_M3) {\n"
         "                view = new MataGroupCell(context);\n"
         "            } else if (viewType == TYPE_SLIDER) {\n")
    once("            switch (id) {\n                case ROW_CATEGORIES_HEADER: header(",
         "            if (id >= ROW_M3_GROUP && id <= ROW_M3_LAST) {\n"
         "                m3Bind((MataGroupCell) holder.itemView, id);\n"
         "                return;\n"
         "            }\n"
         "            switch (id) {\n                case ROW_CATEGORIES_HEADER: header(")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "".join("                case ROW_M3_GROUP + %d:\n" % i for i in range(len(ITEMS) + 1))
         + "                    return TYPE_M3;\n                case ROW_HUB: return TYPE_HUB;\n")
    start = "return (id >= ROW_CONFIRM_STICKER"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    text = text.replace(start, "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST) || (id >= ROW_CONFIRM_STICKER")
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    content = read_text(strings)
    for key, value in (
            ("MaterialGramNavigationInfo", "Нажмите на «Material 3», чтобы выбрать части по отдельности. Переключатель справа включает или выключает всё сразу."),
            ("MaterialGramInputInfo", "Панель ввода и голосовые в стиле Material теперь во «Внешнем виде», в блоке «Material 3».")):
        content, found = re.subn('(<string name="%s">).*?(</string>)' % key, lambda m: m.group(1) + value + m.group(2), content)
        if found != 1:
            fail("String not found: " + key)
    write_text(strings, content)
    print("MataGram Material 3 group was applied.")
