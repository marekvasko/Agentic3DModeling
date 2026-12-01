"""Capture the *build tree* of a model: what its ``build()`` did, in evaluation order.

Model scripts are not touched and need no annotations. ``trace_build`` runs ``build()``
under a profile hook (``sys.setprofile``) and records two kinds of calls:

    function   a function defined in the model sources (``models/``): a group
    step       a call from model code into build123d that yields a shape: ``Box(...)``,
               ``a - b``, ``Pos(...) * shape``, ``extrude(...)``, ``fillet(...)``, ...

Whatever build123d does inside a step stays hidden, so the tree reads like the model's
source: the functions it calls, and inside each the shapes it makes and combines, in the
order Python evaluated them. Functions that make no geometry are left out. A function
whose result is cached (``lru_cache``) appears where it actually ran, i.e. once - and not
at all if it already ran before the trace started. Generators, comprehensions and lambdas
of the model belong to the function they are written in.

Each step also remembers which earlier steps made the shapes it was given (``inputs``).
Following those links back from a printable part gives the steps that part consists of
(``parts`` in the output), so a viewer can show one part's tree.

Output (``exports/<model>/buildtree.json``, written by ``tools/build.py``)::

    {"format": 1, "steps": 42, "truncated": false,
     "root": {"id": 0, "kind": "function", "name": "build", "args": "", "ms": 310.2,
              "file": "models/x/model.py", "line": 22,       # its ``def``; "src": the call
              "result": {"type": "Part", "bbox": [30, 40, 40], "volume": 8123.4},
              "output": 9,                                   # the step that made what it returned
              "children": [
                {"id": 1, "kind": "create", "name": "Box", "args": "length=30, ...",
                 "file": "models/x/model.py", "line": 24,    # where it is called
                 "src": "base = Box(p.width, p.leg, p.thickness, align=...)",
                 "ms": 1.3, "result": {...}, "inputs": []},
                {"id": 7, "kind": "boolean", "name": "cut", "inputs": [4, 6], "target": 4, ...},
                {"id": 6, "kind": "transform", "name": "place", "inputs": [5], "target": 5,
                 "placement": {"position": [0, 26, 0], "rotation": [0, 0, 0]}, ...}]},
     "parts": {"bracket": {"result": 10, "nodes": [0, 1, 2, ...]}}}

Fields (readers must ignore fields they do not know; a change they cannot ignore gets a
new ``format``):

``kind`` of a step
    ``create`` (a new object), ``boolean`` (fuse / cut / intersect), ``transform``
    (placed with a Location / Plane, moved, mirrored, ...) or ``operation`` (the rest).
``inputs`` (steps)
    Ids of the steps whose results the call was given, in operand order: for an operator
    left before right (``a - b``: a, b - also when Python called the reflected method),
    for a method ``self`` first, otherwise the order of the parameters. A shape picked
    out of an earlier result (the edges given to ``fillet``) counts as that result. A
    shape no recorded step made is not listed, so ``inputs`` can be shorter than the
    operands.
``target`` (steps other than ``create``)
    The id among ``inputs`` of the shape the step works on - what is cut, added to,
    placed, filleted, extruded: the first operand that holds a shape. Left out when no
    recorded step made that operand, or when it holds shapes of several steps. The
    other ``inputs`` are the tools. Do not read ``inputs[0]`` as the target.
``placement`` (``place`` steps)
    The Location (or the Plane's) the shape was multiplied with: ``position`` in mm and
    ``rotation`` in degrees (build123d's ``Location.orientation``), unrounded enough to
    reproduce it (6 decimals).
``count`` (``pattern`` steps)
    A shape multiplied with several locations (``GridLocations(...) * shape``,
    ``Locations(...) * shape``, ...) is one ``transform`` step named ``pattern``: ``count``
    is the number of copies, its result and shape are all copies together, and a later
    step given the copies has it as input. It has no ``placement``.
``output`` (functions)
    Id of the step that made the shape the function returned; left out when it returned
    no shape or one no recorded step made. It need not be inside the function (a function
    can hand on a shape made elsewhere).
``parts``
    For every printable part of ``build()``'s result that a recorded step made:
    ``result``, the id of that step (the part's last one), and ``nodes``, the sorted ids
    of the steps the part is made of and of the functions they ran in.

``trace_build`` also returns the shapes themselves, ``{step id: shape}``, for tools that
want the geometry of a step. They are not written anywhere here.
"""
from __future__ import annotations

import enum
import inspect
import linecache
import os
import sys
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, NamedTuple

FORMAT = 1
MAX_NODES = 20000        # a runaway model must not produce a tree nobody can load
MAX_ARGS = 160           # characters of an argument summary
MAX_SRC = 200            # characters of a source line
MAX_SCAN = 5000          # shapes looked at in one list argument

# operators and other dunders that are modelling steps: {name: (kind, label)}
DUNDERS = {
    "__init__": ("create", None),
    "__call__": ("create", None),       # metaclass call: build123d's object classes
    "__add__": ("boolean", "fuse"), "__radd__": ("boolean", "fuse"),
    "__iadd__": ("boolean", "fuse"),
    "__sub__": ("boolean", "cut"), "__rsub__": ("boolean", "cut"),
    "__isub__": ("boolean", "cut"),
    "__and__": ("boolean", "intersect"), "__rand__": ("boolean", "intersect"),
    "__iand__": ("boolean", "intersect"),
    "__mul__": ("transform", "place"), "__rmul__": ("transform", "place"),
    "__copy__": ("operation", "copy"), "__deepcopy__": ("operation", "copy"),
    "__neg__": ("operation", "reverse"),
}
REFLECTED = {"__radd__", "__rsub__", "__rand__", "__rmul__"}   # ``self`` is the right operand
BOOLEANS = {"fuse", "cut", "intersect"}
TRANSFORMS = {"move", "moved", "locate", "located", "relocate", "rotate", "translate",
              "mirror", "scale", "transform_shape", "transform_geometry", "transformed"}
# queries: they pick something out of a shape, they do not model anything
SELECTORS = {"vertex", "vertices", "edge", "edges", "wire", "wires", "face", "faces",
             "shell", "shells", "solid", "solids", "compound", "compounds", "outer_wire",
             "inner_wires", "show_topology", "bounding_box", "center", "topo_parent"}

_IGNORE, _FUNCTION, _STEP, _INLINE = 0, 1, 2, 3     # what a code object is to the tree
_GENERATOR = 0x20 | 0x80 | 0x200                    # generator / coroutine / async generator
_VARARGS, _VARKW = 0x04, 0x08


class _Node:
    __slots__ = (
        "args",
        "children",
        "count",
        "file",
        "id",
        "inputs",
        "kind",
        "line",
        "ms",
        "name",
        "obj",
        "output",
        "parent",
        "placement",
        "result",
        "src",
        "t0",
        "target",
    )

    def __init__(self, kind: str, name: str):
        self.kind, self.name = kind, name
        self.args = self.file = self.src = ""
        self.line = 0
        self.t0 = self.ms = 0.0
        self.result: dict | None = None
        self.inputs: list[_Node] = []
        self.children: list[_Node] = []
        self.id = -1
        self.parent: _Node | None = None
        self.obj: Any = None     # the shape a step made (``self`` of a constructor call)
        self.target: _Node | None = None       # step: made the shape it works on
        self.output: _Node | None = None       # function: the step that made its result
        self.placement: dict | None = None
        self.count = 0           # pattern step: how many placed copies it made


def _empty(shape) -> bool:
    """Does a build123d object hold no geometry? (``.wrapped`` of an empty one asserts.)"""
    try:
        return shape.wrapped is None
    except Exception:  # noqa: BLE001 - AssertionError today; whatever a later build123d raises
        return True


def _num(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _same(value, default) -> bool:
    try:
        return value is default or (type(value) is type(default) and bool(value == default))
    except Exception:  # noqa: BLE001 - an odd __eq__: treat the argument as given
        return False


class Tracer:
    """Profile hook that builds the tree. ``roots``: directories holding model sources."""

    def __init__(self, roots: Iterable[Path]):
        import build123d
        from build123d import Compound, Location, Shape, ShapeList, Vector, Vertex

        self._Shape, self._ShapeList, self._Vertex = Shape, ShapeList, Vertex
        self._Compound = Compound
        self._Vector, self._Location = Vector, Location
        self._lib = os.path.realpath(os.path.dirname(build123d.__file__)) + os.sep
        self._roots = [os.path.realpath(r) + os.sep for r in roots]
        self._kinds: dict[Any, int] = {}
        self._files: dict[str, str] = {}
        self._signatures: dict[Any, Any] = {}
        self.root = _Node("function", "<trace>")
        self._stack: list[tuple[Any, _Node]] = [(None, self.root)]
        self._step_frame = None           # the build123d call being recorded, if any
        self._step: _Node | None = None
        self._producer: dict[int, _Node] = {}   # id(shape) -> the step that made it
        self._alive: list[Any] = []       # keeps those shapes alive, so ids stay unique
        self._count = 0
        self._overhead = 0.0              # seconds spent measuring shapes, not building
        self.truncated = False
        self.error: Exception | None = None

    # ---- the hook ----------------------------------------------------------------
    def __call__(self, frame, event: str, arg) -> None:
        try:
            if event == "call":
                if self._step_frame is None:
                    self._call(frame)
            elif event == "return":
                if self._step_frame is not None:
                    if frame is self._step_frame:
                        self._end_step(arg)
                elif frame is self._stack[-1][0]:
                    self._end_function(arg)
        except Exception as e:  # noqa: BLE001 - tracing must never break a build
            self.error = e
            sys.setprofile(None)

    def _kind(self, code) -> int:
        kind = self._kinds.get(code)
        if kind is None:
            path = os.path.realpath(code.co_filename)
            generator = bool(code.co_flags & _GENERATOR)
            if path.startswith(self._lib):
                # a generator is entered again at every resume: never one step
                kind = _IGNORE if generator else _STEP
            elif any(path.startswith(r) for r in self._roots):
                # comprehensions, lambdas and generators are part of the function they are
                # written in (a generator body runs whenever its consumer asks for a value)
                kind = _INLINE if generator or code.co_name.startswith("<") else _FUNCTION
            else:
                kind = _IGNORE
            self._kinds[code] = kind
        return kind

    def _call(self, frame) -> None:
        code = frame.f_code
        kind = self._kind(code)
        if kind == _FUNCTION:
            if self._count >= MAX_NODES:
                self.truncated = True
                return
            self._count += 1
            node = _Node("function", code.co_qualname if hasattr(code, "co_qualname")
                         else code.co_name)
            node.args = self._args(frame, simple_only=True)
            node.file, node.line = self._file(code.co_filename), self._def_line(code)
            node.src = self._call_site(frame)[2]
            node.parent = self._stack[-1][1]
            node.parent.children.append(node)
            self._stack.append((frame, node))
            node.t0 = time.perf_counter() - self._overhead
        elif kind == _STEP:
            self._step_frame = frame     # everything below this call is build123d's business
            self._step = self._begin_step(frame)

    def _begin_step(self, frame) -> _Node | None:
        code = frame.f_code
        name = code.co_name
        if name in SELECTORS or (name.startswith("_") and name not in DUNDERS):
            return None
        if self._count >= MAX_NODES:
            self.truncated = True
            return None
        names, _ = self._signature(frame)
        local = frame.f_locals
        this = local.get("self") if names[:1] == ("self",) else None
        if isinstance(this, self._ShapeList):
            return None                  # sort_by / filter_by / first / last: selections
        if name == "__init__" and not isinstance(this, self._Shape):
            return None                  # Pos(...), Plane(...), ...: not geometry yet
        cls = local.get(names[0]) if name == "__call__" and names else None
        if name == "__call__" and not (isinstance(cls, type) and issubclass(cls, self._Shape)):
            return None
        if name in DUNDERS:
            kind, label = DUNDERS[name]
            label = label or (cls or type(this)).__name__
        elif names[:1] == ("cls",) and isinstance(local.get("cls"), type):
            kind, label = "create", f"{local['cls'].__name__}.{name}"   # Face.make_rect(...)
        else:
            kind = ("boolean" if name in BOOLEANS else
                    "transform" if name in TRANSFORMS else "operation")
            label = name
        node = _Node(kind, label)
        if name == "__init__":
            node.obj = this
        # operands in order: parameters as declared (``self`` first), and for a reflected
        # operator (``other - self``) the left one first
        operands = [local[k] for k in names if k in local and not (kind == "create" and k == "self")]
        if name in REFLECTED:
            operands.reverse()
        node.inputs, target = self._inputs(operands)
        if kind != "create":
            node.target = target
        where = None                     # the Location / Plane of ``where * shape``
        if name in ("__mul__", "__rmul__"):
            where = local.get(names[1]) if isinstance(this, self._Shape) and len(names) > 1 \
                else this
            node.placement = self._placement(where)
        if cls is not None:
            node.args = self._constructor_args(cls, frame)
        elif where is not None and not isinstance(where, self._Shape):
            node.args = self._fmt(where) or ""         # the Location / Plane it is placed with
        else:
            node.args = self._args(frame, skip_self=True)
        node.file, node.line, node.src = self._call_site(frame)
        node.t0 = time.perf_counter()
        return node

    def _end_step(self, ret) -> None:
        node, self._step, self._step_frame = self._step, None, None
        if node is None:
            return
        now = time.perf_counter()
        made, node.obj = (node.obj if node.obj is not None else ret), None
        instances = self._instances(node, made)
        if instances:                    # ``locations * shape``: one step for all copies
            node.name, node.count = "pattern", len(instances)
            node.args = f"{len(instances)} locations"
            made = self._Compound(instances)
        if not isinstance(made, self._Shape) or isinstance(made, self._Vertex):
            return
        if node.kind == "create" and _empty(made):
            return                       # the constructor raised, or made nothing (``Part()``)
        if node.kind != "create" and id(made) in self._producer and not node.inputs:
            return                       # a getter handing out a shape made earlier
        node.obj = made
        node.ms = round((now - node.t0) * 1000, 2)
        node.result = self._summary(made)
        self._producer[id(made)] = node
        self._alive.append(made)
        for shape in instances:          # a later step is given the copies, not ``made``
            self._producer[id(shape)] = node
            self._alive.append(shape)
        self._count += 1
        node.parent = self._stack[-1][1]
        node.parent.children.append(node)
        self._overhead += time.perf_counter() - now

    def _instances(self, node: _Node, made) -> list:
        """The copies a ``place`` step made when it was given several locations
        (``GridLocations(...) * shape``): build123d returns them as a plain list."""
        if node.name != "place" or not isinstance(made, (list, tuple)) or not made:
            return []
        if not all(isinstance(s, self._Shape) for s in made):
            return []
        return list(made)

    def _end_function(self, ret) -> None:
        _, node = self._stack.pop()
        if not node.children:            # made no geometry: not part of the tree
            node.parent.children.pop()   # (it is the last child: nothing ran after it yet)
            self._count -= 1
            return
        node.ms = round((time.perf_counter() - self._overhead - node.t0) * 1000, 2)
        if isinstance(ret, self._Shape):
            start = time.perf_counter()
            made_by = self._producer.get(id(ret))    # kept alive, so the id is this object
            node.result = made_by.result if made_by is not None else self._summary(ret)
            node.output = made_by
            self._overhead += time.perf_counter() - start

    # ---- describing calls --------------------------------------------------------
    def _file(self, filename: str) -> str:
        """Path as in the repository (``models/<name>/model.py``) when below a root."""
        short = self._files.get(filename)
        if short is None:
            path = os.path.realpath(filename)
            root = next((r for r in self._roots if path.startswith(r)), None)
            short = path if root is None else \
                os.path.relpath(path, os.path.dirname(root.rstrip(os.sep))).replace(os.sep, "/")
            self._files[filename] = short
        return short

    def _def_line(self, code) -> int:
        """Line of the ``def`` (``co_firstlineno`` is the first decorator's)."""
        first = code.co_firstlineno
        for line in range(first, first + 30):
            text = linecache.getline(code.co_filename, line).lstrip()
            if text.startswith(("def ", "async def ")):
                return line
            if not text:
                break
        return first

    def _call_site(self, frame) -> tuple[str, int, str]:
        """(file, line, source line) of the model code that made the call."""
        f = frame.f_back
        while f is not None and self._kind(f.f_code) not in (_FUNCTION, _INLINE):
            f = f.f_back
        if f is None:
            return "", 0, ""
        src = linecache.getline(f.f_code.co_filename, f.f_lineno).strip()
        return self._file(f.f_code.co_filename), f.f_lineno, src[:MAX_SRC]

    def _signature(self, frame) -> tuple[tuple[str, ...], dict[str, Any]]:
        """Argument names of the called function and the defaults of those that have one."""
        code = frame.f_code
        hit = self._signatures.get(code)
        if hit is None:
            n = code.co_argcount + code.co_kwonlyargcount
            names = code.co_varnames[:n]
            extra = bool(code.co_flags & _VARARGS) + bool(code.co_flags & _VARKW)
            defaults: dict[str, Any] = {}
            fn = frame.f_globals.get(code.co_name)
            if getattr(fn, "__code__", None) is not code and names[:1] in (("self",), ("cls",)):
                first = frame.f_locals.get(names[0])
                owner = first if names[0] == "cls" and isinstance(first, type) else type(first)
                fn = next((vars(c)[code.co_name] for c in owner.__mro__
                           if code.co_name in vars(c)), None)
                fn = getattr(fn, "fget", fn)             # property
                fn = getattr(fn, "__func__", fn)         # classmethod / staticmethod
                fn = getattr(fn, "__wrapped__", fn)
            if getattr(fn, "__code__", None) is code:
                positional = code.co_varnames[:code.co_argcount]
                values = fn.__defaults__ or ()
                defaults = dict(zip(positional[len(positional) - len(values):], values))
                defaults.update(fn.__kwdefaults__ or {})
            hit = self._signatures[code] = (names + code.co_varnames[n:n + extra], defaults)
        return hit

    def _args(self, frame, skip_self: bool = False, simple_only: bool = False) -> str:
        """``name=value, ...`` of a call, without arguments left at their default."""
        names, defaults = self._signature(frame)
        local = frame.f_locals
        hidden = ("self", "cls") if skip_self or simple_only else ()
        return self._pairs(((n, local[n]) for n in names if n in local and n not in hidden),
                           defaults, simple_only)

    def _constructor_args(self, cls: type, frame) -> str:
        """Arguments of ``cls(*args, **kwargs)`` seen in a metaclass ``__call__``, named
        after the parameters of ``cls.__init__``."""
        code, local = frame.f_code, frame.f_locals
        n = code.co_argcount + code.co_kwonlyargcount
        args = local.get(code.co_varnames[n], ()) if code.co_flags & _VARARGS else ()
        kwargs = (local.get(code.co_varnames[n + bool(code.co_flags & _VARARGS)], {})
                  if code.co_flags & _VARKW else {})
        try:
            sig = self._signatures.get(cls)
            if sig is None:
                sig = self._signatures[cls] = inspect.signature(cls.__init__)
            bound = sig.bind(None, *args, **kwargs).arguments
            defaults = {k: p.default for k, p in sig.parameters.items()
                        if p.default is not inspect.Parameter.empty}
            pairs = list(bound.items())[1:]
        except (TypeError, ValueError):
            pairs, defaults = [(str(i), a) for i, a in enumerate(args)] + list(kwargs.items()), {}
        return self._pairs(pairs, defaults)

    def _pairs(self, pairs: Iterable[tuple[str, Any]], defaults: dict[str, Any],
               simple_only: bool = False) -> str:
        out, size = [], 0
        for name, value in pairs:
            if name in defaults and _same(value, defaults[name]):
                continue
            if value is None or (isinstance(value, (tuple, dict)) and not value):
                continue
            try:
                text = self._fmt(value, simple_only)
            except Exception:  # noqa: BLE001 - one odd argument must not cost the whole tree
                text = "?"
            if text is None:
                continue
            size += len(text) + len(name) + 3
            if size > MAX_ARGS:
                out.append("…")
                break
            out.append(f"{name}={text}")
        return ", ".join(out)

    def _fmt(self, v, simple_only: bool = False, depth: int = 0) -> str | None:
        """Short text for an argument; None for one that says nothing (``simple_only``:
        anything but plain values)."""
        if isinstance(v, bool) or v is None:
            return repr(v)
        if isinstance(v, enum.Enum):     # before int / str: IntEnum, StrEnum
            return v.name
        if isinstance(v, int):
            return str(v) if abs(v) < 10 ** 15 else f"{float(v):.3g}"
        if isinstance(v, float):
            return _num(v)
        if isinstance(v, str):
            return repr(v if len(v) <= 30 else v[:29] + "…")
        if isinstance(v, self._Vector):
            return f"({_num(v.X)}, {_num(v.Y)}, {_num(v.Z)})"
        if isinstance(v, self._Location):
            pos, rot = tuple(v.position), tuple(v.orientation)
            text = [f"Pos({', '.join(_num(c) for c in pos)})"] if any(pos) else []
            if any(abs(c) > 1e-9 for c in rot):
                text.append(f"Rot({', '.join(_num(c) for c in rot)})")
            return " * ".join(text) or "Pos(0, 0, 0)"
        if isinstance(v, self._ShapeList) and v:
            kinds = {type(s).__name__ for s in v}
            return f"[{len(v)} × {kinds.pop() if len(kinds) == 1 else 'shape'}]"
        if isinstance(v, (list, tuple)) and depth < 2:
            items = [self._fmt(x, simple_only, depth + 1) for x in v[:4]]
            if any(i is None for i in items):
                return None
            more = f", … +{len(v) - 4}" if len(v) > 4 else ""
            return ("[%s%s]" if isinstance(v, list) else "(%s%s)") % (", ".join(items), more)
        if simple_only:
            return None
        return type(v).__name__

    def _summary(self, shape) -> dict:
        """Type, size and volume / area of a shape."""
        out: dict[str, Any] = {"type": type(shape).__name__}
        try:
            size = shape.bounding_box().size
            out["bbox"] = [round(size.X, 2), round(size.Y, 2), round(size.Z, 2)]
            volume = shape.volume
            if volume > 1e-6:
                out["volume"] = round(volume, 2)
            elif (area := shape.area) > 1e-6:
                out["area"] = round(area, 2)
        except Exception:  # noqa: BLE001 - an empty or broken intermediate shape
            return out
        return out

    def _placement(self, where) -> dict | None:
        """Position (mm) and rotation (degrees) of a Location, or of a Plane's."""
        loc = where if isinstance(where, self._Location) else getattr(where, "location", None)
        if not isinstance(loc, self._Location):
            return None
        return {"position": [round(c, 6) + 0.0 for c in tuple(loc.position)],     # + 0.0: no -0.0
                "rotation": [round(c, 6) + 0.0 for c in tuple(loc.orientation)]}

    def _made_by(self, value) -> tuple[list[_Node], bool] | None:
        """The steps that made the shapes in one argument (one level into containers) and
        whether every one of its shapes was traced to a step; None: it holds no shape."""
        found: dict[int, _Node] = {}
        shapes = missed = 0

        def add(shape) -> None:
            nonlocal shapes, missed
            shapes += 1
            node = self._producer.get(id(shape))
            if node is None:             # an edge / face picked from a shape made earlier
                node = self._producer.get(id(getattr(shape, "topo_parent", None)))
            if node is None:
                missed += 1
            else:
                found[id(node)] = node

        if isinstance(value, self._Shape):
            add(value)
        elif isinstance(value, (list, tuple, set, frozenset, dict)):
            items = value.values() if isinstance(value, dict) else value
            for i, x in enumerate(items):
                if i >= MAX_SCAN:
                    break
                if isinstance(x, self._Shape):
                    add(x)
                elif isinstance(x, (list, tuple)):
                    for y in x[:MAX_SCAN]:
                        if isinstance(y, self._Shape):
                            add(y)
        return (list(found.values()), not missed) if shapes else None

    def _inputs(self, operands: Iterable[Any]) -> tuple[list[_Node], _Node | None]:
        """(steps that made the shapes among the operands, in operand order; the target:
        the step behind the first operand holding a shape, if it is exactly one step)."""
        found: dict[int, _Node] = {}
        target, first = None, True
        for value in operands:
            made = self._made_by(value)
            if made is None:
                continue
            nodes, complete = made
            if first and complete and len(nodes) == 1:
                target = nodes[0]
            first = False
            for n in nodes:
                found.setdefault(id(n), n)
        return list(found.values()), target

    # ---- the result --------------------------------------------------------------
    def shapes(self) -> dict[int, Any]:
        """``{step id: the shape that step made}``, ids as in :meth:`tree` (call it first).

        A step whose shape object a later step changed in place and returned again
        (``shape.move(...)``) is left out: the object no longer is what that step made.
        """
        out = {}
        todo = [self.root]
        while todo:
            n = todo.pop()
            todo.extend(n.children)
            if n.id >= 0 and n.obj is not None and self._producer.get(id(n.obj)) is n:
                out[n.id] = n.obj
        return out

    def tree(self, result: Any = None) -> dict:
        """The recorded tree as JSON-able data; ``result``: what ``build()`` returned."""
        # Functions that made nothing were dropped as they returned; what is left of them
        # are calls that never returned. Children first, without recursion: a tree can be
        # deeper than the interpreter's stack allows.
        every, todo = [], [self.root]
        while todo:
            n = todo.pop()
            every.append(n)
            todo.extend(n.children)
        for n in reversed(every):
            n.children = [c for c in n.children if c.kind != "function" or c.children]
        root = self.root.children[0] if len(self.root.children) == 1 else self.root
        root.parent = None
        order: list[_Node] = []
        todo = [root]
        while todo:                      # pre-order = the order the calls started in
            n = todo.pop()
            n.id = len(order)
            order.append(n)
            todo.extend(reversed(n.children))

        parts: dict[str, dict] = {}
        for name, shape in (result.items() if isinstance(result, dict) else ()):
            start = self._producer.get(id(shape))
            if start is None:            # a solid picked out of a shape a step made
                start = self._producer.get(id(getattr(shape, "topo_parent", None)))
            if start is None or start.id < 0:
                continue                 # not made by a step we saw: no tree for this part
            seen: set[int] = set()
            todo = [start]
            while todo:
                n = todo.pop()
                while n is not None and n.id not in seen:   # the step and the functions
                    seen.add(n.id)                          # it was made in
                    todo.extend(i for i in n.inputs if i.id >= 0)
                    n = n.parent
            parts[str(name)] = {"result": start.id, "nodes": sorted(seen)}

        def dump(n: _Node) -> dict:
            d: dict[str, Any] = {"id": n.id, "kind": n.kind, "name": n.name, "ms": n.ms}
            for key in ("args", "file", "line", "src", "result"):
                if getattr(n, key):
                    d[key] = getattr(n, key)
            if n.kind != "function":
                d["inputs"] = [i.id for i in n.inputs if i.id >= 0]      # operand order
                if n.target is not None and n.target.id >= 0:
                    d["target"] = n.target.id
                if n.placement:
                    d["placement"] = n.placement
                if n.count:
                    d["count"] = n.count
            elif n.output is not None and n.output.id >= 0:
                d["output"] = n.output.id
            return d

        out = {id(root): dump(root)}     # iterative: trees can be deeper than the stack
        for n in order:
            if n.children:
                kids = out[id(n)]["children"] = [dump(c) for c in n.children]
                out.update(zip(map(id, n.children), kids))
        return {"format": FORMAT, "steps": sum(n.kind != "function" for n in order),
                "truncated": self.truncated, "root": out[id(root)], "parts": parts}


class BuildTrace(NamedTuple):
    result: Any                  # what the traced function returned
    tree: dict | None            # the build tree; None: nothing recorded / capture failed
    shapes: dict[int, Any]       # {step id: build123d shape}; {} without a tree


def trace_build(fn: Callable[[], Any], roots: Iterable[Path]) -> BuildTrace:
    """Call ``fn()`` (a model's ``build``) and capture its build tree.

    Returns ``(fn's result, tree, shapes)``. ``fn``'s result is returned whatever happens
    to the capture, and its exceptions propagate. ``shapes`` holds the shape of every
    step (see :meth:`Tracer.shapes`) for callers that export step geometry; they are the
    model's own objects, not copies.
    """
    tracer = Tracer(roots)
    previous = sys.getprofile()
    sys.setprofile(tracer)
    try:
        result = fn()
    finally:
        sys.setprofile(previous)
    if tracer.error is not None:
        print(f"  build tree not captured: {type(tracer.error).__name__}: {tracer.error}")
        return BuildTrace(result, None, {})
    try:
        tree = tracer.tree(result)
        shapes = tracer.shapes()
    except Exception as e:  # noqa: BLE001 - the build itself is fine
        print(f"  build tree not captured: {type(e).__name__}: {e}")
        return BuildTrace(result, None, {})
    if not tree["steps"]:
        if tree["truncated"]:
            print(f"  build tree not captured: over {MAX_NODES} calls before the first shape")
        return BuildTrace(result, None, {})
    return BuildTrace(result, tree, shapes)
