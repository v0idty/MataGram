# exteraGram compatibility, part 2: the API that public plugins use most
FILE_UTILS = r'''import os

from java import jclass


def _context():
    return jclass("org.telegram.messenger.ApplicationLoader").applicationContext


def _dir(*parts):
    path = os.path.join(str(_context().getFilesDir().getAbsolutePath()), *parts)
    os.makedirs(path, exist_ok=True)
    return path


def get_plugins_dir():
    return _dir("plugins")


def get_files_dir():
    return _dir()


def get_cache_dir():
    return str(_context().getCacheDir().getAbsolutePath())


def get_images_dir():
    return _dir("media", "images")


def get_videos_dir():
    return _dir("media", "videos")


def get_audios_dir():
    return _dir("media", "audios")


def get_documents_dir():
    return _dir("media", "documents")


def read_file(path):
    try:
        with open(path, encoding="utf-8") as source:
            return source.read()
    except OSError:
        return None


def read_file_bytes(path):
    try:
        with open(path, "rb") as source:
            return source.read()
    except OSError:
        return None


def write_file(path, content):
    with open(path, "w", encoding="utf-8") as target:
        target.write(content)


def write_file_bytes(path, content):
    with open(path, "wb") as target:
        target.write(content)


def delete_file(path):
    try:
        os.remove(path)
        return True
    except OSError:
        return False


def ensure_dir_exists(path):
    os.makedirs(path, exist_ok=True)


def list_dir(path, recursive=False, include_files=True, include_dirs=False, extensions=None):
    result = []
    for root, dirs, files in os.walk(path):
        names = (files if include_files else []) + (dirs if include_dirs else [])
        for name in names:
            if not extensions or name.endswith(tuple(extensions)):
                result.append(os.path.join(root, name))
        if not recursive:
            break
    return result
'''

BASE = r'''

import logging as _logging


def _logger(self):
    return self.__dict__.get("_custom_logger") or _logging.getLogger("plugin." + self.id)


BasePlugin.logger = property(_logger, lambda self, value: self.__dict__.__setitem__("_custom_logger", value))

_plain_set_setting = BasePlugin.set_setting


def _compat_set_setting(self, key, value, reload_settings=False):
    _plain_set_setting(self, key, value)
    if reload_settings:
        fragment = jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()
        reload = getattr(fragment, "reloadSettings", None)
        if reload is not None:
            reload()


BasePlugin.set_setting = _compat_set_setting


class _Callbacks(MethodHook):
    def __init__(self, before, after):
        if before is not None:
            self.before_hooked_method = before
        if after is not None:
            self.after_hooked_method = after


_one_hook = BasePlugin.hook_method
_named_hooks = BasePlugin.hook_all_methods


def _compat_hook(self, method, hook=None, priority=None, before=None, after=None, **extra):
    return _one_hook(self, method, hook or _Callbacks(before, after))


def _compat_hook_all(self, cls, name, hook=None, priority=None, before=None, after=None, **extra):
    return _named_hooks(self, cls, name, hook or _Callbacks(before, after))


def _compat_hook_ctors(self, cls, hook=None, priority=None, before=None, after=None, **extra):
    target = _Safe(self, hook or _Callbacks(before, after))
    unhooks = list(jclass("org.telegram.ui.MataHook").hookConstructors(cls, target))
    self._mata_list().extend(unhooks)
    return unhooks


BasePlugin.hook_method = _compat_hook
BasePlugin.hook_all_methods = _compat_hook_all
BasePlugin.hook_all_constructors = _compat_hook_ctors
'''

SETTINGS = r'''

def EditText(key, hint="", default="", multiline=False, max_length=256, mask=None, on_change=None, **extra):
    return Input(key, hint or key, default, on_change=on_change, **extra)


def Custom(item=None, view=None, factory=None, on_click=None, **extra):
    return _item("custom", {"view": view, "on_click": on_click})
'''

PLUGIN_JAVA = r'''package com.exteragram.messenger.plugins;

public class Plugin {
    private final String id;

    public Plugin(String id) { this.id = id; }
    public String getId() { return id; }
    public String getName() { return id; }
    public boolean isEnabled() {
        return org.telegram.ui.MataPlugins.prefs().getBoolean("on_" + id + ".py", false);
    }
}
'''

CONTROLLER_JAVA = r'''package com.exteragram.messenger.plugins;

import org.telegram.ui.MataPlugins;
import java.io.File;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class PluginsController {
    private static final PluginsController INSTANCE = new PluginsController();
    public final Map<String, Plugin> plugins = new ConcurrentHashMap<>();
    public File pluginsDir;

    public static PluginsController getInstance() {
        INSTANCE.refresh();
        return INSTANCE;
    }

    private void refresh() {
        pluginsDir = MataPlugins.dir();
        plugins.clear();
        File[] files = pluginsDir.listFiles((dir, name) -> name.endsWith(".py"));
        if (files == null) return;
        for (File file : files) {
            String id = file.getName().substring(0, file.getName().length() - 3);
            plugins.put(id, new Plugin(id));
        }
    }

    public String getPluginPath(String id) {
        return new File(MataPlugins.dir(), id + ".py").getAbsolutePath();
    }

    public void deletePlugin(String id) {
        File file = new File(getPluginPath(id));
        MataPlugins.unload(file);
        MataPlugins.prefs().edit().remove("on_" + file.getName()).apply();
        file.delete();
        refresh();
    }
}
'''

ACTIVITY_JAVA = r'''package com.exteragram.messenger.plugins.ui;

import com.exteragram.messenger.plugins.Plugin;
import com.exteragram.messenger.plugins.PluginsController;
import java.io.File;

public class PluginSettingsActivity extends org.telegram.ui.MataPluginSettingsActivity {
    public PluginSettingsActivity(Plugin plugin) {
        super(new File(PluginsController.getInstance().getPluginPath(plugin.getId())));
    }
}
'''


DIAG_BASE = r'''

_before_counted = _Safe.before_hooked_method
_after_counted = _Safe.after_hooked_method


def _count(safe):
    data = safe.plugin.__dict__
    data["fired"] = data.get("fired", 0) + 1


def _compat_before(self, param):
    _count(self)
    _before_counted(self, param)


def _compat_after(self, param):
    _count(self)
    _after_counted(self, param)


_Safe.before_hooked_method = _compat_before
_Safe.after_hooked_method = _compat_after


def _replaced(result, *names):
    if result is not None and result.strategy in (HookStrategy.MODIFY, HookStrategy.MODIFY_FINAL):
        for name in names:
            value = getattr(result, name, None)
            if value is not None:
                return value
    return None


def _compat_send_hook(self, *args, **kwargs):
    plugin = self
    if self.__dict__.get("_send_hooked"):
        return
    self._send_hooked = True

    class Send:
        def before_hooked_method(self, param):
            if len(param.args) != 1:
                return
            from hook_utils import get_private_field
            account = get_private_field(param.thisObject, "currentAccount")
            result = plugin.on_send_message_hook(account, param.args[0])
            if result is not None and result.strategy == HookStrategy.CANCEL:
                param.setResult(None)
                return
            changed = _replaced(result, "params")
            if changed is not None:
                param.args[0] = changed

    self.hook_all_methods(jclass("org.telegram.messenger.SendMessagesHelper"), "sendMessage", Send())


BasePlugin.add_on_send_message_hook = _compat_send_hook

_plain_pre_request = BasePlugin.add_hook


def _compat_request_hook(self, name, match_substring=False, priority=0):
    _plain_pre_request(self, name, match_substring, priority)
    if self.__dict__.get("_request_replace"):
        return
    self._request_replace = True
    plugin = self

    class Replace:
        def before_hooked_method(self, param):
            from hook_utils import get_private_field
            actual = str(param.args[0].getClass().getSimpleName())
            if not any(n in actual if part else n == actual for n, part in plugin._requests):
                return
            account = get_private_field(param.thisObject, "currentAccount")
            changed = _replaced(plugin.pre_request_hook(actual, account, param.args[0]), "request")
            if changed is not None:
                param.args[0] = changed

    self.hook_all_methods(jclass("org.telegram.tgnet.ConnectionsManager"), "sendRequestInternal", Replace())


BasePlugin.add_hook = _compat_request_hook
'''

DIAG_LOADER = r'''

class _Probe:
    def before_hooked_method(self, param):
        from java import jclass
        param.setResult(jclass("java.lang.Integer")(2))

    def after_hooked_method(self, param):
        pass


def self_test():
    from java import jclass
    try:
        hooker = jclass("org.telegram.ui.MataHook")
        unhook = hooker.hook(hooker.getClass().getDeclaredMethod("probe"), _Probe())
        try:
            return "да" if hooker.probe() == 2 else "НЕТ: перехват встал, но не срабатывает"
        finally:
            unhook.unhook()
    except Exception as error:
        return "НЕТ: %s" % error


_settings_without_diag = settings
_probe_result = []


def _self_test_once():
    # installing a hook is slow, so the phone is checked once per app run
    if not _probe_result:
        _probe_result.append(self_test())
    return _probe_result[0]


def settings(path):
    items = _settings_without_diag(path)
    items.append({"type": "text", "text": "Перехваты работают на этом телефоне", "subtext": _self_test_once()})
    items.append({"type": "text", "text": "Перехваты плагина сработали, раз", "subtext": str(_loaded[path].__dict__.get("fired", 0))})
    return items
'''


LOG_BASE = r'''

import collections as _collections

LOGS = {}
CALLS = {}


def note(plugin_id, text):
    LOGS.setdefault(plugin_id, _collections.deque(maxlen=200)).append(str(text)[:1500])


_plain_log = BasePlugin.log


def _logged_log(self, message):
    note(self.id, message)
    _plain_log(self, message)


BasePlugin.log = _logged_log

_logged_hook_one = BasePlugin.hook_method
_logged_hook_named = BasePlugin.hook_all_methods


def _logged_hook(self, method, *args, **kwargs):
    try:
        name = "%s.%s" % (method.getDeclaringClass().getSimpleName(), method.getName())
    except Exception:
        name = str(method)
    note(self.id, "перехват: %s" % name)
    return _logged_hook_one(self, method, *args, **kwargs)


def _logged_hook_all(self, cls, name, *args, **kwargs):
    result = _logged_hook_named(self, cls, name, *args, **kwargs)
    note(self.id, "перехват по имени %s: найдено методов %s" % (name, len(result or [])))
    return result


BasePlugin.hook_method = _logged_hook
BasePlugin.hook_all_methods = _logged_hook_all


_NAMES = {}


def _track(inner):
    def run(self, param):
        try:
            key = _NAMES.get(param.method)
            if key is None:
                # reflection is slow, so each method is named only once
                key = _NAMES[param.method] = "%s.%s" % (param.method.getDeclaringClass().getSimpleName(), param.method.getName())
        except Exception:
            key = "?"
        calls = CALLS.setdefault(self.plugin.id, {})
        calls[key] = calls.get(key, 0) + 1
        inner(self, param)
    return run


_Safe.before_hooked_method = _track(_Safe.before_hooked_method)
'''

LOG_LOADER = r'''

import traceback as _traceback

_load_logged = load
_click_logged = click
_set_logged = set_value
_settings_logged = settings


def report_text(path):
    import base_plugin
    from java import jclass
    pid = read_id(path)
    lines = ["Плагин: " + pid]
    try:
        build = jclass("android.os.Build")
        lines.append("Телефон: %s %s, Android %s" % (build.MANUFACTURER, build.MODEL, jclass("android.os.Build$VERSION").RELEASE))
    except Exception:
        pass
    lines.append("Перехваты на телефоне: " + self_test())
    lines.append("--- события ---")
    lines.extend(base_plugin.LOGS.get(pid, []))
    lines.append("--- сработали ---")
    calls = base_plugin.CALLS.get(pid, {})
    lines.extend("%s: %s" % item for item in calls.items())
    if not calls:
        lines.append("ни один перехват не сработал")
    return "\n".join(str(line) for line in lines)


def _fail(path, stage):
    import base_plugin
    base_plugin.note(read_id(path), "ОШИБКА (%s):\n%s" % (stage, _traceback.format_exc()[-1400:]))


def _copy(path):
    from android_utils import copy_to_clipboard, run_on_ui_thread
    from java import jclass
    copy_to_clipboard(report_text(path))

    def toast():
        context = jclass("org.telegram.messenger.ApplicationLoader").applicationContext
        jclass("android.widget.Toast").makeText(context, "Лог скопирован", 0).show()

    run_on_ui_thread(toast)


def load(path):
    import base_plugin
    base_plugin.note(read_id(path), "запуск")
    try:
        _load_logged(path)
        base_plugin.note(read_id(path), "запущен")
    except Exception as error:
        _fail(path, "запуск")
        _copy(path)
        raise RuntimeError("%s (лог скопирован в буфер обмена)" % error)


def click(path, index, view):
    try:
        _click_logged(path, index, view)
    except Exception:
        _fail(path, "нажатие")


def set_value(path, index, value):
    try:
        _set_logged(path, index, value)
    except Exception:
        _fail(path, "настройка")


def settings(path):
    try:
        items = _settings_logged(path)
    except Exception:
        _fail(path, "экран настроек")
        items = []
        _shown[path] = items
    items.append({"type": "text", "text": "Скопировать лог", "subtext": "Что делал плагин и где ошибся", "on_click": lambda view: _copy(path)})
    return items
'''


def speed_up(root, read_text, write_text):
    import re

    def fix(path, pattern, new, what):
        code, found = re.subn(pattern, new, read_text(path), count=1)
        if not found:
            raise SystemExit("MataGram speed-up: not found: " + what)
        write_text(path, code)

    app = root / "TMessagesProj_App" / "build.gradle"
    fix(app, r"(\bdebug \{\s*)debuggable true(\s*)jniDebuggable true", r"\1debuggable false\2jniDebuggable false", "app debug type")

    library = root / "TMessagesProj" / "build.gradle"
    fix(library, r"(\bdebug \{\s*)jniDebuggable true",
        r"\1jniDebuggable false\n            externalNativeBuild { cmake { arguments '-DCMAKE_BUILD_TYPE=RelWithDebInfo' } }",
        "library debug type")
    for flag in ("DEBUG_VERSION", "DEBUG_PRIVATE_VERSION"):
        # the first occurrence belongs to the debug type
        fix(library, r'("%s", )"true"' % flag, r'\1"false"', flag)


def add_compat(library, python, read_text, write_text, replace_once):
    speed_up(library.parent, read_text, write_text)

    def change(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    base = python / "base_plugin.py"
    code = read_text(base).replace("._hooks(", "._mata_list(").replace("def _hooks(", "def _mata_list(")
    write_text(base, code + BASE + DIAG_BASE + LOG_BASE)
    write_text(python / "file_utils.py", FILE_UTILS)
    loader = python / "mata_loader.py"
    write_text(loader, read_text(loader).replace("._hooks(", "._mata_list(") + DIAG_LOADER + LOG_LOADER)
    settings = python / "ui" / "settings.py"
    write_text(settings, read_text(settings) + SETTINGS)

    java = library / "src" / "main" / "java"
    ui = java / "org" / "telegram" / "ui"
    change(ui / "MataHook.java", "    public static Object[] hookAll(",
           "    public static Object[] hookConstructors(Class<?> type, PyObject target) {\n"
           "        ArrayList<Object> result = new ArrayList<>();\n"
           "        for (java.lang.reflect.Constructor<?> c : type.getDeclaredConstructors()) result.add(hook(c, target));\n"
           "        return result.toArray();\n    }\n\n    public static Object[] hookAll(",
           "the constructor hooks")
    change(ui / "MataHook.java", "    private MataHook(PyObject target) {",
           "    public static int probe() { return 1; }\n\n    private MataHook(PyObject target) {", "the hook self-test")
    change(ui / "MataPluginSettingsActivity.java", "        } else if (type.equals(\"header\")) {\n",
           "        } else if (type.equals(\"custom\")) {\n"
           "            PyObject custom = item.callAttr(\"get\", \"view\");\n"
           "            if (custom == null) return;\n"
           "            View own = custom.toJava(View.class);\n"
           "            if (own.getParent() != null) ((android.view.ViewGroup) own.getParent()).removeView(own);\n"
           "            list.addView(own);\n            return;\n"
           "        } else if (type.equals(\"header\")) {\n",
           "custom setting views")
    import mata_features; mata_features.add_features(ui, read_text, write_text, replace_once)
    plugins = java / "com" / "exteragram" / "messenger" / "plugins"
    # start plugins after the app is up, on a separate queue, and not at all when none is enabled
    change(ui / "MataPlugins.java", "        Utilities.globalQueue.postRunnable(MataPlugins::loadAll);\n",
           "        boolean any = false;\n"
           "        for (java.util.Map.Entry<String, ?> entry : prefs().getAll().entrySet()) {\n"
           "            if (entry.getKey().startsWith(\"on_\") && Boolean.TRUE.equals(entry.getValue())) any = true;\n"
           "        }\n"
           "        if (any) queue().postRunnable(MataPlugins::loadAll, 500);\n",
           "the delayed plugin start")
    (plugins / "ui").mkdir(parents=True, exist_ok=True)
    write_text(plugins / "Plugin.java", PLUGIN_JAVA)
    write_text(plugins / "PluginsController.java", CONTROLLER_JAVA)
    write_text(plugins / "ui" / "PluginSettingsActivity.java", ACTIVITY_JAVA)
