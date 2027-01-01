"""Adds the directive `live-chart`, which puts an interactive chart from `charts.py` in a page."""

from typing import Any

import charts
from docutils import nodes
from docutils.parsers.rst import Directive
from sphinx.application import Sphinx

WIDTH = 900  # of the charts in pyquant
WIDTH_ON_PAGE = 600
HINT = "Drag to move, and hold Alt (Option on a Mac) while you scroll to zoom."


class LiveChart(Directive):
	"""Draws the chart while building. It loads the Vega library once the page is open."""

	required_arguments = 1  # the function in charts.py

	def run(self) -> list[nodes.Node]:
		name = self.arguments[0]
		chart = getattr(charts, name)()
		spec = chart.to_dict()
		hint = f"<p>{HINT}</p>" if _let_page_scroll(spec) else ""
		html = (
			type(chart)
			.from_dict(_shrink(spec))
			.to_html(fullhtml=False, output_div=f"chart-{name}", embed_options={"actions": False})
		)
		return [nodes.raw("", f'<div class="live-chart">{html}{hint}</div>', format="html")]


def _let_page_scroll(spec: dict[str, Any]) -> bool:
	"""Zoom only with Alt, or else a chart zooms while you scroll past. False if it can't zoom."""
	can_zoom = [param for param in spec.get("params", []) if param.get("bind") == "scales"]
	for param in can_zoom:
		param["select"] |= {"zoom": "wheel![event.altKey]"}
	return bool(can_zoom)


def _shrink(part: Any) -> Any:
	"""Shrink the width of a chart and of the charts in it, to fit next to the sidebar."""
	match part:
		case dict():
			return {
				key: round(value * WIDTH_ON_PAGE / WIDTH)
				if key == "width" and isinstance(value, int)
				else _shrink(value)
				for key, value in part.items()
			}
		case list():
			return [_shrink(value) for value in part]
		case _:
			return part


def setup(app: Sphinx) -> dict[str, bool]:
	app.add_directive("live-chart", LiveChart)
	return {"parallel_read_safe": True}
