# exteraGram compatibility, part 3: missing BasePlugin API and extra libraries
BASE = r'''

# hook filters: the callback runs only when every filter passes
class HookFilterData:
    def __init__(self, filter_type, arg_index=None, value=None, clazz=None, items=()):
        self.filter_type, self.arg_index = filter_type, arg_index
        self.value, self.clazz, self.items = value, clazz, items

    @property
    def filter_data(self):
        return self

    def passes(self, param):
        kind = self.filter_type
        if kind == "or":
            return any(item.filter_data.passes(param) for item in self.items)
        if kind == "condition":
            raise NotImplementedError("HookFilter.Condition is not supported in MataGram")
        if kind.startswith("result"):
            value = param.getResult()
        else:
            if self.arg_index >= len(param.args):
                return False
            value = param.args[self.arg_index]
        test = kind.split("_", 1)[1]
        if test == "is_null":
            return value is None
        if test == "not_null":
            return value is not None
        if test == "is_true":
            return value is not None and bool(value)
        if test == "is_false":
            return value is not None and not bool(value)
        if test == "instance_of":
            return isinstance(value, self.clazz)
        if test == "equal":
            return value == self.value
        return value != self.value


class HookFilter:
    RESULT_IS_NULL = HookFilterData("result_is_null")
    RESULT_IS_TRUE = HookFilterData("result_is_true")
    RESULT_IS_FALSE = HookFilterData("result_is_false")
    RESULT_NOT_NULL = HookFilterData("result_not_null")

    ResultIsInstanceOf = staticmethod(lambda clazz: HookFilterData("result_instance_of", clazz=clazz))
    ResultEqual = staticmethod(lambda value: HookFilterData("result_equal", value=value))
    ResultNotEqual = staticmethod(lambda value: HookFilterData("result_not_equal", value=value))
    ArgumentIsNull = staticmethod(lambda index: HookFilterData("arg_is_null", index))
    ArgumentIsTrue = staticmethod(lambda index: HookFilterData("arg_is_true", index))
    ArgumentIsFalse = staticmethod(lambda index: HookFilterData("arg_is_false", index))
    ArgumentNotNull = staticmethod(lambda index: HookFilterData("arg_not_null", index))
    ArgumentIsInstanceOf = staticmethod(lambda index, clazz: HookFilterData("arg_instance_of", index, clazz=clazz))
    ArgumentEqual = staticmethod(lambda index, value: HookFilterData("arg_equal", index, value=value))
    ArgumentNotEqual = staticmethod(lambda index, value: HookFilterData("arg_not_equal", index, value=value))
    Condition = staticmethod(lambda condition, object=None: HookFilterData("condition", value=condition))
    Or = staticmethod(lambda *items: HookFilterData("or", items=items))


def hook_filters(*filters):
    if len(filters) == 1 and isinstance(filters[0], list):
        filters = filters[0]

    def decorator(func):
        func.__hook_filters__ = list(filters)
        return func

    return decorator


class BaseHook(MethodHook):
    def __init__(self, plugin=None, *, before=None, after=None, before_filters=None, after_filters=None):
        self.plugin = plugin
        if before is not None:
            self.before_hooked_method = hook_filters(list(before_filters or []))(lambda param: before(param))
        if after is not None:
            self.after_hooked_method = hook_filters(list(after_filters or []))(lambda param: after(param))


def _filtered(name, inner):
    def run(self, param):
        action = getattr(self.hook, name, None)
        try:
            if not all(f.filter_data.passes(param) for f in getattr(action, "__hook_filters__", ())):
                return
        except Exception as error:
            self.plugin.report(error)
            return
        inner(self, param)
    return run


_Safe.before_hooked_method = _filtered("before_hooked_method", _Safe.before_hooked_method)
_Safe.after_hooked_method = _filtered("after_hooked_method", _Safe.after_hooked_method)


# settings backup
def _export_settings(self):
    import json
    result = {}
    for entry in self._prefs().getAll().entrySet().toArray():
        result[str(entry.getKey())] = json.loads(str(entry.getValue()))
    return result


def _import_settings(self, settings, reload_settings=True):
    for key, value in settings.items():
        self.set_setting(key, value)
    if reload_settings:
        fragment = jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()
        reload = getattr(fragment, "reloadSettings", None)
        if reload is not None:
            reload()


def _client(self, account=None):
    from client_utils import get_client
    return get_client(account)


BasePlugin.export_settings = _export_settings
BasePlugin.import_settings = _import_settings
BasePlugin.client = _client


# post_request_hook and remove_hook
def _post_request_hook(self, request_name, account, response, error):
    return None


def _wrap_delegate(plugin, name, account, original):
    from java import dynamic_proxy

    class Delegate(dynamic_proxy(jclass("org.telegram.tgnet.RequestDelegate"))):
        def run(self, response, error):
            try:
                result = plugin.post_request_hook(name, account, response, error)
                if result is not None:
                    if result.strategy == HookStrategy.CANCEL:
                        return
                    if result.strategy in (HookStrategy.MODIFY, HookStrategy.MODIFY_FINAL):
                        response = getattr(result, "response", response)
                        error = getattr(result, "error", error)
            except Exception as problem:
                plugin.report(problem)
            original.run(response, error)

    return Delegate()


_add_hook_without_post = BasePlugin.add_hook


def _add_hook_with_post(self, name, match_substring=False, priority=0):
    _add_hook_without_post(self, name, match_substring, priority)
    overridden = getattr(self.post_request_hook, "__func__", None) is not _post_request_hook
    if not overridden or self.__dict__.get("_post_hooked"):
        return
    self._post_hooked = True
    plugin = self

    class Post:
        def before_hooked_method(self, param):
            from hook_utils import get_private_field
            actual = str(param.args[0].getClass().getSimpleName())
            if param.args[1] is None:
                return
            if not any(n in actual if part else n == actual for n, part in plugin._requests):
                return
            account = get_private_field(param.thisObject, "currentAccount")
            param.args[1] = _wrap_delegate(plugin, actual, account, param.args[1])

    self.hook_all_methods(jclass("org.telegram.tgnet.ConnectionsManager"), "sendRequestInternal", Post())


def _remove_hook(self, name):
    hooks = self.__dict__.get("_requests")
    if hooks:
        # edited in place: the installed hooks keep a reference to this list
        hooks[:] = [hook for hook in hooks if hook[0] != name]


BasePlugin.post_request_hook = _post_request_hook
BasePlugin.add_hook = _add_hook_with_post
BasePlugin.remove_hook = _remove_hook


def _on_app_event(self, event_type):
    pass


BasePlugin.on_app_event = _on_app_event
'''

LOADER = r'''

def _app_event(plugin, event):
    try:
        plugin.on_app_event(event)
    except Exception as error:
        plugin.report(error)


def _watch_app(plugin):
    import base_plugin
    from java import jclass
    if getattr(plugin.on_app_event, "__func__", None) is base_plugin._on_app_event:
        return
    activity = jclass("org.telegram.ui.LaunchActivity")
    for method, event in (("onPause", base_plugin.AppEvent.PAUSE), ("onResume", base_plugin.AppEvent.RESUME)):
        class Watch:
            def after_hooked_method(self, param, event=event):
                _app_event(plugin, event)

        plugin.hook_all_methods(activity, method, Watch())
    _app_event(plugin, base_plugin.AppEvent.START)


_load_events = load
_unload_events = unload


def load(path):
    fresh = path not in _loaded
    _load_events(path)
    if fresh:
        try:
            _watch_app(_loaded[path])
        except Exception as error:
            _loaded[path].report(error)


def unload(path):
    import base_plugin
    plugin = _loaded.get(path)
    if plugin is not None:
        _app_event(plugin, base_plugin.AppEvent.STOP)
    _unload_events(path)
'''

# pure Python packages only, so every ABI builds
PIP = ["six", "cachetools", "tenacity", "pyparsing", "toml", "python-slugify",
       "pyotp", "tinydb", "rich", "chardet", "pydantic<2"]


# helpers exteraGram plugins import that were missing here
HELPERS = {
    "mata_loader.py": r'''

def custom_view(path, index, context):
    item = _shown[path][index]
    if item.get("view") is not None:
        return item["view"]
    factory = item.get("factory")
    if factory is None:
        return None
    try:
        return factory.build_view(context, item.get("factory_args"))
    except Exception as error:
        _loaded[path].report(error)
        return None
''',
    "ui/settings.py": r'''

class SimpleSettingFactory:
    """A settings row drawn by the plugin itself."""

    def __init__(self, create_view=None, bind_view=None, is_clickable=False, create_item=None,
                 on_click=None, **extra):
        self.create_view, self.bind_view = create_view, bind_view
        self.is_clickable, self.create_item, self.on_click = is_clickable, create_item, on_click

    def build_view(self, context, args=None):
        if self.create_view is None:
            return None
        view = _call_prefix(self.create_view, (context, None, 0, 0, None))
        if view is not None and self.bind_view is not None:
            item = _call_prefix(self.create_item, (None, None, args)) if self.create_item else args
            _call_prefix(self.bind_view, (view, item, False, None, None))
        return view

    def __call__(self, *args, **extra):
        return Custom(factory=self, factory_args=args or None)


PluginItemFactory = SimpleSettingFactory


def _call_prefix(function, values):
    # plugins declare only as many leading parameters as they need
    import inspect
    parameters = inspect.signature(function).parameters.values()
    if any(p.kind == p.VAR_POSITIONAL for p in parameters):
        return function(*values)
    return function(*values[:sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in parameters)])


def Custom(item=None, view=None, factory=None, on_click=None, factory_args=None, **extra):
    if on_click is None and factory is not None:
        on_click = factory.on_click
    return _item("custom", {"view": view, "factory": factory, "factory_args": factory_args,
                            "on_click": on_click})


def Slider(key, text, default=0, min=0, max=100, step=1, on_change=None, **extra):
    return _item("slider", dict(extra, key=key, text=text, default=default, min=min, max=max,
                                step=step, on_change=on_change))
''',
    "markdown_utils.py": r'''

from html.parser import HTMLParser

_HTML_TAGS = {
    "b": "BOLD", "strong": "BOLD", "i": "ITALIC", "em": "ITALIC", "u": "UNDERLINE", "ins": "UNDERLINE",
    "s": "STRIKETHROUGH", "strike": "STRIKETHROUGH", "del": "STRIKETHROUGH", "code": "CODE", "pre": "PRE",
    "a": "TEXT_LINK", "tg-spoiler": "SPOILER", "spoiler": "SPOILER", "tg-emoji": "CUSTOM_EMOJI",
}


class _Html(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.length, self.open, self.entities = [], 0, [], []

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.handle_data("\n")
        elif tag in _HTML_TAGS:
            self.open.append((tag, self.length, dict(attrs)))

    def handle_endtag(self, tag):
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i][0] != tag:
                continue
            _, start, attrs = self.open.pop(i)
            kind = TLEntityType[_HTML_TAGS[tag]]
            entity = RawEntity(kind, start, self.length - start)
            if kind == TLEntityType.TEXT_LINK:
                entity.url = attrs.get("href")
                if not entity.url:
                    return
            if kind == TLEntityType.CUSTOM_EMOJI:
                if not str(attrs.get("emoji-id", "")).isdigit():
                    return
                entity.document_id = int(attrs["emoji-id"])
            if entity.length > 0:
                self.entities.append(entity)
            return

    def handle_data(self, data):
        self.parts.append(data)
        self.length += to_utf16_len(data)


def parse_html(html):
    parser = _Html()
    parser.feed(html)
    parser.close()
    entities = sorted(parser.entities, key=lambda e: e.offset)
    return ParsedMessage("".join(parser.parts), tuple(entities))
''',
    "hook_utils.py": r'''

def set_field(obj, field_name, new_value):
    return set_private_field(obj, field_name, new_value)
''',
    "android_utils.py": r'''

def get_context():
    return jclass("org.telegram.messenger.ApplicationLoader").applicationContext


def get_activity():
    return jclass("org.telegram.ui.LaunchActivity").instance


def safe_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception:
        import traceback
        log(traceback.format_exc())
        return None


class OnTouchListener(dynamic_proxy(jclass("android.view.View$OnTouchListener"))):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def onTouch(self, view, event):
        return bool(safe_call(self.func, view, event))


class OnKeyListener(dynamic_proxy(jclass("android.view.View$OnKeyListener"))):
    def __init__(self, func):
        super().__init__()
        self.func = func

    def onKey(self, view, code, event):
        return bool(safe_call(self.func, view, code, event))


class OnSeekBarChangeListener(dynamic_proxy(jclass("android.widget.SeekBar$OnSeekBarChangeListener"))):
    def __init__(self, on_progress=None, on_start=None, on_stop=None):
        super().__init__()
        self.on_progress, self.on_start, self.on_stop = on_progress, on_start, on_stop

    def onProgressChanged(self, bar, progress, from_user):
        if self.on_progress:
            safe_call(self.on_progress, bar, progress, from_user)

    def onStartTrackingTouch(self, bar):
        if self.on_start:
            safe_call(self.on_start, bar)

    def onStopTrackingTouch(self, bar):
        if self.on_stop:
            safe_call(self.on_stop, bar)
''',
    "client_utils.py": r'''

def get_current_fragment():
    return get_last_fragment()


def show_error_bulletin(message, fragment=None):
    from ui.bulletin import BulletinHelper
    BulletinHelper.show_error(message, fragment)


def show_info_bulletin(message, fragment=None):
    from ui.bulletin import BulletinHelper
    BulletinHelper.show_info(message, fragment)
''',
    "file_utils.py": r'''

def get_plugin_dir(plugin_id):
    path = os.path.join(get_plugins_dir(), "data", os.path.basename(str(plugin_id)))
    os.makedirs(path, exist_ok=True)
    return path


def get_plugin_cache_dir(plugin_id):
    path = os.path.join(get_cache_dir(), "plugins", os.path.basename(str(plugin_id)))
    os.makedirs(path, exist_ok=True)
    return path
''',
}


# intent and file hooks on top of the method hooking the engine already has
INTENTS = r'''import inspect
from urllib.parse import parse_qsl

from android_utils import log
from base_plugin import BasePlugin, MethodHook
from java import jclass

_handlers = []
_engine = None


class _Handle:
    def __init__(self, info, before):
        self.info, self.before = info, before
        self.handler_id = str(id(self))

    def unhandle(self):
        if self in _handlers:
            _handlers.remove(self)


def _path_args(template, path):
    if template is None:
        return {}
    wanted = [p for p in str(template).split("/") if p]
    actual = [p for p in (path or "").split("/") if p]
    if len(wanted) != len(actual):
        return None
    found = {}
    for want, got in zip(wanted, actual):
        if want.startswith("{") and want.endswith("}"):
            found[want[1:-1]] = got
        elif want != got:
            return None
    return found


def _match(info, context):
    for key in ("scheme", "host"):
        wanted = getattr(info, key)
        if wanted and str(wanted).lower() != str(context[key] or "").lower():
            return None
    if info.action and info.action != context["action"]:
        return None
    found = _path_args(info.path, context["path"])
    if found is None:
        return None
    values = dict(context["query_args"])
    values.update(found)
    if any(name not in values for name in info.required_path_args_names or ()):
        return None
    return values


def _call(callback, values):
    parameters = inspect.signature(callback).parameters.values()
    if any(p.kind == p.VAR_KEYWORD for p in parameters):
        return callback(**values)
    return callback(**{p.name: values[p.name] for p in parameters if p.name in values})


def _dispatch(context, before):
    ordered = sorted(_handlers, key=lambda h: -(h.info.priority or 0))
    for handle in ordered:
        if handle.before != before:
            continue
        try:
            values = _match(handle.info, context)
            if values is None:
                continue
            values.update(context)
            if _call(handle.info.callback, values) is True and before:
                return True
        except Exception as error:
            log("intent handler: %s" % error)
    return False


def _context(intent):
    data = intent.getData()
    if data is None:
        return None
    text = str(data.toString())
    query = text.split("?", 1)[1].split("#", 1)[0] if "?" in text else ""

    def part(value):
        return None if value is None else str(value)

    return {"intent": intent, "scheme": part(data.getScheme()), "host": part(data.getHost()),
            "path": part(data.getPath()), "action": part(intent.getAction()),
            "query_args": dict(parse_qsl(query, keep_blank_values=True))}


class _IntentHook(MethodHook):
    # only the longest overload: the shorter one calls it
    def before_hooked_method(self, param):
        if len(param.args) != 7 or param.args[0] is None or not _handlers:
            return
        context = _context(param.args[0])
        if context is not None and _dispatch(context, True):
            param.setResult(False)

    def after_hooked_method(self, param):
        if len(param.args) != 7 or param.args[0] is None or not _handlers:
            return
        context = _context(param.args[0])
        if context is not None:
            _dispatch(context, False)


class IntentsManager:
    class HandlerInfo:
        def __init__(self, callback, scheme=None, host=None, path=None, required_path_args_names=None,
                     action=None, priority=0):
            self.callback, self.scheme, self.host, self.path = callback, scheme, host, path
            self.required_path_args_names = list(required_path_args_names or ())
            self.action, self.priority = action, priority

    @staticmethod
    def _add(info, before):
        global _engine
        if _engine is None:
            engine = BasePlugin()
            engine.hook_all_methods(jclass("org.telegram.ui.LaunchActivity"), "handleIntent", _IntentHook())
            _engine = engine
        handle = _Handle(info, before)
        _handlers.append(handle)
        return handle

    @staticmethod
    def new_global_before_handler(info):
        return IntentsManager._add(info, True)

    @staticmethod
    def new_global_after_handler(info):
        return IntentsManager._add(info, False)

    @staticmethod
    def unhandle(handler_id):
        key = str(getattr(handler_id, "handler_id", handler_id))
        _handlers[:] = [h for h in _handlers if h.handler_id != key]
'''

FILES = r'''

from enum import Enum

_file_handlers = []
_file_engine = None


class _FileArgs:
    def __init__(self, **values):
        self.__dict__.update(values)

    def __getitem__(self, key):
        return self.__dict__[key]


class FilesController:
    class Place(Enum):
        UNKNOWN = 1
        ChatActivity = 2
        FilteredSearchView = 3
        SharedMediaLayout = 4
        SearchDownloadsContainer = 5
        ChannelAdminLogActivity = 6

    class FileInfo:
        def __init__(self, ext, on_click, whitelist_places=None, blacklist_places=None, get_icon=None):
            if whitelist_places and blacklist_places:
                raise ValueError("Cannot use whitelist_places with blacklist_places together")
            if get_icon is not None:
                raise ValueError("Custom file icons are not supported by this app version")
            self.ext = str(ext).lstrip(".").lower()
            self.on_click = on_click
            self.whitelist_places = list(whitelist_places or ())
            self.blacklist_places = list(blacklist_places or ())

    @staticmethod
    def icons_supported():
        return False

    @staticmethod
    def register(info, **options):
        global _file_engine
        if not isinstance(info, FilesController.FileInfo):
            info = FilesController.FileInfo(info, **options)
        if _file_engine is None:
            from base_plugin import BasePlugin
            engine = BasePlugin()
            utils = jclass("org.telegram.messenger.AndroidUtilities")
            for name in ("openDocument", "openForView"):
                engine.hook_all_methods(utils, name, _open_hook(name))
            _file_engine = engine
        secret = str(id(info))
        _file_handlers.append((secret, info))
        return secret

    @staticmethod
    def unregister(ext, secret=None):
        ext = str(ext).lstrip(".").lower()
        _file_handlers[:] = [(s, i) for s, i in _file_handlers
                             if not (i.ext == ext and (secret is None or s == secret))]


def _open_hook(method):
    from base_plugin import MethodHook

    class Open(MethodHook):
        def before_hooked_method(self, param):
            if _file_handlers and _dispatch_file(param.args):
                param.setResult(None if method == "openDocument" else True)

    return Open()


def _dispatch_file(args):
    message = args[0] if len(args) else None
    if message is None or getattr(message, "messageOwner", None) is None:
        return False
    name = str(message.getDocumentName() or message.getFileName() or "")
    loader = jclass("org.telegram.messenger.FileLoader").getInstance(message.currentAccount)
    file = loader.getPathToMessage(message.messageOwner)
    if file is None or not file.exists():
        return False
    fragment = jclass("org.telegram.ui.LaunchActivity").getSafeLastFragment()
    kind = "" if fragment is None else str(fragment.getClass().getSimpleName())
    place = FilesController.Place.__members__.get(kind, FilesController.Place.UNKNOWN)
    for _, info in list(_file_handlers):
        if not name.lower().endswith("." + info.ext):
            continue
        if info.whitelist_places and place not in info.whitelist_places:
            continue
        if place in info.blacklist_places:
            continue
        try:
            info.on_click(_FileArgs(place=place, file=file, file_name=name, message=message,
                                    activity=jclass("org.telegram.ui.LaunchActivity").instance,
                                    parent_fragment=fragment))
            return True
        except Exception as error:
            log_file_error(error)
    return False


def log_file_error(error):
    from android_utils import log
    log("file handler: %s" % error)
'''

PLUGIN_METHODS = r'''

class IntentHookType:
    BEFORE = "before"
    AFTER = "after"


def _add_intent_hook(self, info, type=IntentHookType.BEFORE):
    from intents import IntentsManager
    add = IntentsManager.new_global_after_handler if type == IntentHookType.AFTER \
        else IntentsManager.new_global_before_handler
    handle = add(info)
    self.__dict__.setdefault("_mata_intents", []).append(handle)
    return handle


def _remove_intent_hook(self, handle):
    from intents import IntentsManager
    IntentsManager.unhandle(handle)


def _add_file_hook(self, info):
    from file_utils import FilesController
    secret = FilesController.register(info)
    self.__dict__.setdefault("_mata_files", []).append((info.ext, secret))
    return secret


def _remove_file_hook(self, ext, secret=None):
    from file_utils import FilesController
    FilesController.unregister(ext, secret)


_unhook_all_methods_only = BasePlugin.unhook_all


def _unhook_everything(self):
    for handle in self.__dict__.pop("_mata_intents", []):
        handle.unhandle()
    for ext, secret in self.__dict__.pop("_mata_files", []):
        _remove_file_hook(self, ext, secret)
    _unhook_all_methods_only(self)


BasePlugin.add_intent_hook = _add_intent_hook
BasePlugin.remove_intent_hook = _remove_intent_hook
BasePlugin.add_file_hook = _add_file_hook
BasePlugin.remove_file_hook = _remove_file_hook
BasePlugin.unhook_all = _unhook_everything
'''


def add_extra(library, python, read_text, write_text):
    for name, code in (("base_plugin.py", BASE), ("mata_loader.py", LOADER)):
        target = python / name
        write_text(target, read_text(target) + code)
    for name, code in HELPERS.items():
        target = python / name
        write_text(target, read_text(target) + code)
    write_text(python / "intents.py", INTENTS)
    for name, code in (("file_utils.py", FILES), ("base_plugin.py", PLUGIN_METHODS)):
        write_text(python / name, read_text(python / name) + code)
    gradle = library / "build.gradle"
    write_text(gradle, read_text(gradle)
               + "\nchaquopy {\n    defaultConfig {\n        pip {\n"
               + "".join(f"            install '{name}'\n" for name in PIP)
               + "        }\n    }\n}\n"
               + "\ndependencies {\n    implementation 'org.jsoup:jsoup:1.18.3'\n}\n")
