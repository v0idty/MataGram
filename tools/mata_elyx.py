# exteraGram compatibility, part 6: structured .elyx / .eaf plugins (zip archives)
ELYX = r'''"""Runs .elyx plugins. An archive is unpacked next to a small .py stub, so the plugin
list, switches, settings and logs treat it like any other plugin."""
import ast
import builtins
import importlib
import importlib.abc
import importlib.util
import json
import os
import re
import shutil
import sys
import types
import zipfile

import yaml

NAMESPACE = "ElyxPlugins"
MAX_UNPACKED = 100 * 1024 * 1024
FIELDS = ("name", "description", "version", "author", "icon", "app_version", "sdk_version", "category")


def base_dir():
    from file_utils import get_files_dir
    return os.path.join(get_files_dir(), "elyx")


def _parse(name, text):
    if name.endswith(".json"):
        return json.loads(text)
    if name.endswith((".yaml", ".yml")):
        return yaml.safe_load(text)
    if name.endswith(".py"):
        found = {}
        for node in ast.parse(text).body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        try:
                            found[target.id.strip("_")] = ast.literal_eval(node.value)
                        except ValueError:
                            pass
        return found
    return {}


def _first(names, stem):
    for suffix in (".yaml", ".yml", ".json"):
        if stem + suffix in names:
            return stem + suffix
    return None


def read(path):
    """(refmap, metainfo) of an archive; nothing from it is executed."""
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        if any(item.flag_bits & 1 for item in archive.infolist()):
            raise ValueError("Зашифрованные архивы не поддерживаются")

        def text(name):
            if archive.getinfo(name).file_size > 1024 * 1024:
                raise ValueError("%s слишком большой" % name)
            return archive.read(name).decode("utf-8")

        ref = _first(names, "refmap")
        refmap = (_parse(ref, text(ref)) or {}) if ref else {}
        meta_name = refmap.get("metainfo") or _first(names, "metainfo")
        if not meta_name or meta_name not in names:
            raise ValueError("В архиве нет metainfo")
        meta = {str(k).strip("_"): v for k, v in (_parse(meta_name, text(meta_name)) or {}).items()}
    identifier = meta.get("id")
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,31}", identifier):
        raise ValueError("В metainfo нет правильного id")
    return refmap, meta


def _extract(path, target):
    shutil.rmtree(target, ignore_errors=True)
    with zipfile.ZipFile(path) as archive:
        total = 0
        for item in archive.infolist():
            parts = item.filename.replace("\\", "/").split("/")
            if item.filename.startswith("/") or ".." in parts:
                raise ValueError("Опасный путь в архиве: %s" % item.filename)
            total += item.file_size
        if total > MAX_UNPACKED:
            raise ValueError("Архив слишком большой")
        archive.extractall(target)


def unpack(path):
    """Unpacks into <id>.new and turns the file at path into the stub. Returns the id."""
    _, meta = read(path)
    identifier = meta["id"]
    _extract(path, os.path.join(base_dir(), identifier + ".new"))
    lines = ["__id__ = %r" % identifier]
    for key in FIELDS:
        if meta.get(key) is not None:
            lines.append("__%s__ = %r" % (key, str(meta[key])))
    wanted = meta.get("requirements")
    if wanted:
        lines.append("__requirements__ = %r" % (wanted if isinstance(wanted, str) else ",".join(map(str, wanted))))
    lines += ["__elyx__ = True", "", "import mata_elyx", "Plugin = mata_elyx.load_plugin(__id__)", ""]
    with open(path, "w", encoding="utf-8") as stub:
        stub.write("\n".join(lines))
    return identifier


class _Data(types.ModuleType):
    def __getitem__(self, key):
        return self._data[key]

    def get(self, key, default=None):
        return self._data.get(key, default)

    def __contains__(self, key):
        return key in self._data


class _Package(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, identifier, root, search):
        self.identifier, self.root, self.search = identifier, root, search
        self.prefix = "%s.%s" % (NAMESPACE, identifier)
        self.facade = None
        # plugin modules get their own import, so "from helpers import x" stays inside the plugin
        self.builtins = dict(vars(builtins), __import__=self._import)

    def locate(self, name):
        relative = os.path.join(*name.split("."))
        for folder in self.search:
            path = os.path.join(folder, relative)
            if os.path.isfile(path + ".py"):
                return path + ".py", False
            if os.path.isdir(path):
                return path, True
            for suffix in (".yaml", ".yml", ".json", ".txt"):
                if os.path.isfile(path + suffix):
                    return path + suffix, False
        return None

    def _import(self, name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0:
            if name == "elyx":
                return self.facade
            top = name.split(".")[0]
            if top not in sys.builtin_module_names and self.locate(top):
                full = "%s.%s" % (self.prefix, name)
                module = importlib.import_module(full)
                if fromlist:
                    return builtins.__import__(full, globals, locals, fromlist, 0)
                return sys.modules["%s.%s" % (self.prefix, top)] if module else None
        return builtins.__import__(name, globals, locals, fromlist, level)

    def find_spec(self, fullname, path=None, target=None):
        if not fullname.startswith(self.prefix + "."):
            return None
        found = self.locate(fullname[len(self.prefix) + 1:])
        if found is None:
            return None
        spec = importlib.util.spec_from_loader(fullname, self, origin=found[0], is_package=found[1])
        if found[1]:
            spec.submodule_search_locations = [found[0]]
        return spec

    def create_module(self, spec):
        return None if spec.origin.endswith(".py") or os.path.isdir(spec.origin) else _Data(spec.name)

    def exec_module(self, module):
        path = module.__spec__.origin
        if os.path.isdir(path):
            path = os.path.join(path, "__init__.py")
            if not os.path.isfile(path):
                return
        with open(path, encoding="utf-8") as source:
            text = source.read()
        if path.endswith(".py"):
            module.__file__ = path
            module.__dict__["__builtins__"] = self.builtins
            exec(compile(text, path, "exec"), module.__dict__)
        elif path.endswith(".txt"):
            module._data = {"content": text}
            module.content = text
        else:
            data = _parse(path, text)
            module._data = data if isinstance(data, dict) else {"content": data}
            for key, value in module._data.items():
                if isinstance(key, str) and not key.startswith("_"):
                    setattr(module, key, value)


_packages = {}


def _install_wheels(root, folder):
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".whl"):
            continue
        if not name.endswith("-none-any.whl"):
            raise ValueError("Пакет %s с нативным кодом не поддерживается" % name)
        target = os.path.join(root, ".wheels", name[:-4])
        _extract(os.path.join(folder, name), target)
        if target not in sys.path:
            sys.path.append(target)


def _release(identifier):
    old = _packages.pop(identifier, None)
    if old is None:
        return
    if old in sys.meta_path:
        sys.meta_path.remove(old)
    for name in list(sys.modules):
        if name == old.prefix or name.startswith(old.prefix + "."):
            del sys.modules[name]
    sys.path[:] = [p for p in sys.path if not p.startswith(old.root + os.sep)]


def load_plugin(identifier):
    """Imports the archive's main module and returns its plugin class."""
    from base_plugin import BasePlugin
    _release(identifier)
    root = os.path.join(base_dir(), identifier)
    if os.path.isdir(root + ".new"):
        shutil.rmtree(root, ignore_errors=True)
        os.rename(root + ".new", root)

    def inside(value):
        path = os.path.realpath(os.path.join(root, str(value)))
        if not path.startswith(os.path.realpath(root) + os.sep):
            raise ValueError("Путь вне плагина: %s" % value)
        return path

    def load_file(name):
        with open(inside(name), encoding="utf-8") as source:
            return _parse(name, source.read()) or {}

    names = set(os.listdir(root))
    ref = _first(names, "refmap")
    refmap = load_file(ref) if ref else {}
    meta = load_file(refmap.get("metainfo") or _first(names, "metainfo"))
    meta = {str(k).strip("_"): v for k, v in meta.items()}
    main = inside(refmap.get("main") or "main.py")
    package = _Package(identifier, root, [os.path.dirname(main)] + ([root] if os.path.dirname(main) != root else []))

    for name, path in ((NAMESPACE, base_dir()), (package.prefix, root)):
        module = sys.modules.get(name) or types.ModuleType(name)
        module.__path__ = [path]
        sys.modules[name] = module
    sys.meta_path.insert(0, package)
    _packages[identifier] = package
    if refmap.get("wheels"):
        _install_wheels(root, inside(refmap["wheels"]))
    package.facade = _facade(package, inside, load_file, refmap, meta)

    entry = os.path.splitext(os.path.basename(main))[0]
    module = importlib.import_module("%s.%s" % (package.prefix, entry))
    for value in vars(module).values():
        if isinstance(value, type) and issubclass(value, BasePlugin) and value is not BasePlugin \
                and value.__module__.startswith(package.prefix + "."):
            return value
    raise ValueError("В главном файле нет класса BasePlugin")


def _facade(package, inside, load_file, refmap, meta):
    from elyxcore.public import Strings, SettingsController, proxies

    facade = types.ModuleType("elyx")
    facade.refmap, facade.metainfo = refmap, meta
    facade.settings = SettingsController(package.identifier)
    facade.SettingsController, facade.Strings = SettingsController, Strings
    facade.import_module = lambda name, pkg=None: package._import(name, fromlist=("*",)) \
        if not name.startswith(".") else importlib.import_module(name, pkg)

    strings = {}
    if refmap.get("strings"):
        path = inside(refmap["strings"])
        if os.path.isdir(path):
            for name in os.listdir(path):
                strings[name.split(".")[0]] = load_file(os.path.join(refmap["strings"], name))
        else:
            strings = load_file(refmap["strings"])
    facade.strings = Strings(strings)

    try:
        from elyxcore import assets
        facade.Asset, facade.Assets = assets.Asset, assets.Assets
        if refmap.get("assets"):
            facade.assets = assets.Assets(inside(refmap["assets"]))
    except ImportError as error:
        from android_utils import log
        log("elyx assets: %s" % error)
    for name, value in proxies().items():
        setattr(facade, name, value)
    return facade
'''

PUBLIC = r'''"""The parts of the elyx module that do not depend on one plugin."""
from java import dynamic_proxy, jclass

import plugin_settings


class SettingsController:
    def __init__(self, plugin_id):
        self.plugin_id = plugin_id

    def get_settings(self):
        return plugin_settings.get_all_settings(self.plugin_id)

    def get_setting(self, key, default=None):
        return plugin_settings.get_setting(self.plugin_id, key, default)

    def set_setting(self, key, value, reload_settings=False):
        plugin_settings.set_setting(self.plugin_id, key, value)
        if reload_settings:
            fragment = jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()
            reload = getattr(fragment, "reloadSettings", None)
            if reload is not None:
                reload()

    def clear_settings(self):
        plugin_settings.clear_settings(self.plugin_id)

    get = __call__ = get_setting
    set = set_setting

    def __getitem__(self, key):
        return self.get_setting(key)

    def __setitem__(self, key, value):
        self.set_setting(key, value)


class Strings:
    def __init__(self, all_strings):
        self.all_strings = all_strings

    @staticmethod
    def get_current_language():
        return str(jclass("java.util.Locale").getDefault().getLanguage())

    def get_with_locale(self, key, default=None, locale=None):
        english = self.all_strings.get("en", self.all_strings)
        table = self.all_strings.get(locale or self.get_current_language(), english)
        value = table.get(key)
        if value is None:
            value = default if default is not None else english.get(key, key)
        return value

    get = get_with_locale

    def __getitem__(self, key):
        return self.get_with_locale(key)

    def __getattr__(self, key):
        if key.startswith("__") or key == "all_strings":
            raise AttributeError(key)
        return self.get_with_locale(key)

    def __call__(self, key, *args, default=None, locale=None, **kwargs):
        value = self.get_with_locale(key, default, locale)
        if isinstance(value, str) and (args or kwargs):
            value = value.format(*args, **kwargs)
        return value


def _proxy(interface, method, returns=False):
    class Proxy(dynamic_proxy(interface)):
        def __init__(self, function):
            super().__init__()
            self.function = function

    def call(self, *args):
        result = self.function(*args)
        return result if returns else None

    setattr(Proxy, method, call)
    return Proxy


def proxies():
    found = {}
    for name, path, method, returns in (
            ("Runnable", "java.lang.Runnable", "run", False),
            ("OnClickListener", "android.view.View$OnClickListener", "onClick", False),
            ("Callback", "org.telegram.messenger.Utilities$Callback", "run", False),
            ("Callback2", "org.telegram.messenger.Utilities$Callback2", "run", False),
            ("Callback3", "org.telegram.messenger.Utilities$Callback3", "run", False),
            ("CallbackReturn", "org.telegram.messenger.Utilities$CallbackReturn", "run", True)):
        try:
            found[name] = _proxy(jclass(path), method, returns)
        except Exception:
            pass
    return found
'''

LOADER = r'''

import zipfile as _zipfile

_read_plain_id, _read_plain_meta, _read_plain_all = read_id, read_meta, read_all_meta


def read_id(path):
    if _zipfile.is_zipfile(path):
        import mata_elyx
        return mata_elyx.unpack(path)
    return _read_plain_id(path)


def read_meta(path, key):
    if _zipfile.is_zipfile(path):
        import mata_elyx
        return str(mata_elyx.read(path)[1].get(key) or "")
    return _read_plain_meta(path, key)


def read_all_meta(path):
    return _read_plain_all(path)
'''

CLASSES = r'''

_scope_of_file = _scope


def _scope(module):
    if module.startswith("ElyxPlugins."):
        from extera_utils import lifecycle
        return lifecycle._scopes.get(module.split(".")[1])
    return _scope_of_file(module)
'''


def add_elyx(library, python, read_text, write_text, replace_once):
    def change(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    (python / "elyxcore").mkdir(exist_ok=True)
    write_text(python / "elyxcore" / "__init__.py", "")
    write_text(python / "elyxcore" / "public.py", PUBLIC)
    write_text(python / "mata_elyx.py", ELYX)
    for name, code in (("mata_loader.py", LOADER), ("extera_utils/classes.py", CLASSES)):
        write_text(python / name, read_text(python / name) + code)

    ui = library / "src" / "main" / "java" / "org" / "telegram" / "ui"
    change(ui / "MataPluginInstall.java", '!fileName.toLowerCase().endsWith(".plugin")) return false;',
           '!fileName.toLowerCase().matches(".*\\\\.(plugin|elyx|eaf|elyx\\\\.zip|eaf\\\\.zip)")) return false;',
           "the archive opener")
    change(ui / "MataPlugins.java", "total > 2 * 1024 * 1024", "total > 30 * 1024 * 1024", "the plugin size limit")
