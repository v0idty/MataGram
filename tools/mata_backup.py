"""Бэкап настроек и плагинов MataGram в один zip."""

JAVA = r'''package org.telegram.ui;

import android.app.Activity;
import android.app.Fragment;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.FileLog;
import org.telegram.ui.ActionBar.AlertDialog;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

public final class MataBackup {
    private static final int SAVE = 7301, OPEN = 7302;
    private static final int LIMIT = 30 * 1024 * 1024;

    public static String hint() {
        return "Настройки и плагины в файл";
    }

    public static void choose(Activity activity, Runnable done) {
        if (activity == null) return;
        new AlertDialog.Builder(activity).setTitle("Бэкап настроек")
                .setItems(new CharSequence[]{"Сохранить в файл", "Восстановить из файла"},
                        (dialog, which) -> start(activity, which == 0 ? SAVE : OPEN))
                .setNegativeButton("Отмена", null).show();
    }

    private static void start(Activity activity, int code) {
        Picker picker = new Picker();
        Bundle args = new Bundle();
        args.putInt("code", code);
        picker.setArguments(args);
        activity.getFragmentManager().beginTransaction().add(picker, "mata_backup" + code).commit();
    }

    /** Invisible fragment that receives the result of the system file picker. */
    public static class Picker extends Fragment {
        @Override
        public void onCreate(Bundle state) {
            super.onCreate(state);
            if (state != null) return;
            int code = getArguments().getInt("code");
            Intent intent = new Intent(code == SAVE ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType(code == SAVE ? "application/zip" : "*/*");
            if (code == SAVE) intent.putExtra(Intent.EXTRA_TITLE, "matagram-backup.zip");
            startActivityForResult(intent, code);
        }

        @Override
        public void onActivityResult(int code, int result, Intent data) {
            Activity activity = getActivity();
            if (activity == null) return;
            getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
            if (result != Activity.RESULT_OK || data == null || data.getData() == null) return;
            try {
                if (code == SAVE) {
                    try (OutputStream out = activity.getContentResolver().openOutputStream(data.getData(), "wt")) {
                        save(activity, out);
                    }
                    Toast.makeText(activity, "Бэкап сохранён", Toast.LENGTH_SHORT).show();
                } else {
                    try (InputStream in = activity.getContentResolver().openInputStream(data.getData())) {
                        confirm(activity, read(in));
                    }
                }
            } catch (Exception e) {
                FileLog.e(e);
                Toast.makeText(activity, "Не получилось: " + e.getMessage(), Toast.LENGTH_LONG).show();
            }
        }
    }

    private static Set<String> prefNames(Context context) {
        Set<String> names = new HashSet<>();
        names.add("materialgram_settings");
        names.add("materialgram_perf");
        names.add("mata_plugins");
        String[] files = new File(context.getApplicationInfo().dataDir, "shared_prefs").list();
        if (files != null) {
            for (String file : files) {
                if (file.startsWith("mata") && file.endsWith(".xml")) names.add(file.substring(0, file.length() - 4));
            }
        }
        names.remove("mata_update");
        return names;
    }

    private static boolean allowedPref(String name) {
        return name.equals("materialgram_settings") || name.equals("materialgram_perf")
                || name.startsWith("mata") && !name.contains("/");
    }

    private static boolean temporary(String key) {
        return key.startsWith("meta_") || key.startsWith("safe_") || key.equals("loading") || key.equals("fails");
    }

    private static void save(Context context, OutputStream out) throws Exception {
        JSONObject all = new JSONObject();
        for (String name : prefNames(context)) {
            JSONObject values = new JSONObject();
            for (Map.Entry<String, ?> entry : context.getSharedPreferences(name, 0).getAll().entrySet()) {
                Object v = entry.getValue();
                if (v == null || temporary(entry.getKey())) continue;
                String type = v instanceof Boolean ? "b" : v instanceof Integer ? "i" : v instanceof Long ? "l"
                        : v instanceof Float ? "f" : v instanceof Set ? "set" : "s";
                values.put(entry.getKey(), new JSONArray().put(type)
                        .put(v instanceof Set ? new JSONArray((Set<?>) v) : v));
            }
            all.put(name, values);
        }
        try (ZipOutputStream zip = new ZipOutputStream(out)) {
            zip.putNextEntry(new ZipEntry("settings.json"));
            zip.write(all.toString().getBytes("UTF-8"));
            zip.closeEntry();
            addFiles(zip, MataPlugins.dir(), "plugins/");
        }
    }

    private static void addFiles(ZipOutputStream zip, File dir, String prefix) throws Exception {
        File[] files = dir.listFiles();
        if (files == null) return;
        for (File file : files) {
            if (file.getName().equals("__pycache__") || file.getName().endsWith(".tmp")) continue;
            if (file.isDirectory()) {
                addFiles(zip, file, prefix + file.getName() + "/");
                continue;
            }
            zip.putNextEntry(new ZipEntry(prefix + file.getName()));
            try (InputStream in = new java.io.FileInputStream(file)) {
                byte[] buffer = new byte[8192];
                int n;
                while ((n = in.read(buffer)) > 0) zip.write(buffer, 0, n);
            }
            zip.closeEntry();
        }
    }

    private static Map<String, byte[]> read(InputStream in) throws Exception {
        Map<String, byte[]> entries = new LinkedHashMap<>();
        int total = 0;
        try (ZipInputStream zip = new ZipInputStream(in)) {
            ZipEntry entry;
            byte[] buffer = new byte[8192];
            while ((entry = zip.getNextEntry()) != null) {
                if (entry.isDirectory()) continue;
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                int n;
                while ((n = zip.read(buffer)) > 0) {
                    total += n;
                    if (total > LIMIT) throw new Exception("Файл слишком большой");
                    bytes.write(buffer, 0, n);
                }
                entries.put(entry.getName(), bytes.toByteArray());
            }
        }
        if (!entries.containsKey("settings.json")) throw new Exception("Это не бэкап MataGram");
        return entries;
    }

    private static void confirm(Activity activity, Map<String, byte[]> entries) {
        new AlertDialog.Builder(activity).setTitle("Восстановить бэкап?")
                .setMessage("Плагины из файла получат доступ к клиенту и аккаунту. Восстанавливай только свой бэкап. После этого MataGram закроется.")
                .setPositiveButton("Восстановить", (dialog, which) -> {
                    try {
                        restore(activity, entries);
                        activity.finishAffinity();
                        android.os.Process.killProcess(android.os.Process.myPid());
                    } catch (Exception e) {
                        FileLog.e(e);
                        Toast.makeText(activity, "Не получилось: " + e.getMessage(), Toast.LENGTH_LONG).show();
                    }
                })
                .setNegativeButton("Отмена", null).show();
    }

    private static void restore(Context context, Map<String, byte[]> entries) throws Exception {
        JSONObject all = new JSONObject(new String(entries.get("settings.json"), "UTF-8"));
        File plugins = MataPlugins.dir();
        String root = plugins.getCanonicalPath() + File.separator;
        for (Map.Entry<String, byte[]> entry : entries.entrySet()) {
            if (!entry.getKey().startsWith("plugins/")) continue;
            File target = new File(plugins, entry.getKey().substring(8));
            if (!target.getCanonicalPath().startsWith(root)) throw new Exception("Плохой путь в архиве");
            target.getParentFile().mkdirs();
            try (FileOutputStream out = new FileOutputStream(target)) {
                out.write(entry.getValue());
            }
        }
        java.util.Iterator<String> names = all.keys();
        while (names.hasNext()) {
            String name = names.next();
            if (!allowedPref(name)) continue;
            JSONObject values = all.getJSONObject(name);
            SharedPreferences.Editor editor = context.getSharedPreferences(name, 0).edit();
            java.util.Iterator<String> keys = values.keys();
            while (keys.hasNext()) {
                String key = keys.next();
                if (temporary(key)) continue;
                JSONArray pair = values.getJSONArray(key);
                switch (pair.getString(0)) {
                    case "b": editor.putBoolean(key, pair.getBoolean(1)); break;
                    case "i": editor.putInt(key, pair.getInt(1)); break;
                    case "l": editor.putLong(key, pair.getLong(1)); break;
                    case "f": editor.putFloat(key, (float) pair.getDouble(1)); break;
                    case "set":
                        JSONArray items = pair.getJSONArray(1);
                        Set<String> set = new HashSet<>();
                        for (int i = 0; i < items.length(); i++) set.add(items.getString(i));
                        editor.putStringSet(key, set);
                        break;
                    default: editor.putString(key, pair.getString(1));
                }
            }
            editor.commit();
        }
    }
}
'''
