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
    "ui/settings.py": r'''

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


def add_extra(library, python, read_text, write_text):
    for name, code in (("base_plugin.py", BASE), ("mata_loader.py", LOADER)):
        target = python / name
        write_text(target, read_text(target) + code)
    for name, code in HELPERS.items():
        target = python / name
        write_text(target, read_text(target) + code)
    gradle = library / "build.gradle"
    write_text(gradle, read_text(gradle)
               + "\nchaquopy {\n    defaultConfig {\n        pip {\n"
               + "".join(f"            install '{name}'\n" for name in PIP)
               + "        }\n    }\n}\n"
               + "\ndependencies {\n    implementation 'org.jsoup:jsoup:1.18.3'\n}\n")
