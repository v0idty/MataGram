# exteraGram compatibility, part 4: menus, missing SDK names, plugin_settings and __requirements__
BASE = r'''

class PluginError(Exception):
    def __init__(self, message, plugin_id=None):
        super().__init__(message)
        self.plugin_id = plugin_id


class PluginMetadata:
    def __init__(self, **values):
        for key in ("id", "name", "description", "author", "version", "icon", "min_version", "requirements"):
            setattr(self, key, values.get(key))


MenuItemType.MAIN_MENU = "main"


def _scope_of(plugin):
    from extera_utils import lifecycle
    return lifecycle._scopes.get(plugin.id)


def _stop_event(self):
    scope = _scope_of(self)
    return None if scope is None else scope.stop_event


def _register_cleanup(self, cleanup):
    self.__dict__.setdefault("_mata_cleanups", []).append(cleanup)
    return cleanup


def _run_cleanups(self):
    cleanups = self.__dict__.pop("_mata_cleanups", [])
    for cleanup in reversed(cleanups):
        try:
            cleanup()
        except Exception as error:
            self.report(error)


def _on_send_message_hook(self, account, params):
    return None


BasePlugin.stop_event = property(_stop_event)
BasePlugin.register_cleanup = _register_cleanup
BasePlugin.on_send_message_hook = _on_send_message_hook

_unhook_before_cleanups = BasePlugin.unhook_all


def _unhook_with_cleanups(self):
    _run_cleanups(self)
    self.__dict__.pop("_menu", None)
    self.__dict__.pop("_menu_hooked", None)
    _unhook_before_cleanups(self)


BasePlugin.unhook_all = _unhook_with_cleanups


def _add_menu_item_with_id(self, item):
    number = _add_menu_item(self, item)
    return getattr(item, "item_id", None) or number


def _remove_menu_item_by_id(self, item_id):
    items = self.__dict__.get("_menu", {})
    for number, item in list(items.items()):
        if number == item_id or getattr(item, "item_id", None) == item_id:
            del items[number]


BasePlugin.add_menu_item = _add_menu_item_with_id
BasePlugin.remove_menu_item = _remove_menu_item_by_id


def _install_menu_hooks(plugin, items):
    from java import jint
    from hook_utils import get_private_field
    from android_utils import R

    def of_type(*kinds):
        found = [(n, i) for n, i in list(items.items()) if i.menu_type in kinds]
        return sorted(found, key=lambda pair: -(getattr(pair[1], "priority", 0) or 0))

    def text(value):
        return jclass("java.lang.String")(str(value))

    def icon(item):
        name = getattr(item, "icon", None)
        if name:
            app = jclass("org.telegram.messenger.ApplicationLoader").applicationContext
            found = app.getResources().getIdentifier(str(name), "drawable", app.getPackageName())
            if found:
                return found
        return jclass("org.telegram.messenger.R$drawable").msg_info

    def run(item, values):
        try:
            item.on_click(values)
        except Exception as error:
            plugin.report(error)

    def base(fragment):
        return {"fragment": fragment, "context": fragment.getParentActivity(), "account": fragment.getCurrentAccount()}

    def context(fragment, message=None):
        values = base(fragment)
        kind = str(fragment.getClass().getSimpleName())
        if kind == "ChatActivity":
            values.update(dialog_id=fragment.getDialogId(), message=message,
                          user=fragment.getCurrentUser(), chat=fragment.getCurrentChat())
        elif kind == "ProfileActivity":
            user_id = get_private_field(fragment, "userId") or 0
            chat_id = get_private_field(fragment, "chatId") or 0
            controller = fragment.getMessagesController()
            long_class = jclass("java.lang.Long")
            values.update(dialog_id=user_id if user_id else -chat_id, userId=user_id, chatId=chat_id,
                          user=controller.getUser(long_class.valueOf(user_id)) if user_id else None,
                          chat=controller.getChat(long_class.valueOf(chat_id)) if chat_id else None)
        return values

    class Fill:
        def after_hooked_method(self, param):
            integer = jclass("java.lang.Integer")
            for number, item in of_type(MenuItemType.MESSAGE_CONTEXT_MENU):
                param.args[1].add(integer.valueOf(icon(item)))
                param.args[2].add(text(item.text))
                param.args[3].add(integer.valueOf(number))

    class Selected:
        def before_hooked_method(self, param):
            item = items.get(int(param.args[0]))
            if item is not None:
                chat = param.thisObject
                run(item, context(chat, get_private_field(chat, "selectedObject")))

    def header(field, kind):
        class Header:
            def after_hooked_method(self, param):
                menu = get_private_field(param.thisObject, field)
                if menu is None:
                    return
                for number, item in of_type(kind):
                    add = menu.lazilyAddSubItem if kind == MenuItemType.CHAT_ACTION_MENU else menu.addSubItem
                    add(jint(number), jint(icon(item)), text(item.text))
        return Header()

    class Click:
        def before_hooked_method(self, param):
            item = items.get(int(param.args[0]))
            if item is None:
                return
            run(item, context(jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()))
            param.setResult(None)

    # the three-dot menu of the chat list stands in for both the main menu and the old drawer
    opened = []

    class Options:
        def before_hooked_method(self, param):
            opened.append(param.thisObject)

        def after_hooked_method(self, param):
            del opened[:]

    class Show:
        def before_hooked_method(self, param):
            if not opened:
                return
            fragment = opened.pop()
            for number, item in of_type(MenuItemType.MAIN_MENU, MenuItemType.DRAWER_MENU):
                param.thisObject.add(jint(icon(item)), text(item.text),
                                     R(lambda item=item: run(item, base(fragment))))

    chat_class = jclass("org.telegram.ui.ChatActivity")
    plugin.hook_all_methods(chat_class, "fillMessageMenu", Fill())
    plugin.hook_all_methods(chat_class, "processSelectedOption", Selected())
    plugin.hook_all_methods(chat_class, "createView", header("headerItem", MenuItemType.CHAT_ACTION_MENU))
    plugin.hook_all_methods(jclass("org.telegram.ui.ProfileActivity"), "createActionBarMenu",
                            header("otherItem", MenuItemType.PROFILE_ACTION_MENU))
    plugin.hook_all_methods(jclass("org.telegram.ui.ActionBar.ActionBarMenu"), "onItemClick", Click())
    plugin.hook_all_methods(jclass("org.telegram.ui.DialogsActivity"), "showItemOptions", Options())
    plugin.hook_all_methods(jclass("org.telegram.ui.Components.ItemOptions"), "show", Show())
'''

PLUGIN_SETTINGS = r'''import json

from java import jclass


def _prefs(plugin_id):
    context = jclass("org.telegram.messenger.ApplicationLoader").applicationContext
    return context.getSharedPreferences("mata_plugin_" + str(plugin_id), 0)


def get_setting(plugin_id, key, default=None):
    raw = _prefs(plugin_id).getString(key, None)
    return default if raw is None else json.loads(raw)


def set_setting(plugin_id, key, value):
    _prefs(plugin_id).edit().putString(key, json.dumps(value)).apply()


def get_all_settings(plugin_id):
    return {str(e.getKey()): json.loads(str(e.getValue())) for e in _prefs(plugin_id).getAll().entrySet().toArray()}


def set_all_settings(plugin_id, settings):
    for key, value in settings.items():
        set_setting(plugin_id, key, value)


def clear_settings(plugin_id):
    _prefs(plugin_id).edit().clear().apply()
'''

REQUIREMENTS = r'''"""Installs pure-Python wheels named in __requirements__. There is no pip on the phone."""
import hashlib
import importlib
import io
import json
import os
import shutil
import sys
import urllib.request
import zipfile
from importlib import metadata

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

MAX_WHEEL = 20 * 1024 * 1024


def target_dir():
    from file_utils import get_files_dir
    return os.path.join(get_files_dir(), "pylib")


def _activate(root):
    if os.path.isdir(root):
        for name in os.listdir(root):
            path = os.path.join(root, name)
            if not name.endswith(".tmp") and path not in sys.path:
                sys.path.append(path)


def _installed(requirement):
    try:
        return requirement.specifier.contains(metadata.version(requirement.name), prereleases=True)
    except metadata.PackageNotFoundError:
        return False


def _fetch(url, limit):
    if not url.startswith("https://"):
        raise RuntimeError("only https downloads are allowed")
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise RuntimeError("download is too large")
    return data


def _python_fits(spec):
    return not spec or "%d.%d.%d" % sys.version_info[:3] in SpecifierSet(spec)


def _pick(requirement):
    name = canonicalize_name(requirement.name)
    info = json.loads(_fetch("https://pypi.org/pypi/%s/json" % name, 30 * 1024 * 1024))
    found = []
    for files in info["releases"].values():
        for item in files:
            if not item["filename"].endswith("-none-any.whl") or item.get("yanked"):
                continue
            _, version, _, tags = parse_wheel_filename(item["filename"])
            if (any(tag.interpreter.startswith("py3") for tag in tags) and requirement.specifier.contains(version)
                    and _python_fits(item.get("requires_python"))):
                found.append((Version(str(version)), item))
    if not found:
        raise RuntimeError("%s: no pure-Python version that fits this phone" % requirement)
    return max(found, key=lambda pair: pair[0])


def _install(requirement, root, seen):
    name = canonicalize_name(requirement.name)
    if name in seen:
        return
    seen.add(name)
    if _installed(requirement):
        return
    version, item = _pick(requirement)
    data = _fetch(item["url"], MAX_WHEEL)
    if hashlib.sha256(data).hexdigest() != item["digests"]["sha256"]:
        raise RuntimeError("%s: the download is damaged" % name)
    final = os.path.join(root, name)
    temp = final + ".tmp"
    shutil.rmtree(temp, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(data)) as wheel:
        wheel.extractall(temp)
    shutil.rmtree(final, ignore_errors=True)
    os.rename(temp, final)
    if final not in sys.path:
        sys.path.append(final)
    importlib.invalidate_caches()
    for dependency in metadata.PathDistribution.at(_dist_info(final)).requires or []:
        child = Requirement(dependency)
        if child.marker is None or any(child.marker.evaluate({"extra": extra})
                                       for extra in (requirement.extras or {""})):
            _install(child, root, seen)


def _dist_info(folder):
    from pathlib import Path
    return next(Path(folder).glob("*.dist-info"))


def ensure(path):
    """Raises when a requirement of the plugin file cannot be met."""
    from extera_utils.metadata_parser import get_metadata
    root = target_dir()
    _activate(root)
    wanted = get_metadata(path).get("requirements")
    if not wanted:
        return
    if isinstance(wanted, str):
        # "a>=1,<2, b" : a part that starts with an operator continues the previous one
        parts = []
        for part in (p.strip() for p in wanted.replace("\n", ",").split(",")):
            if parts and part[:1] in "<>=!~":
                parts[-1] += "," + part
            elif part:
                parts.append(part)
        wanted = parts
    os.makedirs(root, exist_ok=True)
    seen = set()
    for spec in wanted:
        _install(Requirement(spec), root, seen)
'''

LOADER = r'''

_load_without_requirements = load


def load(path):
    if path not in _loaded:
        import mata_requirements
        mata_requirements.ensure(path)
    _load_without_requirements(path)
'''


def add_more(python, read_text, write_text):
    for name, code in (("base_plugin.py", BASE), ("mata_loader.py", LOADER)):
        target = python / name
        write_text(target, read_text(target) + code)
    write_text(python / "plugin_settings.py", PLUGIN_SETTINGS)
    write_text(python / "mata_requirements.py", REQUIREMENTS)
