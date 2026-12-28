"""Stage 1 of exteraGram-compatible plugins for MataGram (Chaquopy, Python 3.11).

Plugin names follow the public exteraGram SDK (https://github.com/exteraSquad/exteraGram).
"""
import re
import subprocess
import tempfile
from pathlib import Path

CONTROLLER = r'''package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.Utilities;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;

public final class MataPlugins {
    private static boolean started;
    private static org.telegram.messenger.DispatchQueue queue;

    // one background queue for all plugin work, so the interface never waits for Python
    public static synchronized org.telegram.messenger.DispatchQueue queue() {
        if (queue == null) queue = new org.telegram.messenger.DispatchQueue("mataPlugins");
        return queue;
    }

    /** name, version, author, description; null until readMeta has run for this file. */
    public static String[] cachedMeta(File file) {
        String raw = prefs().getString("meta_" + file.getName(), null);
        if (raw == null) return null;
        String[] parts = raw.split("\u001f", -1);
        String stamp = file.lastModified() + ":" + file.length();
        if (parts.length != 5 || !parts[0].equals(stamp)) return null;
        return new String[]{parts[1], parts[2], parts[3], parts[4]};
    }

    public static void readMeta(File file) {
        String values;
        try {
            values = loader().callAttr("read_all_meta", file.getAbsolutePath()).toString();
        } catch (Throwable e) {
            FileLog.e(e);
            values = "\u001f\u001f\u001f";
        }
        prefs().edit().putString("meta_" + file.getName(), file.lastModified() + ":" + file.length() + "\u001f" + values).commit();
    }

    public static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("mata_plugins", Context.MODE_PRIVATE);
    }

    public static File dir() {
        File dir = new File(ApplicationLoader.applicationContext.getFilesDir(), "plugins");
        dir.mkdirs();
        return dir;
    }

    private static final Object PYTHON_LOCK = new Object();

    static PyObject loader() {
        synchronized (PYTHON_LOCK) {
            if (!Python.isStarted()) {
                Python.start(new AndroidPlatform(ApplicationLoader.applicationContext));
            }
        }
        return Python.getInstance().getModule("mata_loader");
    }

    // starts Python ahead of time, so the first switch or install does not pay for it
    public static void warmUp() {
        queue().postRunnable(() -> {
            try {
                loader().callAttr("preload");
            } catch (Throwable e) {
                FileLog.e(e);
            }
        });
    }

    public static void startIfEnabled() {
        if (!prefs().getBoolean("engine", false)) return;
        if (prefs().getBoolean("loading", false)) {
            // the previous start died while loading; one kill by the user or system is not a crash loop
            final int fails = prefs().getInt("fails", 0) + 1;
            prefs().edit().putInt("fails", fails).putBoolean("loading", false).commit();
            if (fails >= 2) {
                final String culprit = prefs().getString("safe_current", "");
                SharedPreferences.Editor editor = prefs().edit().putBoolean("engine", false).putInt("fails", 0)
                        .putBoolean("safe_notice", true).putString("safe_culprit", culprit);
                if (culprit.length() > 0) editor.putBoolean("on_" + culprit, false);
                editor.commit();
                return;
            }
        }
        Utilities.globalQueue.postRunnable(MataPlugins::loadAll);
    }

    public static synchronized void loadAll() {
        if (started) return;
        started = true;
        prefs().edit().putBoolean("loading", true).commit();
        File[] files = dir().listFiles();
        if (files != null) {
            for (File file : files) {
                if (!prefs().getBoolean("on_" + file.getName(), false)) continue;
                prefs().edit().putString("safe_current", file.getName()).commit();
                load(file);
            }
        }
        prefs().edit().putString("safe_current", "").commit();
        // a plugin can also crash the client a few seconds after it has loaded
        Utilities.globalQueue.postRunnable(
                () -> prefs().edit().putBoolean("loading", false).putInt("fails", 0).commit(), 10000);
    }

    /** Tells the person once that safe mode switched the plugins off. */
    public static void showSafeNotice(android.app.Activity activity) {
        if (!prefs().getBoolean("safe_notice", false) || activity.isFinishing()) return;
        final String culprit = prefs().getString("safe_culprit", "");
        prefs().edit().putBoolean("safe_notice", false).apply();
        new org.telegram.ui.ActionBar.AlertDialog.Builder(activity).setTitle("Безопасный режим")
                .setMessage("MataGram два раза подряд упал при запуске, поэтому плагины выключены."
                        + (culprit.length() > 0 ? "\n\nПоследним загружался " + culprit + ", он отключён отдельно." : ""))
                .setPositiveButton("Понятно", null).show();
    }

    /** Returns null on success, otherwise the error text. */
    public static String load(File file) {
        try {
            loader().callAttr("load", file.getAbsolutePath());
            return null;
        } catch (Throwable e) {
            FileLog.e(e);
            return String.valueOf(e.getMessage());
        }
    }

    public static void unload(File file) {
        try {
            loader().callAttr("unload", file.getAbsolutePath());
        } catch (Throwable e) {
            FileLog.e(e);
        }
    }

    public static File install(Uri uri) throws Exception {
        File temp = new File(dir(), "incoming.tmp");
        try (InputStream in = ApplicationLoader.applicationContext.getContentResolver().openInputStream(uri);
             FileOutputStream out = new FileOutputStream(temp)) {
            byte[] buffer = new byte[8192];
            int read, total = 0;
            while ((read = in.read(buffer)) > 0) {
                total += read;
                if (total > 2 * 1024 * 1024) throw new Exception("Файл слишком большой");
                out.write(buffer, 0, read);
            }
        }
        // the id is read without running the plugin and is restricted to safe characters
        String id = loader().callAttr("read_id", temp.getAbsolutePath()).toString();
        File target = new File(dir(), id + ".py");
        unload(target);
        prefs().edit().putBoolean("on_" + target.getName(), false).commit();
        target.delete();
        if (!temp.renameTo(target)) throw new Exception("Не удалось сохранить плагин");
        return target;
    }
}
'''

INSTALL = r'''package org.telegram.ui;

import android.app.Activity;
import android.net.Uri;
import android.view.Gravity;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.FileLog;
import org.telegram.ui.ActionBar.BottomSheet;
import org.telegram.ui.ActionBar.Theme;
import java.io.File;

/** Install sheet for a tapped .plugin file. The plugin code is not run to show it. */
public final class MataPluginInstall {
    // parsed with Python's ast, so multi-line strings in brackets work; the plugin is not run
    private static String meta(File file, String key, String fallback) {
        try {
            String value = MataPlugins.loader().callAttr("read_meta", file.getAbsolutePath(), key).toString();
            return value.isEmpty() ? fallback : value;
        } catch (Throwable e) {
            FileLog.e(e);
            return fallback;
        }
    }

    private static TextView text(Activity activity, String value, int size, int color) {
        TextView view = new TextView(activity);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(Theme.getColor(color));
        view.setGravity(Gravity.CENTER);
        view.setPadding(AndroidUtilities.dp(20), AndroidUtilities.dp(8), AndroidUtilities.dp(20), AndroidUtilities.dp(8));
        return view;
    }

    public static boolean show(Activity activity, File file, String fileName) {
        if (activity == null || fileName == null || !fileName.toLowerCase().endsWith(".plugin")) return false;
        LinearLayout box = new LinearLayout(activity);
        box.setOrientation(LinearLayout.VERTICAL);
        box.addView(text(activity, meta(file, "name", fileName), 22, Theme.key_dialogTextBlack));
        box.addView(text(activity, "Версия " + meta(file, "version", "?") + " • " + meta(file, "author", "автор не указан"), 14, Theme.key_dialogTextGray));
        box.addView(text(activity, meta(file, "description", "Без описания"), 15, Theme.key_dialogTextBlack));
        box.addView(text(activity, "Плагин получает полный доступ к аккаунту: может читать переписку и действовать от твоего имени. Ставь только от тех, кому доверяешь.", 13, Theme.key_text_RedRegular));

        CheckBox enable = new CheckBox(activity);
        enable.setText("Включить после установки");
        enable.setTextColor(Theme.getColor(Theme.key_dialogTextBlack));
        LinearLayout.LayoutParams center = new LinearLayout.LayoutParams(-2, -2);
        center.gravity = Gravity.CENTER_HORIZONTAL;
        box.addView(enable, center);

        TextView button = text(activity, "Установить", 16, Theme.key_featuredStickers_buttonText);
        button.setBackground(Theme.createSimpleSelectorRoundRectDrawable(AndroidUtilities.dp(24), Theme.getColor(Theme.key_featuredStickers_addButton), Theme.getColor(Theme.key_featuredStickers_addButtonPressed)));
        button.setPadding(0, AndroidUtilities.dp(14), 0, AndroidUtilities.dp(14));
        LinearLayout.LayoutParams wide = new LinearLayout.LayoutParams(-1, -2);
        wide.setMargins(AndroidUtilities.dp(16), AndroidUtilities.dp(8), AndroidUtilities.dp(16), AndroidUtilities.dp(16));
        box.addView(button, wide);

        ScrollView scroll = new ScrollView(activity);
        scroll.addView(box);
        BottomSheet.Builder builder = new BottomSheet.Builder(activity);
        builder.setCustomView(scroll);
        BottomSheet sheet = builder.create();
        button.setOnClickListener(v -> {
            try {
                File target = MataPlugins.install(Uri.fromFile(file));
                String result = "Плагин установлен";
                if (enable.isChecked()) {
                    MataPlugins.prefs().edit().putBoolean("engine", true).putBoolean("loading", true).commit();
                    final android.content.Context app = activity.getApplicationContext();
                    MataPlugins.queue().postRunnable(() -> {
                        String error = MataPlugins.load(target);
                        MataPlugins.prefs().edit().putBoolean("loading", false).putBoolean("on_" + target.getName(), error == null).commit();
                        AndroidUtilities.runOnUIThread(() -> Toast.makeText(app, error == null ? "Плагин запущен" : "Установлен, но не запустился: " + error, Toast.LENGTH_LONG).show());
                    });
                    result = "Плагин установлен, запускается…";
                }
                Toast.makeText(activity, result, Toast.LENGTH_LONG).show();
                sheet.dismiss();
            } catch (Exception e) {
                FileLog.e(e);
                Toast.makeText(activity, "Не удалось установить: " + e.getMessage(), Toast.LENGTH_LONG).show();
            }
        });
        sheet.show();
        return true;
    }
}
'''

SCREEN = r'''package org.telegram.ui;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.R;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Cells.TextSettingsCell;
import java.io.File;

public class MataPluginsActivity extends BaseFragment {
    private static final int PICK = 7311;
    private LinearLayout list;
    private static final java.util.HashSet<String> busy = new java.util.HashSet<>();
    private boolean reading;

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle("Плагины");
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
            }
        });
        ScrollView scroll = new ScrollView(context);
        scroll.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        list = new LinearLayout(context);
        list.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(list);
        fragmentView = scroll;
        fill();
        return fragmentView;
    }

    private void fill() {
        Context context = list.getContext();
        list.removeAllViews();
        final boolean engine = MataPlugins.prefs().getBoolean("engine", false);

        TextCheckCell main = new TextCheckCell(context);
        header(context, "Плагины");
        main.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        main.setTextAndCheck("Движок плагинов (бета)", engine, true);
        main.setOnClickListener(v -> {
            if (engine) {
                MataPlugins.prefs().edit().putBoolean("engine", false).commit();
                message("Движок выключится после перезапуска приложения.");
                fill();
            } else {
                confirm("Плагин получает доступ ко всему аккаунту: может читать переписку и действовать от твоего имени. Ставь только те, чьему автору доверяешь.", () -> {
                    MataPlugins.prefs().edit().putBoolean("engine", true).commit();
                    MataPlugins.startIfEnabled();
                    fill();
                });
            }
        });
        list.addView(main);
        if (!engine) return;
        MataPlugins.warmUp();

        TextSettingsCell add = new TextSettingsCell(context);
        add.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        add.setText("Установить из файла", true);
        add.setOnClickListener(v -> {
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("*/*");
            startActivityForResult(intent, PICK);
        });
        list.addView(add);

        File[] files = MataPlugins.dir().listFiles((d, name) -> name.endsWith(".py"));
        if (files == null) return;
        dashboard(context, files);
        search(context);
        for (File file : files) card(context, file);
        readMissing(files);
    }

    private void readMissing(File[] files) {
        if (reading) return;
        final java.util.ArrayList<File> missing = new java.util.ArrayList<>();
        for (File file : files) {
            if (MataPlugins.cachedMeta(file) == null) missing.add(file);
        }
        if (missing.isEmpty()) return;
        reading = true;
        MataPlugins.queue().postRunnable(() -> {
            for (File file : missing) MataPlugins.readMeta(file);
            AndroidUtilities.runOnUIThread(() -> {
                reading = false;
                fill();
            });
        });
    }

    private void toggle(File file, boolean on) {
        if (!busy.add(file.getName())) return;
        fill();
        MataPlugins.queue().postRunnable(() -> {
            String error = null;
            if (on) {
                MataPlugins.unload(file);
            } else {
                error = MataPlugins.load(file);
            }
            if (error == null) MataPlugins.prefs().edit().putBoolean("on_" + file.getName(), !on).commit();
            final String failed = error;
            AndroidUtilities.runOnUIThread(() -> {
                busy.remove(file.getName());
                fill();
                if (failed != null && getParentActivity() != null) message("Плагин не запустился:\n" + failed);
            });
        });
    }

    private LinearLayout panel(Context context) {
        LinearLayout panel = new LinearLayout(context);
        panel.setBackground(Theme.createRoundRectDrawable(AndroidUtilities.dp(18), Theme.getColor(Theme.key_windowBackgroundWhite)));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.setMargins(AndroidUtilities.dp(12), AndroidUtilities.dp(10), AndroidUtilities.dp(12), 0);
        list.addView(panel, params);
        return panel;
    }

    private TextView mono(Context context, String value, int size, int color) {
        TextView view = new TextView(context);
        view.setText(value);
        view.setTextSize(size);
        view.setTypeface(android.graphics.Typeface.MONOSPACE, android.graphics.Typeface.BOLD);
        view.setTextColor(Theme.getColor(color));
        view.setGravity(android.view.Gravity.CENTER);
        return view;
    }

    // installed / active / errors-free counters in a terminal style
    private void dashboard(Context context, File[] files) {
        int active = 0;
        for (File file : files) {
            if (MataPlugins.prefs().getBoolean("on_" + file.getName(), false)) active++;
        }
        LinearLayout panel = panel(context);
        panel.setPadding(0, AndroidUtilities.dp(14), 0, AndroidUtilities.dp(14));
        String[][] stats = {{String.valueOf(files.length), "установлено"}, {String.valueOf(active), "активно"},
                {String.valueOf(files.length - active), "выключено"}};
        for (String[] stat : stats) {
            LinearLayout column = new LinearLayout(context);
            column.setOrientation(LinearLayout.VERTICAL);
            column.addView(mono(context, stat[0], 26, Theme.key_windowBackgroundWhiteBlueText));
            column.addView(mono(context, stat[1], 11, Theme.key_windowBackgroundWhiteGrayText));
            panel.addView(column, new LinearLayout.LayoutParams(0, -2, 1f));
        }
    }

    private void search(Context context) {
        android.widget.EditText field = new android.widget.EditText(context);
        field.setHint("Поиск плагинов");
        field.setSingleLine(true);
        field.setTextSize(15);
        field.setBackground(null);
        field.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        field.setHintTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText));
        field.setPadding(AndroidUtilities.dp(18), AndroidUtilities.dp(12), AndroidUtilities.dp(18), AndroidUtilities.dp(12));
        panel(context).addView(field, new LinearLayout.LayoutParams(-1, -2));
        field.addTextChangedListener(new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            public void onTextChanged(CharSequence s, int start, int before, int count) {}
            public void afterTextChanged(android.text.Editable s) {
                String query = s.toString().trim().toLowerCase();
                for (int i = 0; i < list.getChildCount(); i++) {
                    View child = list.getChildAt(i);
                    if (child.getTag() instanceof String) {
                        child.setVisibility(((String) child.getTag()).contains(query) ? View.VISIBLE : View.GONE);
                    }
                }
            }
        });
    }

    private void header(Context context, String title) {
        HeaderCell cell = new HeaderCell(context);
        cell.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        cell.setText(title);
        list.addView(cell);
    }

    private static String or(String[] meta, int index, String fallback) {
        return meta == null || meta[index].isEmpty() ? fallback : meta[index];
    }

    private void card(Context context, File file) {
        final boolean on = MataPlugins.prefs().getBoolean("on_" + file.getName(), false);
        final String[] meta = MataPlugins.cachedMeta(file);
        final String name = or(meta, 0, file.getName().replace(".py", ""));
        final boolean working = busy.contains(file.getName());

        LinearLayout card = new LinearLayout(context);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(Theme.createRoundRectDrawable(AndroidUtilities.dp(18), Theme.getColor(Theme.key_windowBackgroundWhite)));

        TextCheckCell title = new TextCheckCell(context);
        title.setTextAndValueAndCheck(name, "Версия " + or(meta, 1, "?") + " • " + or(meta, 2, "автор не указан"), on, true, false);
        title.setOnClickListener(v -> toggle(file, on));
        card.setTag((name + " " + file.getName()).toLowerCase());

        LinearLayout top = new LinearLayout(context);
        top.setGravity(android.view.Gravity.CENTER_VERTICAL);
        TextView icon = mono(context, name.substring(0, name.offsetByCodePoints(0, 1)).toUpperCase(), 18, Theme.key_featuredStickers_buttonText);
        int[] colors = {0xFF4C8DF6, 0xFF35B37E, 0xFFE5679A, 0xFF9B72F2, 0xFFEF8E3B, 0xFF22A7B8};
        icon.setTextColor(0xFFFFFFFF);
        icon.setBackground(Theme.createRoundRectDrawable(AndroidUtilities.dp(14), colors[(file.getName().hashCode() & 0x7fffffff) % colors.length]));
        LinearLayout.LayoutParams iconParams = new LinearLayout.LayoutParams(AndroidUtilities.dp(44), AndroidUtilities.dp(44));
        iconParams.leftMargin = AndroidUtilities.dp(14);
        top.addView(icon, iconParams);
        top.addView(title, new LinearLayout.LayoutParams(0, -2, 1f));
        card.addView(top);

        TextView status = mono(context, working ? (on ? "◌ ВЫКЛЮЧАЕТСЯ…" : "◌ ЗАПУСКАЕТСЯ…") : on ? "● РАБОТАЕТ" : "○ ВЫКЛЮЧЕН", 11,
                on ? Theme.key_windowBackgroundWhiteGreenText : Theme.key_windowBackgroundWhiteGrayText);
        status.setGravity(android.view.Gravity.LEFT);
        status.setPadding(AndroidUtilities.dp(21), 0, AndroidUtilities.dp(21), AndroidUtilities.dp(4));
        card.addView(status);

        TextView about = new TextView(context);
        about.setText(or(meta, 3, meta == null ? "Читаю описание…" : "Без описания"));
        about.setTextSize(14);
        about.setMaxLines(3);
        about.setEllipsize(android.text.TextUtils.TruncateAt.END);
        about.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText));
        about.setPadding(AndroidUtilities.dp(21), 0, AndroidUtilities.dp(21), AndroidUtilities.dp(8));
        card.addView(about);

        LinearLayout actions = new LinearLayout(context);
        actions.setPadding(AndroidUtilities.dp(9), 0, AndroidUtilities.dp(9), AndroidUtilities.dp(6));
        if (on) {
            action(context, actions, "Настройки", Theme.key_windowBackgroundWhiteBlueText, () -> presentFragment(new MataPluginSettingsActivity(file)));
        }
        action(context, actions, "Лог", Theme.key_windowBackgroundWhiteBlueText, () -> {
            try {
                AndroidUtilities.addToClipboard(MataPlugins.loader().callAttr("report_text", file.getAbsolutePath()).toString());
                message("Лог скопирован в буфер обмена");
            } catch (Throwable e) {
                message("Не удалось собрать лог: " + e.getMessage());
            }
        });
        action(context, actions, "Удалить", Theme.key_text_RedRegular, () -> remove(file, name));
        card.addView(actions);

        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.setMargins(AndroidUtilities.dp(12), AndroidUtilities.dp(10), AndroidUtilities.dp(12), 0);
        list.addView(card, params);
    }

    private void action(Context context, LinearLayout row, String label, int color, Runnable run) {
        TextView button = new TextView(context);
        button.setText(label);
        button.setTextSize(15);
        button.setTypeface(AndroidUtilities.bold());
        button.setTextColor(Theme.getColor(color));
        button.setPadding(AndroidUtilities.dp(12), AndroidUtilities.dp(10), AndroidUtilities.dp(12), AndroidUtilities.dp(10));
        button.setOnClickListener(v -> run.run());
        row.addView(button);
    }

    private void remove(File file, String name) {
        showDialog(new AlertDialog.Builder(getParentActivity()).setTitle("Удалить плагин").setMessage("Удалить «" + name + "»?")
                .setPositiveButton("Удалить", (d, w) -> {
                    MataPlugins.unload(file);
                    MataPlugins.prefs().edit().remove("on_" + file.getName()).remove("meta_" + file.getName()).commit();
                    file.delete();
                    fill();
                })
                .setNegativeButton("Отмена", null).create());
    }

    private void message(String text) {
        showDialog(new AlertDialog.Builder(getParentActivity()).setTitle("Плагины").setMessage(text)
                .setPositiveButton("OK", null).create());
    }

    private void confirm(String text, Runnable action) {
        showDialog(new AlertDialog.Builder(getParentActivity()).setTitle("Внимание").setMessage(text)
                .setPositiveButton("Включить", (d, w) -> action.run())
                .setNegativeButton("Отмена", null).create());
    }

    @Override
    public void onActivityResultFragment(int requestCode, int resultCode, Intent data) {
        if (requestCode != PICK || resultCode != Activity.RESULT_OK || data == null) return;
        try {
            MataPlugins.install(data.getData());
            fill();
        } catch (Exception e) {
            message("Не удалось установить: " + e.getMessage());
        }
    }
}
'''

HOOK = r'''package org.telegram.ui;

import com.chaquo.python.PyObject;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import org.telegram.messenger.FileLog;
import java.lang.reflect.Method;
import java.util.ArrayList;

public final class MataHook extends XC_MethodHook {
    private final PyObject target;

    private MataHook(PyObject target) {
        this.target = target;
    }

    @Override
    protected void beforeHookedMethod(MethodHookParam param) {
        call("before_hooked_method", param);
    }

    @Override
    protected void afterHookedMethod(MethodHookParam param) {
        call("after_hooked_method", param);
    }

    private void call(String name, MethodHookParam param) {
        try {
            target.callAttr(name, param);
        } catch (Throwable e) {
            FileLog.e(e);
        }
    }

    public static XC_MethodHook.Unhook hook(Object member, PyObject target) {
        return XposedBridge.hookMethod((java.lang.reflect.Member) member, new MataHook(target));
    }

    public static Object[] hookAll(Class<?> type, String name, PyObject target) {
        ArrayList<Object> result = new ArrayList<>();
        for (Method method : type.getDeclaredMethods()) {
            if (method.getName().equals(name)) result.add(hook(method, target));
        }
        return result.toArray();
    }
}
'''

SETTINGS = r'''package org.telegram.ui;

import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import com.chaquo.python.PyObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.Cells.ShadowSectionCell;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Cells.TextDetailSettingsCell;
import org.telegram.ui.Cells.TextInfoPrivacyCell;
import java.io.File;
import java.util.List;

public class MataPluginSettingsActivity extends BaseFragment {
    private final File file;
    private LinearLayout list;

    public MataPluginSettingsActivity(File file) {
        this.file = file;
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle(file.getName().replace(".py", ""));
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
            }
        });
        ScrollView scroll = new ScrollView(context);
        scroll.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        list = new LinearLayout(context);
        list.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(list);
        fragmentView = scroll;
        fill();
        return fragmentView;
    }

    private static String text(PyObject item, String key) {
        PyObject value = item.callAttr("get", key);
        return value == null ? "" : value.toString();
    }

    private void fill() {
        Context context = list.getContext();
        list.removeAllViews();
        try {
            List<PyObject> items = MataPlugins.loader().callAttr("settings", file.getAbsolutePath()).asList();
            for (int i = 0; i < items.size(); i++) add(context, items.get(i), i);
        } catch (Throwable e) {
            FileLog.e(e);
            HeaderCell error = new HeaderCell(context);
            error.setText("Ошибка настроек: " + e.getMessage());
            list.addView(error);
        }
    }

    // plugins call this to redraw the screen after changing their settings
    public void reloadSettings() {
        if (list != null) AndroidUtilities.runOnUIThread(this::fill);
    }

    private void add(Context context, PyObject item, int index) {
        String type = text(item, "type");
        View view;
        String iconName = text(item, "icon");
        int icon = iconName.isEmpty() ? 0 : context.getResources().getIdentifier(iconName, "drawable", context.getPackageName());
        if (type.equals("divider")) {
            if (text(item, "text").isEmpty()) {
                list.addView(new ShadowSectionCell(context));
            } else {
                TextInfoPrivacyCell info = new TextInfoPrivacyCell(context);
                info.setText(text(item, "text"));
                list.addView(info);
            }
            return;
        } else if (type.equals("header")) {
            HeaderCell cell = new HeaderCell(context);
            cell.setText(text(item, "text"));
            view = cell;
        } else if (type.equals("switch")) {
            TextCheckCell cell = new TextCheckCell(context);
            boolean on = item.callAttr("get", "value").toBoolean();
            if (text(item, "subtext").isEmpty()) {
                cell.setTextAndCheck(text(item, "text"), on, true);
            } else {
                cell.setTextAndValueAndCheck(text(item, "text"), text(item, "subtext"), on, true, true);
            }
            cell.setOnClickListener(v -> set(index, !on));
            view = cell;
        } else if (type.equals("custom")) {
            try {
                PyObject made = MataPlugins.loader().callAttr("custom_view", file.getAbsolutePath(), index, context);
                View custom = made == null ? null : made.toJava(View.class);
                if (custom == null) return;
                if (custom.getParent() instanceof android.view.ViewGroup) {
                    ((android.view.ViewGroup) custom.getParent()).removeView(custom);
                }
                if (item.callAttr("get", "on_click") != null) {
                    custom.setOnClickListener(v -> {
                        try {
                            MataPlugins.loader().callAttr("click", file.getAbsolutePath(), index, v);
                        } catch (Throwable e) {
                            FileLog.e(e);
                        }
                    });
                }
                list.addView(custom);
            } catch (Throwable e) {
                FileLog.e(e);
            }
            return;
        } else if (type.equals("slider")) {
            android.widget.LinearLayout box = new android.widget.LinearLayout(context);
            box.setOrientation(android.widget.LinearLayout.VERTICAL);
            box.setPadding(AndroidUtilities.dp(21), AndroidUtilities.dp(12), AndroidUtilities.dp(21), AndroidUtilities.dp(12));
            android.widget.TextView label = new android.widget.TextView(context);
            label.setTextSize(16);
            label.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
            float min = item.callAttr("get", "min").toFloat();
            float max = item.callAttr("get", "max").toFloat();
            float given = item.callAttr("get", "step").toFloat();
            float step = given > 0 ? given : 1;
            float current = item.callAttr("get", "value").toFloat();
            boolean whole = step == Math.floor(step) && min == Math.floor(min);
            String title = text(item, "text");
            android.widget.SeekBar bar = new android.widget.SeekBar(context);
            bar.setMax(Math.max(1, Math.round((max - min) / step)));
            bar.setProgress(Math.round((current - min) / step));
            label.setText(title + ": " + (whole ? String.valueOf(Math.round(current)) : String.valueOf(current)));
            bar.setOnSeekBarChangeListener(new android.widget.SeekBar.OnSeekBarChangeListener() {
                @Override
                public void onProgressChanged(android.widget.SeekBar seek, int progress, boolean fromUser) {
                    float value = min + progress * step;
                    label.setText(title + ": " + (whole ? String.valueOf(Math.round(value)) : String.valueOf(value)));
                }

                @Override
                public void onStartTrackingTouch(android.widget.SeekBar seek) {
                }

                @Override
                public void onStopTrackingTouch(android.widget.SeekBar seek) {
                    float value = min + seek.getProgress() * step;
                    if (whole) set(index, Math.round(value));
                    else set(index, value);
                }
            });
            box.addView(label);
            box.addView(bar);
            view = box;
        } else {
            TextDetailSettingsCell cell = new TextDetailSettingsCell(context);
            cell.setMultilineDetail(true);
            if (type.equals("selector")) {
                List<PyObject> options = item.callAttr("get", "items").asList();
                CharSequence[] names = new CharSequence[options.size()];
                for (int i = 0; i < names.length; i++) names[i] = options.get(i).toString();
                int current = item.callAttr("get", "value").toInt();
                CharSequence chosen = current >= 0 && current < names.length ? names[current] : "";
                if (icon != 0) {
                    cell.setTextAndValueAndIcon(text(item, "text"), chosen, icon, true);
                } else {
                    cell.setTextAndValue(text(item, "text"), chosen, true);
                }
                cell.setOnClickListener(v -> showDialog(new AlertDialog.Builder(getParentActivity())
                        .setTitle(text(item, "text"))
                        .setItems(names, (d, which) -> set(index, which))
                        .create()));
            } else {
                if (icon != 0) {
                    cell.setTextAndValueAndIcon(text(item, "text"), text(item, "subtext"), icon, true);
                } else {
                    cell.setTextAndValue(text(item, "text"), text(item, "subtext"), true);
                }
                cell.setOnClickListener(v -> {
                    try {
                        MataPlugins.loader().callAttr("click", file.getAbsolutePath(), index, v);
                    } catch (Throwable e) {
                        FileLog.e(e);
                    }
                });
            }
            view = cell;
        }
        view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        list.addView(view);
    }

    private void set(int index, Object value) {
        try {
            MataPlugins.loader().callAttr("set_value", file.getAbsolutePath(), index, value);
        } catch (Throwable e) {
            FileLog.e(e);
        }
        fill();
    }
}
'''

SDK = {
'android_utils.py': '''from java import dynamic_proxy, jclass

_Runnable = jclass("java.lang.Runnable")


class _Run(dynamic_proxy(_Runnable)):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def run(self):
        try:
            self.func()
        except Exception as error:
            log(error)


def run_on_ui_thread(func, delay=0):
    jclass("org.telegram.messenger.AndroidUtilities").runOnUIThread(_Run(func), int(delay))


def log(message):
    jclass("android.util.Log").d("MataPlugin", str(message))
''',
'client_utils.py': '''from java import jclass


def get_last_fragment():
    return jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()
''',
'hook_utils.py': '''from java import jclass


def find_class(name):
    try:
        return jclass(name)
    except Exception:
        return None
''',
'ui/__init__.py': '',
'ui/settings.py': '''def _item(kind, values):
    values["type"] = kind
    return values


def Header(text):
    return _item("header", {"text": text})


def Divider(text=None):
    return _item("divider", {"text": text or ""})


def Switch(key, text, default, subtext=None, on_change=None, **extra):
    return _item("switch", dict(extra, key=key, text=text, default=default, subtext=subtext or "", on_change=on_change))


def Selector(key, text, default, items, on_change=None, **extra):
    return _item("selector", dict(extra, key=key, text=text, default=default, items=items, on_change=on_change))


def Text(text, subtext=None, on_click=None, **extra):
    return _item("text", dict(extra, text=text, subtext=subtext or "", on_click=on_click))
''',
'ui/alert.py': '''from java import dynamic_proxy, jclass

_AlertDialog = jclass("org.telegram.ui.ActionBar.AlertDialog")


class _Click(dynamic_proxy(_AlertDialog.OnButtonClickListener)):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def onClick(self, dialog, which):
        if self.func is not None:
            self.func(dialog, which)


class AlertDialogBuilder:
    def __init__(self, context):
        self.builder = jclass("org.telegram.ui.ActionBar.AlertDialog$Builder")(context)

    def set_title(self, title):
        self.builder.setTitle(title)
        return self

    def set_message(self, message):
        self.builder.setMessage(message)
        return self

    def set_positive_button(self, text, on_click=None):
        self.builder.setPositiveButton(text, _Click(on_click))
        return self

    def set_negative_button(self, text, on_click=None):
        self.builder.setNegativeButton(text, _Click(on_click))
        return self

    def set_neutral_button(self, text, on_click=None):
        self.builder.setNeutralButton(text, _Click(on_click))
        return self

    def show(self):
        self.builder.show()
        return self
''',
}

LOADER = '''import ast
import importlib.util
import os
import re
import sys

from base_plugin import BasePlugin

_loaded = {}
_shown = {}
_ids = {}


def preload():
    # common SDK modules are imported before the first plugin asks for them
    for module in ("android_utils", "client_utils", "hook_utils", "ui.settings", "ui.alert", "ui.bulletin", "requests"):
        try:
            importlib.import_module(module)
        except Exception:
            pass


def read_id(path):
    # one start asks for the id several times; parse the file only once
    info = os.stat(path)
    key = (path, info.st_mtime_ns, info.st_size)
    if key not in _ids:
        _ids[key] = _parse_id(path)
    return _ids[key]


def _parse_id(path):
    with open(path, encoding="utf-8") as source:
        tree = ast.parse(source.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "__id__" for t in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,31}", value):
                return value
    raise ValueError("В файле нет правильного __id__")


def read_meta(path, key):
    with open(path, encoding="utf-8") as source:
        tree = ast.parse(source.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "__" + key + "__" for t in node.targets):
            try:
                return str(ast.literal_eval(node.value))
            except ValueError:
                return ""
    return ""


def read_all_meta(path):
    with open(path, encoding="utf-8") as source:
        tree = ast.parse(source.read())
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                key = getattr(target, "id", None)
                if key in ("__name__", "__version__", "__author__", "__description__"):
                    try:
                        found[key] = str(ast.literal_eval(node.value)).replace(chr(31), " ")
                    except ValueError:
                        pass
    return chr(31).join(found.get("__%s__" % key, "") for key in ("name", "version", "author", "description"))


def load(path):
    if path in _loaded:
        return
    name = "mata_plugin_" + read_id(path).replace("-", "_")
    # the scope lets extera_utils.lifecycle cancel the plugin's callbacks on unload
    from extera_utils import lifecycle
    lifecycle.begin(read_id(path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    for value in vars(module).values():
        if isinstance(value, type) and issubclass(value, BasePlugin) and value is not BasePlugin:
            plugin = value()
            plugin.id = read_id(path)
            try:
                plugin.on_plugin_load()
            except Exception:
                plugin.unhook_all()
                raise
            _loaded[path] = plugin
            return
    raise ValueError("В плагине нет класса BasePlugin")


def unload(path):
    plugin = _loaded.pop(path, None)
    if plugin is not None:
        try:
            plugin.on_plugin_unload()
        finally:
            plugin.unhook_all()
            from extera_utils import lifecycle
            lifecycle.stop(plugin.id)


def settings(path):
    plugin = _loaded[path]
    items = plugin.create_settings()
    for item in items:
        if "key" in item:
            item["value"] = plugin.get_setting(item["key"], item["default"])
    _shown[path] = items
    return items


def set_value(path, index, value):
    item = _shown[path][index]
    _loaded[path].set_setting(item["key"], value)
    if item["on_change"] is not None:
        item["on_change"](value)


def click(path, index, view):
    action = _shown[path][index].get("on_click")
    if action is not None:
        action(view)
'''

BASE_PLUGIN = '''from java import jclass


class MethodHook:
    def before_hooked_method(self, param):
        pass

    def after_hooked_method(self, param):
        pass


class BasePlugin:
    id = ""

    def on_plugin_load(self):
        pass

    def create_settings(self):
        return []

    def hook_method(self, method, hook):
        unhook = jclass("org.telegram.ui.MataHook").hook(method, hook)
        self._hooks().append(unhook)
        return unhook

    def hook_all_methods(self, target, name, hook):
        unhooks = list(jclass("org.telegram.ui.MataHook").hookAll(target, name, hook))
        self._hooks().extend(unhooks)
        return unhooks

    def unhook_method(self, unhook):
        unhook.unhook()
        if unhook in self._hooks():
            self._hooks().remove(unhook)

    def _hooks(self):
        return self.__dict__.setdefault("_mata_hooks", [])

    def unhook_all(self):
        for unhook in list(self._hooks()):
            self.unhook_method(unhook)

    def on_plugin_unload(self):
        pass

    def log(self, message):
        jclass("org.telegram.messenger.FileLog").d("[plugin %s] %s" % (self.id, message))

    def _prefs(self):
        context = jclass("org.telegram.messenger.ApplicationLoader").applicationContext
        return context.getSharedPreferences("mata_plugin_" + self.id, 0)

    def get_setting(self, key, default=None):
        raw = self._prefs().getString(key, None)
        if raw is None:
            return default
        import json
        return json.loads(raw)

    def set_setting(self, key, value):
        import json
        self._prefs().edit().putString(key, json.dumps(value)).apply()
'''


EXTRA = {
'base_plugin.py': r'''

class MenuItemType:
    MESSAGE_CONTEXT_MENU = "message"
    CHAT_ACTION_MENU = "chat"
    DRAWER_MENU = "drawer"
    PROFILE_ACTION_MENU = "profile"


class MenuItemData:
    def __init__(self, menu_type=None, text="", on_click=None, **extra):
        self.menu_type, self.text, self.on_click = menu_type, text, on_click
        self.__dict__.update(extra)


class AppEvent:
    START = "start"
    STOP = "stop"
    PAUSE = "pause"
    RESUME = "resume"


class HookStrategy:
    DEFAULT = 0
    CANCEL = 1
    MODIFY = 2
    MODIFY_FINAL = 3


class HookResult:
    def __init__(self, strategy=0, params=None, **extra):
        self.strategy, self.params = strategy, params
        self.__dict__.update(extra)


class _Safe:
    def __init__(self, plugin, hook):
        self.plugin, self.hook = plugin, hook

    def _run(self, name, param):
        action = getattr(self.hook, name, None)
        if action is None:
            return
        try:
            action(param)
        except Exception as error:
            self.plugin.report(error)

    def before_hooked_method(self, param):
        self._run("before_hooked_method", param)

    def after_hooked_method(self, param):
        self._run("after_hooked_method", param)


def _report(self, error):
    errors = self.__dict__.setdefault("errors", [])
    text = "%s: %s" % (type(error).__name__, error)
    if text not in errors:
        errors.append(text)
    self.log(text)


_hook_method = BasePlugin.hook_method
_hook_all = BasePlugin.hook_all_methods


def _add_menu_item(self, item):
    items = self.__dict__.setdefault("_menu", {})
    _menu_counter[0] += 1
    number = _menu_counter[0]
    items[number] = item
    if "_menu_hooked" not in self.__dict__:
        self._menu_hooked = True
        _install_menu_hooks(self, items)
    return number


def _remove_menu_item(self, number):
    self.__dict__.get("_menu", {}).pop(number, None)


_menu_counter = [910000]


def _install_menu_hooks(plugin, items):
    from java import jint
    from hook_utils import get_private_field
    chat_class = jclass("org.telegram.ui.ChatActivity")

    def of_type(kind):
        return [(n, i) for n, i in list(items.items()) if i.menu_type == kind]

    def context(chat, message=None):
        return {
            "fragment": chat,
            "context": chat.getParentActivity(),
            "account": chat.getCurrentAccount(),
            "dialog_id": chat.getDialogId(),
            "message": message,
            "user": chat.getCurrentUser(),
            "chat": chat.getCurrentChat(),
        }

    class Fill:
        def after_hooked_method(self, param):
            icon = jclass("org.telegram.messenger.R$drawable").msg_info
            integer = jclass("java.lang.Integer")
            for number, item in of_type(MenuItemType.MESSAGE_CONTEXT_MENU):
                param.args[1].add(integer.valueOf(icon))
                param.args[2].add(jclass("java.lang.String")(str(item.text)))
                param.args[3].add(integer.valueOf(number))

    class Selected:
        def before_hooked_method(self, param):
            item = items.get(int(param.args[0]))
            if item is not None:
                chat = param.thisObject
                item.on_click(context(chat, get_private_field(chat, "selectedObject")))

    class Header:
        def after_hooked_method(self, param):
            header = get_private_field(param.thisObject, "headerItem")
            if header is None:
                return
            icon = jclass("org.telegram.messenger.R$drawable").msg_info
            for number, item in of_type(MenuItemType.CHAT_ACTION_MENU):
                header.lazilyAddSubItem(jint(number), jint(icon), jclass("java.lang.String")(str(item.text)))

    class Click:
        def before_hooked_method(self, param):
            item = items.get(int(param.args[0]))
            if item is None:
                return
            chat = jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()
            item.on_click(context(chat))
            param.setResult(None)

    plugin.hook_all_methods(chat_class, "fillMessageMenu", Fill())
    plugin.hook_all_methods(chat_class, "processSelectedOption", Selected())
    plugin.hook_all_methods(chat_class, "createView", Header())
    plugin.hook_all_methods(jclass("org.telegram.ui.ActionBar.ActionBarMenu"), "onItemClick", Click())


def _add_on_send_message_hook(self, *args, **kwargs):
    plugin = self

    class Send:
        def before_hooked_method(self, param):
            if len(param.args) != 1:
                return
            from hook_utils import get_private_field
            account = get_private_field(param.thisObject, "currentAccount")
            result = plugin.on_send_message_hook(account, param.args[0])
            if result is not None and result.strategy == HookStrategy.CANCEL:
                param.setResult(None)

    self.hook_all_methods(jclass("org.telegram.messenger.SendMessagesHelper"), "sendMessage", Send())


def _checked(call, self, *args):
    try:
        return call(self, *args)
    except Exception as error:
        self.report(error)
        raise


BasePlugin.report = _report
BasePlugin.hook_method = lambda self, method, hook, *a, **k: _checked(_hook_method, self, method, _Safe(self, hook))
BasePlugin.hook_all_methods = lambda self, cls, name, hook, *a, **k: _checked(_hook_all, self, cls, name, _Safe(self, hook))
BasePlugin.add_menu_item = _add_menu_item
BasePlugin.remove_menu_item = _remove_menu_item
BasePlugin.add_on_send_message_hook = _add_on_send_message_hook
''',
'android_utils.py': r'''

def copy_to_clipboard(text):
    jclass("org.telegram.messenger.AndroidUtilities").addToClipboard(str(text))
    return True


class OnClickListener(dynamic_proxy(jclass("android.view.View$OnClickListener"))):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def onClick(self, view):
        self.func(view)
''',
'client_utils.py': r'''

def run_on_queue(func, *args, **kwargs):
    import threading
    threading.Thread(target=func, daemon=True).start()
''',
'hook_utils.py': r'''

def _field(cls, name):
    while cls is not None:
        try:
            field = cls.getDeclaredField(name)
            field.setAccessible(True)
            return field
        except Exception:
            cls = cls.getSuperclass()
    return None


def get_private_field(obj, name):
    field = _field(obj.getClass(), name)
    return None if field is None else field.get(obj)


def set_private_field(obj, name, value):
    field = _field(obj.getClass(), name)
    if field is None:
        return False
    field.set(obj, value)
    return True


def get_static_private_field(cls, name):
    field = _field(cls.getClass() if hasattr(cls, "getClass") else cls, name)
    return None if field is None else field.get(None)


def get_method(cls, name, *types):
    try:
        method = cls.getDeclaredMethod(name, *types)
        method.setAccessible(True)
        return method
    except Exception:
        return None
''',
'ui/settings.py': r'''

def Input(key, text, default="", subtext=None, on_change=None, **extra):
    def edit(view):
        from java import jclass
        from ui.alert import AlertDialogBuilder
        context = view.getContext()
        field = jclass("android.widget.EditText")(context)
        item = _item("input", {})
        current = result.get("value", default)
        field.setText("" if current is None else str(current))
        builder = AlertDialogBuilder(context).set_title(text)
        builder.builder.setView(field)

        def save(dialog, which):
            result["save"](str(field.getText()))

        builder.set_positive_button("OK", save).show()

    result = _item("text", dict(extra, text=text, subtext=subtext or "", on_click=edit, default=default, input_key=key, input_change=on_change))
    return result
''',
'ui/bulletin.py': r'''from java import jclass

from android_utils import run_on_ui_thread


class BulletinHelper:
    @staticmethod
    def _show(text, *args, **kwargs):
        def show():
            context = jclass("org.telegram.messenger.ApplicationLoader").applicationContext
            jclass("android.widget.Toast").makeText(context, str(text), 0).show()

        run_on_ui_thread(show)

    show_info = show_error = show_success = show_simple = show_two_line = show_undo = show_copied_to_clipboard = show_with_button = _show
''',
'mata_loader.py': r'''

_settings = settings


def settings(path):
    plugin = _loaded[path]
    items = _settings(path)
    for item in items:
        key = item.get("input_key")
        if key is not None:
            item["value"] = plugin.get_setting(key, item["default"])

            def save(value, key=key, change=item["input_change"], item=item):
                item["value"] = value
                plugin.set_setting(key, value)
                if change is not None:
                    change(value)
            item["save"] = save
    items.append({"type": "text", "text": "Хуков установлено", "subtext": str(len(plugin._hooks()))})
    for error in plugin.__dict__.get("errors", []):
        items.append({"type": "text", "text": "Ошибка", "subtext": error})
    return items
''',
}


# exteraGram SDK: account helpers, sending, raw API requests
EXTRA['client_utils.py'] += r'''

from java import dynamic_proxy


def get_selected_account():
    return jclass("org.telegram.messenger.UserConfig").selectedAccount


def _instance(name, account=None):
    number = get_selected_account() if account is None else account
    return jclass("org.telegram." + name).getInstance(number)


def get_account_instance(account=None):
    return _instance("messenger.AccountInstance", account)


def get_messages_controller(account=None):
    return _instance("messenger.MessagesController", account)


def get_contacts_controller(account=None):
    return _instance("messenger.ContactsController", account)


def get_media_data_controller(account=None):
    return _instance("messenger.MediaDataController", account)


def get_messages_storage(account=None):
    return _instance("messenger.MessagesStorage", account)


def get_send_messages_helper(account=None):
    return _instance("messenger.SendMessagesHelper", account)


def get_file_loader(account=None):
    return _instance("messenger.FileLoader", account)


def get_notification_center(account=None):
    return _instance("messenger.NotificationCenter", account)


def get_user_config(account=None):
    return _instance("messenger.UserConfig", account)


def get_connections_manager(account=None):
    return _instance("tgnet.ConnectionsManager", account)


class RequestCallback(dynamic_proxy(jclass("org.telegram.tgnet.RequestDelegate"))):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def run(self, response, error):
        try:
            self.func(response, error)
        except Exception as problem:
            jclass("android.util.Log").e("MataPlugin", str(problem))


def send_request(request, func, account=None):
    return get_connections_manager(account).sendRequest(request, RequestCallback(func))


def send_text(peer, text, account=None):
    from android_utils import run_on_ui_thread
    params = jclass("org.telegram.messenger.SendMessagesHelper$SendMessageParams").of(str(text), jlong(peer))
    helper = get_send_messages_helper(account)
    run_on_ui_thread(lambda: helper.sendMessage(params))


from java import jlong
'''

# exteraGram SDK: add_hook(name) + pre_request_hook
EXTRA['base_plugin.py'] += r'''

def _pre_request_hook(self, request_name, account, request):
    return None


def _add_hook(self, name, match_substring=False, priority=0):
    hooks = self.__dict__.setdefault("_requests", [])
    hooks.append((name, match_substring))
    if len(hooks) > 1:
        return
    plugin = self

    class Request:
        def before_hooked_method(self, param):
            from hook_utils import get_private_field
            request = param.args[0]
            actual = str(request.getClass().getSimpleName())
            if not any(n in actual if part else n == actual for n, part in hooks):
                return
            account = get_private_field(param.thisObject, "currentAccount")
            result = plugin.pre_request_hook(actual, account, request)
            if result is not None and result.strategy == HookStrategy.CANCEL:
                param.setResult(None)

    self.hook_all_methods(jclass("org.telegram.tgnet.ConnectionsManager"), "sendRequestInternal", Request())


BasePlugin.pre_request_hook = _pre_request_hook
BasePlugin.add_hook = _add_hook
'''


# exteraGram SDK: on_updates_hook + on_update_hook for names registered with add_hook
EXTRA['base_plugin.py'] += r'''

def _on_updates_hook(self, container_name, account, updates):
    return None


def _on_update_hook(self, update_name, account, update):
    return None


_add_request_hook = BasePlugin.add_hook


def _add_any_hook(self, name, match_substring=False, priority=0):
    _add_request_hook(self, name, match_substring, priority)
    if "_updates_hooked" in self.__dict__:
        return
    self._updates_hooked = True
    plugin = self

    def wanted(actual):
        return any(n in actual if part else n == actual for n, part in plugin._requests)

    def cancelled(result):
        return result is not None and result.strategy == HookStrategy.CANCEL

    class Updates:
        def before_hooked_method(self, param):
            from hook_utils import get_private_field
            box = param.args[0]
            account = get_private_field(param.thisObject, "currentAccount")
            container = str(box.getClass().getSimpleName())
            if wanted(container) and cancelled(plugin.on_updates_hook(container, account, box)):
                param.setResult(None)
                return
            single = get_private_field(box, "update")
            if single is not None:
                actual = str(single.getClass().getSimpleName())
                if wanted(actual) and cancelled(plugin.on_update_hook(actual, account, single)):
                    param.setResult(None)
                return
            items = get_private_field(box, "updates")
            if items is None:
                return
            for index in range(items.size() - 1, -1, -1):
                update = items.get(index)
                actual = str(update.getClass().getSimpleName())
                if wanted(actual) and cancelled(plugin.on_update_hook(actual, account, update)):
                    items.remove(update)

    self.hook_all_methods(jclass("org.telegram.messenger.MessagesController"), "processUpdates", Updates())


BasePlugin.on_updates_hook = _on_updates_hook
BasePlugin.on_update_hook = _on_update_hook
BasePlugin.add_hook = _add_any_hook
'''


# versions taken from exteraGram's TMessagesProj/build.gradle
EXTERA_LIBRARIES = [
    "com.squareup.okhttp3:okhttp:4.12.0",
    "com.squareup.retrofit2:retrofit:3.0.0",
    "com.squareup.retrofit2:converter-gson:3.0.0",
    "com.google.code.gson:gson:2.15.0",
    "org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0",
    "org.jetbrains.kotlinx:kotlinx-serialization-json:1.11.0",
    "org.nanohttpd:nanohttpd:2.3.1",
    "io.noties.markwon:core:4.6.2",
    "io.noties.markwon:ext-strikethrough:4.6.2",
    "io.noties.markwon:ext-tables:4.6.2",
    "io.noties.markwon:html:4.6.2",
    "io.noties.markwon:inline-parser:4.6.2",
    "com.linkedin.dexmaker:dexmaker:2.28.6",
    "org.mvel:mvel2:2.5.4.Final",
    "org.lsposed.hiddenapibypass:hiddenapibypass:6.1",
]


EXTERA_COMMIT = "b4d852f48f2734a0bee1a74a0939be621612262a"

# exteraGram plugin SDK modules (GPL-3.0, (c) exteraGram) that do not need exteraGram's own Java code
EXTERA_MODULES = [
    "client_utils.py", "hook_utils.py", "markdown_utils.py",
    "ui/alert.py", "ui/bulletin.py", "extera_utils/text_formatting.py",
    "extera_utils/lifecycle.py", "extera_utils/get_caller.py",
    "log_utils.py", "extera_utils/metadata_parser.py",
    "elyxcore/assets.py",
]

STUBS = {
    "_sdk_version.py": '__version__ = "1.4.6.5"\nversion = (1, 4, 6, 5)\nversion_str = __version__\nbeta = __beta__ = False\n\n\nclass Z:\n    @staticmethod\n    def c():\n        pass\n',
    "extera_utils/__init__.py": "",
}

APPEND = {
    "android_utils.py": """

# like the real SDK: the returned callback can be cancelled and dies with the plugin
def run_on_ui_thread(func, delay=0):
    from extera_utils.lifecycle import bind_task
    utilities = jclass("org.telegram.messenger.AndroidUtilities")
    callback = bind_task(func, once=True)
    runnable = _Run(callback)
    utilities.runOnUIThread(runnable, int(delay))
    callback.set_cancel(lambda: utilities.cancelRunOnUIThread(runnable))
    return callback

def R(func):
    return _Run(func)


class OnLongClickListener(dynamic_proxy(jclass("android.view.View$OnLongClickListener"))):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def onLongClick(self, view):
        return bool(self.func(view))
""",
    "client_utils.py": """

def run_on_queue(fn, queue_name=PLUGINS_QUEUE, delay=0):
    queue = get_queue_by_name(queue_name) or get_queue_by_name(GLOBAL_QUEUE)
    callback = bind_task(fn)
    runnable = Runnable(callback)
    queue.postRunnable(runnable, delay)
    callback.set_cancel(lambda: queue.cancelRunnable(runnable))
    return callback
""",
    "base_plugin.py": """

class MethodReplacement(MethodHook):
    def replace_hooked_method(self, param):
        return None


XposedHook = MethodHook

_safe_before = _Safe.before_hooked_method


def _before_or_replace(self, param):
    replace = getattr(self.hook, "replace_hooked_method", None)
    if replace is None:
        return _safe_before(self, param)
    try:
        param.setResult(replace(param))
    except Exception as error:
        self.plugin.report(error)


_Safe.before_hooked_method = _before_or_replace
""",
}


def add_extera_sdk(python):
    with tempfile.TemporaryDirectory() as temp:
        def git(*args):
            subprocess.run(["git", "-C", temp, *args], check=True)

        git("init", "-q")
        git("fetch", "-q", "--depth", "1", "https://github.com/exteraSquad/exteraGram", EXTERA_COMMIT)
        git("checkout", "-q", "FETCH_HEAD")
        source = Path(temp) / "plugins-pysdk" / "src"
        (python / "extera_utils").mkdir(exist_ok=True)
        (python / "elyxcore").mkdir(exist_ok=True)
        for name in EXTERA_MODULES:
            code = (source / name).read_text(encoding="utf-8")
            if name == "client_utils.py":
                code = code.replace("from com.exteragram.messenger.plugins import PluginsController\n", "")
            (python / name).write_text(code, encoding="utf-8")
    for name, code in STUBS.items():
        (python / name).write_text(code, encoding="utf-8")
    for name, code in APPEND.items():
        target = python / name
        target.write_text(target.read_text(encoding="utf-8") + code, encoding="utf-8")
    settings = python / "ui" / "settings.py"
    settings.write_text(settings.read_text(encoding="utf-8").replace("builder.builder.setView(", "builder.set_view("), encoding="utf-8")


def patch(upstream, read_text, write_text, replace_once, fail):
    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    library = upstream / "TMessagesProj"
    edit(upstream / "build.gradle",
         "        classpath 'com.google.gms:google-services:4.5.0'\n",
         "        classpath 'com.google.gms:google-services:4.5.0'\n        classpath 'com.chaquo.python:gradle:17.2.0'\n",
         "the Chaquopy classpath")
    edit(library / "build.gradle",
         "apply plugin: 'com.android.library'\n",
         "apply plugin: 'com.android.library'\napply plugin: 'com.chaquo.python'\n",
         "the Chaquopy plugin")
    edit(library / "build.gradle",
         "    defaultConfig {\n        minSdk 23\n",
         "    defaultConfig {\n        minSdk 24\n        ndk { abiFilters 'armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64' }\n",
         "the library minSdk")
    write_text(library / "build.gradle",
               read_text(library / "build.gradle") + "\nchaquopy {\n    defaultConfig {\n        version '3.11'\n    }\n}\n")
    app_gradle = upstream / "TMessagesProj_App" / "build.gradle"
    app, count = re.subn(r"minSdk 23\b", "minSdk 24", read_text(app_gradle))
    if not count:
        fail("Could not raise the app minSdk for plugins.")
    write_text(app_gradle, app)

    ui = library / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataPlugins.java", CONTROLLER)
    write_text(ui / "MataPluginsActivity.java", SCREEN)
    python = library / "src" / "main" / "python"
    python.mkdir(parents=True, exist_ok=True)
    write_text(ui / "MataHook.java", HOOK)
    write_text(ui / "MataPluginSettingsActivity.java", SETTINGS)
    (python / "ui").mkdir(exist_ok=True)
    for name, code in SDK.items():
        write_text(python / name, code)
    write_text(library / "build.gradle",
               read_text(library / "build.gradle") + "\ndependencies {\n    implementation 'com.aliucord:Aliuhook:1.1.4'\n}\n")
    write_text(upstream / "build.gradle",
               read_text(upstream / "build.gradle")
               + "\nconfigure([project(':TMessagesProj'), project(':TMessagesProj_App')]) {\n    repositories {\n"
               + "        google()\n        mavenCentral()\n        maven { url 'https://maven.aliucord.com/releases' }\n        maven { url 'https://maven.aliucord.com/snapshots' }\n    }\n}\n")
    write_text(python / "mata_loader.py", LOADER)
    write_text(python / "base_plugin.py", BASE_PLUGIN)

    loader = library / "src" / "main" / "java" / "org" / "telegram" / "messenger" / "ApplicationLoader.java"
    edit(loader, "public static void postInitApplication() {\n",
         "public static void postInitApplication() {\n        org.telegram.ui.MataPlugins.startIfEnabled();\n",
         "the plugin startup")

    # tapping a .plugin file opens the install sheet
    write_text(ui / "MataPluginInstall.java", INSTALL)
    utilities = library / "src" / "main" / "java" / "org" / "telegram" / "messenger" / "AndroidUtilities.java"
    edit(utilities,
         "public static boolean openForView(File f, String fileName, String mimeType, final Activity activity, Theme.ResourcesProvider resourcesProvider, boolean restrict) {\n        if (f != null && f.exists()) {\n",
         "public static boolean openForView(File f, String fileName, String mimeType, final Activity activity, Theme.ResourcesProvider resourcesProvider, boolean restrict) {\n        if (f != null && f.exists()) {\n"
         "            if (org.telegram.ui.MataPluginInstall.show(activity, f, fileName)) return true;\n",
         "the .plugin file opener")
    import mata_filesheet
    mata_filesheet.add_file_sheet(library, read_text, write_text, replace_once)

    # "Plugins" row in the settings hub
    screen = ui / "MaterialGramSettingsActivity.java"
    edit(screen, "    private static final int ROW_PRIVACY_INFO = 31;\n",
         "    private static final int ROW_PRIVACY_INFO = 31;\n    private static final int ROW_CAT_PLUGINS = 120;\n",
         "the plugin row id")
    edit(screen, "            rows.add(ROW_LINKS_HEADER);\n",
         "            rows.add(ROW_CAT_PLUGINS);\n            rows.add(ROW_LINKS_HEADER);\n",
         "the plugin row")
    edit(screen, "        } else if (id == ROW_CAT_PRIVACY) {\n",
         "        } else if (id == ROW_CAT_PLUGINS) {\n            presentFragment(new MataPluginsActivity());\n        } else if (id == ROW_CAT_PRIVACY) {\n",
         "the plugin row click")
    edit(screen, "                case ROW_CAT_PRIVACY:\n                    ((",
         "                case ROW_CAT_PLUGINS:\n                    ((MaterialGramCategoryCell) holder.itemView).set(\"Плагины\", null, R.drawable.mg_icon_source, MaterialGramShapes.COOKIE, true, false);\n                    break;\n                case ROW_CAT_PRIVACY:\n                    ((",
         "the plugin row binding")
    edit(screen, "                case ROW_CAT_PRIVACY:\n                case ",
         "                case ROW_CAT_PRIVACY:\n                case ROW_CAT_PLUGINS:\n                case ",
         "the plugin row type")
    for name, code in EXTRA.items():
        target = python / name
        write_text(target, (read_text(target) if target.exists() else "") + code)
    write_text(library / "build.gradle",
               read_text(library / "build.gradle")
               + "\nchaquopy {\n    defaultConfig {\n        pip {\n            install 'requests'\n            install 'pillow'\n            install 'beautifulsoup4'\n            install 'lxml'\n            install 'pyyaml'\n            install 'python-dateutil'\n            install 'packaging'\n        }\n    }\n}\n")
    # Java libraries that exteraGram ships and plugins may import
    write_text(library / "build.gradle",
               read_text(library / "build.gradle")
               + "\ndependencies {\n"
               + "".join(f"    implementation '{name}'\n" for name in EXTERA_LIBRARIES)
               + "}\n")
    write_text(app_gradle,
               read_text(app_gradle)
               + "\nandroid {\n    packaging {\n        resources {\n"
               + "            excludes += ['META-INF/DEPENDENCIES', 'META-INF/versions/9/OSGI-INF/MANIFEST.MF']\n"
               + "        }\n    }\n}\n")
    add_extera_sdk(python)
    import mata_compat
    mata_compat.add_compat(library, python, read_text, write_text, replace_once)
    import mata_compat_extra
    mata_compat_extra.add_extra(library, python, read_text, write_text)
    import mata_compat_more
    mata_compat_more.add_more(python, read_text, write_text)
    import mata_proxy
    mata_proxy.add_proxy(library, python, write_text)
    import mata_elyx
    mata_elyx.add_elyx(library, python, read_text, write_text, replace_once)
    write_text(library / "build.gradle",
               read_text(library / "build.gradle")
               + "\nchaquopy {\n    defaultConfig {\n        pip {\n            install 'mutagen'\n            install 'typing_extensions'\n            install 'qrcode'\n            install 'pytz'\n            install 'markdown'\n            install 'emoji'\n            install 'xmltodict'\n            install 'humanize'\n            install 'pycryptodome'\n            install 'httpx'\n            install 'jinja2'\n            install 'attrs'\n            install 'tabulate'\n            install 'colorama'\n            install 'websocket-client'\n        }\n    }\n}\n")
    print("MataGram plugin engine (stage 4) was applied.")
