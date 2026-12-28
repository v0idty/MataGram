# exteraGram compatibility, part 5: class_proxy (Java subclasses written in Python) on top of DexMaker
PROXY_JAVA = r'''package org.telegram.ui;

import com.android.dx.stock.ProxyBuilder;
import com.chaquo.python.PyObject;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import java.io.File;
import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Arrays;
import java.util.HashSet;

/** A generated subclass forwards only the methods the plugin overrides; the rest stay in Java. */
public final class MataProxy implements InvocationHandler {
    private final HashSet<String> names;
    private volatile PyObject peer;

    private MataProxy(String[] names) {
        this.names = new HashSet<>(Arrays.asList(names));
    }

    @SuppressWarnings("unchecked")
    private static ProxyBuilder<Object> builder(Class<?> base, Class<?>[] interfaces) {
        File cache = new File(ApplicationLoader.applicationContext.getCodeCacheDir(), "mataProxy");
        cache.mkdirs();
        return ProxyBuilder.forClass((Class<Object>) base)
                .implementing(interfaces)
                .parentClassLoader(ApplicationLoader.class.getClassLoader())
                .dexCache(cache);
    }

    public static boolean has(Class<?> type, String name) {
        for (Class<?> c = type; c != null; c = c.getSuperclass()) {
            for (Method m : c.getDeclaredMethods()) {
                if (m.getName().equals(name) && (m.getModifiers() & (Modifier.STATIC | Modifier.PRIVATE | Modifier.FINAL)) == 0) return true;
            }
        }
        if (type.isInterface()) {
            for (Method m : type.getMethods()) if (m.getName().equals(name)) return true;
        }
        return false;
    }

    public static Class<?> proxyClass(Class<?> base, Class<?>[] interfaces) throws Exception {
        return builder(base, interfaces).buildProxyClass();
    }

    public static Object create(Class<?> base, Class<?>[] interfaces, String[] names, Object[] args) throws Exception {
        for (Constructor<?> c : base.getDeclaredConstructors()) {
            if (Modifier.isPrivate(c.getModifiers())) continue;
            Object[] values = fit(c.getParameterTypes(), args);
            if (values == null) continue;
            return builder(base, interfaces)
                    .constructorArgTypes(c.getParameterTypes())
                    .constructorArgValues(values)
                    .handler(new MataProxy(names))
                    .build();
        }
        throw new IllegalArgumentException("No constructor of " + base.getName() + " takes " + Arrays.toString(args));
    }

    private static MataProxy handler(Object instance) {
        if (instance == null || !ProxyBuilder.isProxyClass(instance.getClass())) return null;
        InvocationHandler handler = ProxyBuilder.getInvocationHandler(instance);
        return handler instanceof MataProxy ? (MataProxy) handler : null;
    }

    public static void attach(Object instance, PyObject peer) {
        MataProxy handler = handler(instance);
        if (handler != null) handler.peer = peer;
    }

    public static PyObject peerOf(Object instance) {
        MataProxy handler = handler(instance);
        return handler == null ? null : handler.peer;
    }

    public static Object superCall(Object instance, String name, Object[] args) throws Throwable {
        for (Class<?> c = instance.getClass().getSuperclass(); c != null; c = c.getSuperclass()) {
            for (Method m : c.getDeclaredMethods()) {
                if (!m.getName().equals(name) || (m.getModifiers() & (Modifier.STATIC | Modifier.PRIVATE | Modifier.ABSTRACT)) != 0) continue;
                Object[] values = fit(m.getParameterTypes(), args);
                if (values != null) return ProxyBuilder.callSuper(instance, m, values);
            }
        }
        // an interface method has nothing above it
        return null;
    }

    private static Class<?> box(Class<?> type) {
        if (!type.isPrimitive()) return type;
        if (type == int.class) return Integer.class;
        if (type == long.class) return Long.class;
        if (type == boolean.class) return Boolean.class;
        if (type == float.class) return Float.class;
        if (type == double.class) return Double.class;
        if (type == char.class) return Character.class;
        if (type == byte.class) return Byte.class;
        if (type == short.class) return Short.class;
        return Void.class;
    }

    // Python numbers arrive as Integer, Long or Double, so they are converted to what Java expects
    private static Object[] fit(Class<?>[] types, Object[] args) {
        if (types.length != args.length) return null;
        Object[] out = new Object[args.length];
        for (int i = 0; i < args.length; i++) {
            Class<?> type = box(types[i]);
            Object value = args[i];
            if (value == null) {
                if (types[i].isPrimitive()) return null;
            } else if (!type.isInstance(value)) {
                if (value instanceof Number) {
                    Number n = (Number) value;
                    boolean whole = value instanceof Integer || value instanceof Long;
                    if (type == Float.class) value = n.floatValue();
                    else if (type == Double.class) value = n.doubleValue();
                    else if (whole && type == Long.class) value = n.longValue();
                    else if (whole && type == Integer.class && n.longValue() == n.intValue()) value = n.intValue();
                    else return null;
                } else if (type == Character.class && value instanceof String && ((String) value).length() == 1) {
                    value = ((String) value).charAt(0);
                } else {
                    return null;
                }
            }
            out[i] = value;
        }
        return out;
    }

    @Override
    public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
        PyObject target = peer;
        if (target != null && names.contains(method.getName())) {
            try {
                StringBuilder types = new StringBuilder();
                for (Class<?> type : method.getParameterTypes()) types.append(types.length() == 0 ? "" : ",").append(type.getName());
                PyObject handled = target.callAttr("_dispatch", method.getName(), types.toString(), args);
                // None means "not handled": the plugin is unloaded or has no such overload
                if (handled != null) {
                    PyObject result = handled.asList().get(0);
                    Class<?> type = method.getReturnType();
                    if (type == void.class) return null;
                    if (result != null) return result.toJava(box(type));
                    return empty(type);
                }
            } catch (Throwable e) {
                FileLog.e(e);
            }
        }
        if (Modifier.isAbstract(method.getModifiers())) return empty(method.getReturnType());
        return ProxyBuilder.callSuper(proxy, method, args);
    }

    private static Object empty(Class<?> type) {
        if (!type.isPrimitive() || type == void.class) return null;
        if (type == boolean.class) return false;
        if (type == char.class) return (char) 0;
        if (type == long.class) return 0L;
        if (type == float.class) return 0f;
        if (type == double.class) return 0d;
        if (type == byte.class) return (byte) 0;
        if (type == short.class) return (short) 0;
        return 0;
    }
}
'''

CLASSES = r'''"""MataGram's class_proxy: the exteraGram names on top of DexMaker.

Not supported: MVEL methods, class builder hooks, new Java methods and real Java fields
(jfield is a Python attribute, jmethod only overrides what Java already declares).
Overrides are not called while the Java constructor is still running.
"""
import traceback

from java import jclass

_UNSET = object()


def _java():
    return jclass("org.telegram.ui.MataProxy")


def _mark(function, key, value):
    function.__dict__.setdefault(key, []).append(value)
    return function


def _types(values):
    return ",".join(_type_name(value) for value in values or ())


def _type_name(value):
    if isinstance(value, str):
        return value
    if hasattr(value, "getName"):
        return str(value.getName())
    return str(value.__name__)


def joverride(name=None, *args, **kwargs):
    if callable(name):
        return _mark(name, "_joverride", (None, None))
    return lambda function: _mark(function, "_joverride", (name, None))


def joverload(name, arg_types, **kwargs):
    return lambda function: _mark(function, "_joverride", (name, _types(arg_types)))


def jmethod(*signature, return_type=None, arg_types=None, name=None, **kwargs):
    if signature and callable(signature[0]):
        return _mark(signature[0], "_jmethod", None)
    java_name = name or (signature[0] if signature else None)
    return lambda function: _mark(function, "_jmethod", java_name)


def jconstructor(*signature, **kwargs):
    if signature and callable(signature[0]):
        return _mark(signature[0], "_jconstructor", True)
    return lambda function: _mark(function, "_jconstructor", True)


def jpreconstructor(*signature, **kwargs):
    def apply(function):
        target = function.__func__ if isinstance(function, (classmethod, staticmethod)) else function
        _mark(target, "_jpreconstructor", True)
        return function

    return apply(signature[0]) if signature and callable(signature[0]) else apply


def _unsupported(what):
    def fail(*args, **kwargs):
        raise NotImplementedError("%s is not supported in MataGram" % what)

    return fail


jmvelmethod = jmveloverride = jMVELmethod = jMVELoverride = _unsupported("MVEL methods")
jclassbuilder = _unsupported("jclassbuilder")
jgetmethod = jsetmethod = _unsupported("generated Java accessors")


class JField:
    def __init__(self, field_type, *, default=_UNSET, methods=None, **kwargs):
        if methods:
            _unsupported("generated Java accessors")()
        self.default = {"int": 0, "long": 0, "float": 0.0, "double": 0.0, "boolean": False}.get(
            _type_name(field_type)) if default is _UNSET else default

    def __set_name__(self, owner, name):
        self.name = "_jfield_" + name

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        if self.name not in instance.__dict__:
            import copy
            default = self.default
            instance.__dict__[self.name] = copy.copy(default) if isinstance(default, (list, dict, set)) else default
        return instance.__dict__[self.name]

    def __set__(self, instance, value):
        instance.__dict__[self.name] = value


jfield = JField


def _find(cls, marker):
    found = {}
    for klass in reversed(cls.__mro__):
        for attr, value in vars(klass).items():
            target = value.__func__ if isinstance(value, (classmethod, staticmethod)) else value
            data = getattr(target, "__dict__", {}).get(marker) if callable(target) else None
            if data is not None:
                found[attr] = data
    return found


def _bridge(java_name):
    def bridge(self, *args):
        if self.java is None:
            raise RuntimeError("Java instance is not attached yet")
        return _java().superCall(self.java, java_name, list(args))

    return bridge


class Base:
    java = None

    def __init__(self, *args, **kwargs):
        pass

    @property
    def this(self):
        return self.java

    def __getattr__(self, item):
        java = self.__dict__.get("java")
        if item.startswith("__") or java is None:
            raise AttributeError(item)
        return getattr(java, item)

    def on_post_init(self, *args):
        pass

    def on_release(self):
        pass

    def jrelease(self):
        java = self.__dict__.pop("java", None)
        if java is None:
            return
        _java().attach(java, None)
        try:
            self.on_release()
        except Exception:
            _log()

    @classmethod
    def extends(cls, java_class, *interfaces, **kwargs):
        def decorate(pyclass):
            return pyclass._prepare(java_class, interfaces)

        return decorate

    @classmethod
    def bind(cls, java_class, *interfaces, **kwargs):
        return cls._prepare(java_class, interfaces)

    @classmethod
    def _prepare(cls, java_class, interfaces):
        interfaces = list(interfaces)
        if java_class.getClass().isInterface():
            interfaces.insert(0, java_class)
            java_class = jclass("java.lang.Object")
        methods = {}
        bridges = {}
        for attr, specs in _find(cls, "_joverride").items():
            for java_name, types in specs:
                java_name = java_name or attr
                if not any(_java().has(kind, java_name) for kind in [java_class] + interfaces):
                    raise ValueError("%s has no method %s that can be overridden" % (cls.__name__, java_name))
                methods.setdefault(java_name, {})[types] = attr
                bridges[attr] = _bridge(java_name)
        for attr, names in _find(cls, "_jmethod").items():
            for java_name in names:
                java_name = java_name or attr
                if any(_java().has(kind, java_name) for kind in [java_class] + interfaces):
                    methods.setdefault(java_name, {}).setdefault(None, attr)
        cls._jbase, cls._jinterfaces, cls._jdispatch = java_class, interfaces, methods
        cls._jscope = _scope(cls.__module__)
        if bridges:
            # sits between the class and its parents, so super().name() reaches Java
            parent = type(cls.__name__ + "JavaSuper", (cls.__bases__[0],), bridges)
            cls.__bases__ = (parent,) + cls.__bases__[1:]
        return cls

    @classmethod
    def java_class(cls):
        return _java().proxyClass(cls._jbase, cls._jinterfaces)

    @classmethod
    def new_java_instance(cls, *args):
        return cls.new_instance(*args).java

    @classmethod
    def new_instance(cls, *args, init_args=None):
        if "_jbase" not in cls.__dict__:
            raise TypeError("%s needs @java_subclass" % cls.__name__)
        for attr in _find(cls, "_jpreconstructor"):
            changed = getattr(cls, attr)(*args)
            if changed is not None:
                args = tuple(changed) if isinstance(changed, (list, tuple)) else (changed,)
        java = _java().create(cls._jbase, cls._jinterfaces, list(cls._jdispatch), list(args))
        peer = cls.__new__(cls)
        peer.java = java
        _java().attach(java, peer)
        values = args if init_args is None else tuple(init_args)
        peer.__init__(*values)
        for attr in _find(cls, "_jconstructor"):
            getattr(peer, attr)(*args)
        peer.on_post_init(*args)
        return peer

    @classmethod
    def from_java(cls, instance, **kwargs):
        return _java().peerOf(instance)

    def _dispatch(self, name, types, args):
        """A one-item list with the result, or None to let Java run its own method."""
        scope = type(self)._jscope
        if scope is not None and scope.stop_event.is_set():
            return None
        overloads = type(self)._jdispatch.get(name, {})
        attr = overloads.get(types) or overloads.get(None)
        if attr is None:
            return None
        return [getattr(self, attr)(*list(args or ()))]


def _scope(module):
    from extera_utils import lifecycle
    for plugin_id, scope in list(lifecycle._scopes.items()):
        if module == "mata_plugin_" + plugin_id.replace("-", "_"):
            return scope
    return None


def _log():
    from android_utils import log
    log(traceback.format_exc())


java_subclass = Base.extends


class JHelper:
    Override = staticmethod(joverride)
    Overload = staticmethod(joverload)
    Method = staticmethod(jmethod)
    Constructor = staticmethod(jconstructor)
    PreConstructor = staticmethod(jpreconstructor)
    Field = JField


def class_proxy(clazz, *, fn=None, interceptor=None, **kwargs):
    if fn is None and isinstance(interceptor, type) and issubclass(interceptor, Base):
        return interceptor.bind(clazz).java_class()
    raise NotImplementedError("MataGram supports class_proxy only with a Base subclass")
'''


def add_proxy(library, python, write_text):
    ui = library / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataProxy.java", PROXY_JAVA)
    write_text(python / "extera_utils" / "classes.py", CLASSES)
