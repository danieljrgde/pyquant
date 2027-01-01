"""Lays out the reference: one page per class or function, built from the code.

The pages in `docs/reference` list names with `autosummary`. The templates in
`docs/_templates` turn each name into a page, and ask this module which members to show.
"""

import ast
import inspect
import re
import sys
from collections import defaultdict
from enum import Enum
from functools import cached_property
from pydoc import locate
from textwrap import dedent
from typing import Any, ForwardRef, NamedTuple, evaluate_forward_ref, get_type_hints

import charts
import metric_figures
import pandas as pd
import plot_figures
from docutils import nodes
from sphinx import addnodes
from sphinx.application import Sphinx
from sphinx.ext.napoleon import GoogleDocstring
from sphinx.pycode import ModuleAnalyzer
from sphinx.util.typing import stringify_annotation

import pyquant
from pyquant.broker import broker
from pyquant.model import Model
from pyquant.performance import metrics

SECTION = re.compile(r"^\t# --- (?P<title>.+) ---$", re.MULTILINE)
INTERNAL = "ENGINE-FACING"
SET_BY_BROKER = "\t# Updated by the broker"  # fields of an order that nobody passes to it
WITHOUT_TITLE = "STRATEGY-FACING"  # says who uses the members, not what they are
OF_NO_USE = {"column_names", "to_dict", "model_config", "model_post_init"}
# Backtest.run() and results make these, so how to create them is of no use either
MADE_FOR_YOU = {"BacktestResults", "RollingMetrics", "StaticPlots", "InteractivePlots"}
PLOTS_IN_RESULTS = {"StaticPlots": "static_plots", "InteractivePlots": "interactive_plots"}
DEFAULT = re.compile(r"\bDEFAULT_\w+")
NAME_IN_CODE = re.compile(r"(?<![`:\w])`(?P<name>[A-Za-z_]\w*(?:\.\w+)?)(?P<call>\(\))?`(?!`)")
EN_DASH = "\u2013"  # Sphinx puts it between a parameter and its description


# --- FOR THE TEMPLATES ---


class Member(NamedTuple):
	"""An attribute, property or method of a class."""

	name: str
	is_method: bool
	section: str  # from the `# --- SECTION ---` above it in the code, or empty


def list_members(cls: type) -> list[Member]:
	"""Return the members that a class adds and documents itself, in the order of the code."""
	source = inspect.getsource(cls)
	sections = [(source.count("\n", 0, s.start()), s["title"]) for s in SECTION.finditer(source)]
	analyzer = ModuleAnalyzer.for_module(cls.__module__)
	documented = {name for owner, name in analyzer.find_attr_docs() if owner == cls.__name__}

	members = []
	for name, line, is_method in _find_definitions(source):
		if name.startswith("_") or name in OF_NO_USE:
			continue
		if name not in documented and not _has_docstring(vars(cls).get(name)):
			continue
		section = next((title for start, title in reversed(sections) if start < line), "")
		if section != INTERNAL:
			title = "" if section == WITHOUT_TITLE else section.capitalize()
			members.append(Member(name, is_method, title))
	return members


def group_attributes(cls: type) -> dict[str, list[str]]:
	"""Return the attributes by heading. Fields of a model are left out: they're parameters."""
	heading = "Values" if issubclass(cls, Enum) else "Attributes"
	groups = defaultdict(list)
	for member in list_members(cls):
		if not member.is_method and member.name not in _list_fields(cls):
			groups[member.section or heading].append(member.name)
	return dict(groups)


def group_methods(cls: type) -> dict[str, list[str]]:
	"""Return the methods by heading."""
	groups = defaultdict(list)
	for member in list_members(cls):
		if member.is_method:
			is_about_methods = member.section.startswith("Methods")
			groups[member.section if is_about_methods else "Methods"].append(member.name)
	return dict(groups)


def list_inherited(cls: type) -> dict[str, list[str]]:
	"""Return the members that a class takes over, by the class that documents them."""
	seen = {member.name for member in list_members(cls)} | _list_fields(cls)
	inherited = {}
	for parent in cls.__mro__[1:]:
		if getattr(pyquant, parent.__name__, None) is not parent:
			continue
		if new := [member.name for member in list_members(parent) if member.name not in seen]:
			inherited[parent.__name__] = new
		seen.update(new)
	return inherited


def describe_attribute(cls: type, attribute: str) -> str:
	"""Return the docstring of an attribute, or the comment next to it, ready for a page."""
	member = vars(cls).get(attribute)
	if isinstance(member, (property, cached_property)):
		text = inspect.getdoc(member) or ""
	else:
		comments = ModuleAnalyzer.for_module(cls.__module__).find_attr_docs()
		text = "\n".join(comments[cls.__name__, attribute]).strip()
	first, _, rest = text.partition("\n\n")
	lines = GoogleDocstring(f"{_as_sentence(first)}\n\n{rest}").lines()
	if cls is pyquant.BacktestResults and _is_metric(attribute):
		lines += ["", f"Formula: :func:`~pyquant.performance.metrics.{attribute}`."]
	return "\n".join(_link_names(line, own=f"pyquant.{cls.__name__}.{attribute}") for line in lines)


def find_type(cls: type, attribute: str) -> str:
	"""Return the type of an attribute, as the signature of a method would show it."""
	member = vars(cls).get(attribute)
	match member:
		case property(fget=function) | cached_property(func=function):
			kind = get_type_hints(function)["return"]
		case _ if attribute in get_type_hints(cls):
			kind = get_type_hints(cls)[attribute]
		case _:
			kind = _find_type_in_init(cls, attribute)
	return stringify_annotation(kind, "smart")


def _find_type_in_init(cls: type, attribute: str) -> Any:
	"""Return the type of `self.attribute`, from its annotation or the parameter it takes over."""
	module = vars(sys.modules[cls.__module__])
	for statement in ast.walk(ast.parse(dedent(inspect.getsource(cls.__init__)))):
		match statement:
			case ast.AnnAssign(target=ast.Attribute(attr=name), annotation=kind) if (
				name == attribute
			):
				return evaluate_forward_ref(ForwardRef(ast.unparse(kind)), globals=module)
			case _:
				continue
	hints = get_type_hints(cls.__init__)
	if attribute not in hints:
		raise TypeError(f"{cls.__name__}.{attribute} needs a type annotation in __init__.")
	return hints[attribute]


def find_figure(name: str) -> str | None:
	"""Return the directive that shows a picture of a metric or plot, if there is one."""
	owner, _, function = name.rpartition(".")
	for suffix, module in (
		("metrics", metric_figures),
		("StaticPlots", plot_figures),
		("InteractivePlots", charts),
		("interactive", charts),
	):
		if owner.endswith(suffix) and hasattr(module, function):
			if module is charts:
				return f"live-chart:: {function}"
			summary = (inspect.getdoc(_import(name)) or "").partition("\n")[0]
			return f"plot:: figures/{module.__name__}.py {function}\n   :alt: {function}. {summary}"
	return None


def describe_call(name: str) -> str | None:
	"""Return how to get a metric or plot from the results of a backtest, if they have it."""
	owner, _, function = name.rpartition(".")
	for cls, attribute in PLOTS_IN_RESULTS.items():
		if owner.endswith(cls):
			return f"After a backtest, call ``results.{attribute}.{function}()``."
	link = _find_result(function)
	return f"After a backtest, read it from :attr:`{link}`." if link else None


def _find_result(function: str) -> str | None:
	"""Return the link to the same metric in the results of a backtest, if there is one."""
	if function.startswith("rolling_"):
		attribute = function.removeprefix("rolling_")
		target = f"pyquant.performance.results.RollingMetrics.{attribute}"
		return f"results.rolling(63).{attribute} <{target}>"
	target = f"pyquant.BacktestResults.{function}"
	return f"results.{function} <{target}>" if _is_metric(function) else None


def _is_metric(name: str) -> bool:
	return hasattr(metrics, name) and hasattr(pyquant.BacktestResults, name)


def _has_docstring(member: object) -> bool:
	is_code = inspect.isfunction(member) or isinstance(member, (property, cached_property))
	return is_code and bool(inspect.getdoc(member))


def _find_definitions(source: str) -> list[tuple[str, int, bool]]:
	"""Return the name and line of everything a class defines, and whether it's a method."""
	tree = ast.parse(dedent(source))
	statements = [node for cls in tree.body if isinstance(cls, ast.ClassDef) for node in cls.body]
	found = []
	for node in statements:
		match node:
			case ast.FunctionDef(name="__init__"):
				for statement in node.body:
					match statement:
						case (
							ast.AnnAssign(target=ast.Attribute(attr=name))
							| ast.Assign(targets=[ast.Attribute(attr=name)])
						):
							found.append((name, node.lineno, False))
						case _:
							continue
			case ast.FunctionDef(name=name):
				decorators = {ast.unparse(decorator) for decorator in node.decorator_list}
				found.append((name, node.lineno, not decorators & {"property", "cached_property"}))
			case ast.AnnAssign(target=ast.Name(id=name)) | ast.Assign(targets=[ast.Name(id=name)]):
				found.append((name, node.lineno, False))
			case _:
				continue
	return found


def _list_fields(cls: type) -> set[str]:
	"""Return the fields of a model that you can set."""
	if not issubclass(cls, Model):
		return set()
	source = inspect.getsource(cls)
	_, marker, rest = source.partition(SET_BY_BROKER)
	set_by_broker = {name for name in cls.model_fields if marker and f"\n\t{name}: " in rest}
	return set(cls.model_fields) - set_by_broker


# --- WHILE READING THE CODE ---


class AsWritten:
	"""Stands for a value in a signature, and shows it as the given text."""

	def __init__(self, text: str) -> None:
		self._text = text

	def __repr__(self) -> str:
		return self._text


def show_plain_types(model: type[Any]) -> None:
	"""Make the reference say `quantity: float`, without how pydantic checks the value."""
	hints = get_type_hints(model)  # leaves out what Annotated adds
	signature = inspect.signature(model)
	parameters = [
		parameter.replace(
			annotation=hints[name],
			default=_find_default(model, name) or parameter.default,
		)
		for name, parameter in signature.parameters.items()
		if name in _list_fields(model) or not issubclass(model, Model)
	]
	model.__signature__ = signature.replace(parameters=parameters)
	model.__annotations__ = {name: hints[name] for name in inspect.get_annotations(model)}


def _find_default(model: type[Any], field: str) -> AsWritten | None:
	"""Return a default that is made for each object, such as an empty list."""
	factory = model.model_fields[field].default_factory if issubclass(model, Model) else None
	if factory is None:
		return None
	return AsWritten(repr(factory()) if isinstance(factory, type) else "...")


def prepare_docstring(_app: Sphinx, what: str, name: str, obj: object, *rest: Any) -> None:
	"""Add what the code knows already, before napoleon reads the sections of the docstring."""
	_options, lines = rest
	if what == "attribute":
		# Napoleon takes what is before the first colon for the type, so start with one
		lines[:] = [f": {_as_sentence(' '.join(lines).strip())}"]
	elif isinstance(obj, type) and issubclass(obj, Model):
		later = (i for i, line in enumerate(lines) if line in {"Raises:", "Example:"})
		position = next(later, len(lines))
		lines[position:position] = ["Args:", *_list_fields_as_arguments(obj), ""]
	elif inspect.isfunction(obj) and "returns" in inspect.signature(obj).parameters:
		# Sphinx takes a parameter with this name for a return value, and leaves out its type
		position = next(i for i, line in enumerate(lines) if line.lstrip().startswith("returns: "))
		lines[position] = lines[position].replace("returns", "returns (~pandas.Series)", 1)
	lines[:] = [_link_names(line, own=name) for line in lines]


def _as_sentence(comment: str) -> str:
	"""Turn the comment next to a field into a sentence."""
	comment = comment.replace("\n", " ").rstrip(".")
	return f"{comment[:1].upper()}{comment[1:]}."


def _list_fields_as_arguments(model: type[Model]) -> list[str]:
	"""Turn the comments next to the fields of a model into the lines of an `Args` section."""
	comments = {}
	for parent in reversed(model.__mro__):
		if issubclass(parent, Model):
			documented = ModuleAnalyzer.for_module(parent.__module__).find_attr_docs()
			for (owner, field), text in documented.items():
				if owner == parent.__name__:
					comments[field] = _as_sentence(" ".join(text).strip())
	return [
		f"    {field}: {comments[field]}"
		for field in model.model_fields
		if field in _list_fields(model)
	]


def _link_names(line: str, own: str) -> str:
	"""Turn `Order` into a link, if it's something that has a page or a place on one."""

	def link(match: re.Match[str]) -> str:
		owner, _, member = match["name"].partition(".")
		target = f"pyquant.{match['name']}"
		cls = getattr(pyquant, owner, None)
		is_public = owner in pyquant.__all__ and (not member or hasattr(cls, member))
		if not is_public or own.startswith(target):
			return f"``{match['name']}{match['call'] or ''}``"
		return f":py:obj:`{match['name']}{match['call'] or ''} <{target}>`"

	return (
		line if line.lstrip().startswith((">>>", "...", ":math:")) else NAME_IN_CODE.sub(link, line)
	)


def prepare_signature(
	_app: Sphinx, _what: str, name: str, obj: object, *rest: Any
) -> tuple[str, str] | None:
	"""Show `commission=PercentageCommission()` instead of `commission=DEFAULT_COMMISSION`."""
	signature: str | None
	returns: str
	_options, signature, returns = rest
	is_enum = isinstance(obj, type) and issubclass(obj, Enum)
	if is_enum or name.rpartition(".")[2] in MADE_FOR_YOU:
		return "", ""

	def show(constant: re.Match[str]) -> str:
		value = getattr(broker, constant[0])
		return str(value) if isinstance(value, float) else f"{type(value).__name__}()"

	return (DEFAULT.sub(show, signature), str(returns or "")) if signature else None


# --- WHEN A PAGE IS READ ---


def arrange_parameters(app: Sphinx, doctree: nodes.document) -> None:
	"""Put every parameter on a line of its own, with its type and default, and explain it below."""
	for description in doctree.findall(addnodes.desc):
		signature = description[0]
		defaults = {
			parameter[0].astext(): parameter.next_node(
				lambda node: isinstance(node, nodes.inline) and "default_value" in node["classes"]
			)
			for parameter in signature.findall(addnodes.desc_parameter)
		}
		for field_list in description[-1].children:
			if isinstance(field_list, nodes.field_list):
				_arrange_fields(field_list, defaults)


def _arrange_fields(field_list: nodes.field_list, defaults: dict[str, nodes.Node | None]) -> None:
	fields = {field[0].astext(): field for field in field_list}
	if parameters := fields.get("Parameters"):
		body = parameters[1]
		paragraphs = list(body.findall(nodes.paragraph))
		items = [_arrange_parameter(p, defaults) for p in paragraphs]
		body.children = []
		body += nodes.definition_list("", *items, classes=["parameters"])
	returned, kind = fields.get("Returns"), fields.get("Return type")
	if returned and kind:
		term = nodes.term("", "", *_take_children(kind[1][0]), classes=["type"])
		item = nodes.definition_list_item(
			"", term, nodes.definition("", *_take_children(returned[1]))
		)
		returned[1] += nodes.definition_list("", item, classes=["parameters"])
		field_list.remove(kind)


def _arrange_parameter(
	paragraph: nodes.paragraph, defaults: dict[str, nodes.Node | None]
) -> nodes.definition_list_item:
	"""Split Sphinx's line with name, type, dash and text into its parts."""
	name, *rest = _take_children(paragraph)
	dash = next(i for i, node in enumerate(rest) if node.astext().endswith(f" {EN_DASH} "))
	kind, text = rest[:dash], rest[dash + 1 :]
	term = nodes.term("", "", name)
	if kind:
		term += nodes.inline("", "", *kind[1:-1], classes=["type"])
	if default := defaults.get(name.astext()):
		term += nodes.inline(
			"", "", nodes.Text("default "), default.deepcopy(), classes=["default"]
		)
	elif name.astext().startswith("*"):
		term += nodes.inline("", "optional", classes=["default"])
	elif kind:
		term += nodes.inline("", "required", classes=["required"])
	return nodes.definition_list_item(
		"", term, nodes.definition("", nodes.paragraph("", "", *text))
	)


def _take_children(node: nodes.Element) -> list[nodes.Node]:
	children: list[nodes.Node] = list(node.children)
	node.children = []
	return children


def setup(app: Sphinx) -> dict[str, bool]:
	for name, module in sys.modules.items():
		if name.startswith("pyquant.") and hasattr(module, "Timestamp"):
			module.__dict__["Timestamp"] = pd.Timestamp  # ours also says how to check it
	for public in vars(pyquant).values():
		if isinstance(public, type) and issubclass(public, (Model, pyquant.BookLevel)):
			show_plain_types(public)
	app.connect("autodoc-process-docstring", prepare_docstring, priority=400)  # before napoleon
	app.connect("autodoc-process-signature", prepare_signature)
	app.connect("doctree-read", arrange_parameters)
	app.config.autosummary_context = {
		"import_by_name": _import,
		"group_attributes": group_attributes,
		"group_methods": group_methods,
		"list_inherited": list_inherited,
		"describe_attribute": describe_attribute,
		"find_type": find_type,
		"find_figure": find_figure,
		"describe_call": describe_call,
	}
	return {"parallel_read_safe": True}


def _import(name: str) -> Any:
	"""Return a public class or function, or a method of a class."""
	return locate(name)
