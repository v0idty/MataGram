"""Stage 1 of exteraGram-compatible plugins for MataGram (Chaquopy, Python 3.11).

Plugin names follow the public exteraGram SDK (https://github.com/exteraSquad/exteraGram).
"""
import re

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

    public static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("mata_plugins", Context.MODE_PRIVATE);
    }

    public static File dir() {
        File dir = new File(ApplicationLoader.applicationContext.getFilesDir(), "plugins");
        dir.mkdirs();
        return dir;
    }

    private static PyObject loader() {
        if (!Python.isStarted()) {
            Python.start(new AndroidPlatform(ApplicationLoader.applicationContext));
        }
        return Python.getInstance().getModule("mata_loader");
    }

    public static void startIfEnabled() {
        if (!prefs().getBoolean("engine", false)) return;
        if (prefs().getBoolean("loading", false)) {
            // the previous start crashed while loading plugins
            prefs().edit().putBoolean("engine", false).putBoolean("loading", false).commit();
            return;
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
                if (prefs().getBoolean("on_" + file.getName(), false)) load(file);
            }
        }
        prefs().edit().putBoolean("loading", false).commit();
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

    public static void install(Uri uri) throws Exception {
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
import org.telegram.messenger.R;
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
        for (File file : files) {
            final boolean on = MataPlugins.prefs().getBoolean("on_" + file.getName(), false);
            TextCheckCell cell = new TextCheckCell(context);
            cell.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
            cell.setTextAndCheck(file.getName().replace(".py", ""), on, true);
            cell.setOnClickListener(v -> {
                if (on) {
                    MataPlugins.unload(file);
                } else {
                    String error = MataPlugins.load(file);
                    if (error != null) {
                        message("Плагин не запустился:\n" + error);
                        return;
                    }
                }
                MataPlugins.prefs().edit().putBoolean("on_" + file.getName(), !on).commit();
                fill();
            });
            list.addView(cell);
        }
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

LOADER = '''import ast
import importlib.util
import re
import sys

from base_plugin import BasePlugin

_loaded = {}


def read_id(path):
    with open(path, encoding="utf-8") as source:
        tree = ast.parse(source.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "__id__" for t in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,31}", value):
                return value
    raise ValueError("В файле нет правильного __id__")


def load(path):
    if path in _loaded:
        return
    name = "mata_plugin_" + read_id(path).replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    for value in vars(module).values():
        if isinstance(value, type) and issubclass(value, BasePlugin) and value is not BasePlugin:
            plugin = value()
            plugin.id = read_id(path)
            plugin.on_plugin_load()
            _loaded[path] = plugin
            return
    raise ValueError("В плагине нет класса BasePlugin")


def unload(path):
    plugin = _loaded.pop(path, None)
    if plugin is not None:
        plugin.on_plugin_unload()
'''

BASE_PLUGIN = '''from java import jclass


class BasePlugin:
    id = ""

    def on_plugin_load(self):
        pass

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


def patch(upstream, read_text, write_text, replace_once, fail):
    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    library = upstream / "TMessagesProj"
    edit(upstream / "build.gradle",
         "        classpath 'com.google.gms:google-services:4.5.0'\n",
         "        classpath 'com.google.gms:google-services:4.5.0'\n        classpath 'com.chaquo.python:gradle:17.0.2'\n",
         "the Chaquopy classpath")
    edit(library / "build.gradle",
         "apply plugin: 'com.android.library'\n",
         "apply plugin: 'com.android.library'\napply plugin: 'com.chaquo.python'\n",
         "the Chaquopy plugin")
    edit(library / "build.gradle",
         "    defaultConfig {\n        minSdkVersion 23\n",
         "    defaultConfig {\n        minSdkVersion 24\n        ndk { abiFilters 'armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64' }\n",
         "the library minSdk")
    write_text(library / "build.gradle",
               read_text(library / "build.gradle") + "\nchaquopy {\n    defaultConfig {\n        version '3.11'\n    }\n}\n")
    app_gradle = upstream / "TMessagesProj_App" / "build.gradle"
    app, count = re.subn(r"minSdkVersion 23\b", "minSdkVersion 24", read_text(app_gradle))
    if not count:
        fail("Could not raise the app minSdk for plugins.")
    write_text(app_gradle, app)

    ui = library / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataPlugins.java", CONTROLLER)
    write_text(ui / "MataPluginsActivity.java", SCREEN)
    python = library / "src" / "main" / "python"
    python.mkdir(parents=True, exist_ok=True)
    write_text(python / "mata_loader.py", LOADER)
    write_text(python / "base_plugin.py", BASE_PLUGIN)

    loader = library / "src" / "main" / "java" / "org" / "telegram" / "messenger" / "ApplicationLoader.java"
    edit(loader, "public static void postInitApplication() {\n",
         "public static void postInitApplication() {\n        org.telegram.ui.MataPlugins.startIfEnabled();\n",
         "the plugin startup")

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
    print("MataGram plugin engine (stage 1) was applied.")
