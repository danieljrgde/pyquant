"""Settings for the documentation. Build it with: uv run sphinx-build docs build/docs."""

import sys
from importlib.metadata import version as installed_version
from pathlib import Path

from matplotlib import rc_params_from_file

ROOT = Path(__file__).parents[1]
sys.path += [str(ROOT / folder) for folder in ("examples", "docs/figures", "docs/extensions")]

# --- PROJECT ---

project = "pyquant"
author = "Daniel J. Deutsch"
project_copyright = f"2024-%Y, {author}"
version = release = installed_version("pyquant")


# --- CONTENT ---

extensions = [
	"myst_parser",  # pages in Markdown
	"sphinx.ext.autodoc",  # the reference, from the docstrings
	"sphinx.ext.autosummary",  # one page for each class and function
	"sphinx.ext.napoleon",  # Google-style docstrings
	"sphinx.ext.intersphinx",  # links to other projects
	"sphinx_copybutton",
	"sphinx_design",  # cards and tabs
	"sphinxcontrib.mermaid",  # diagrams
	"matplotlib.sphinxext.plot_directive",  # figures, drawn while building
	"reference",  # ours, in docs/extensions, as the next one
	"live_chart",
]
myst_enable_extensions = ["colon_fence", "deflist", "dollarmath", "tasklist"]
myst_heading_anchors = 3
nitpicky = True  # report every link that leads nowhere
nitpick_ignore = [("py:class", "NoneType")]
nitpick_ignore_regex = [("py:class", r"altair\..*")]  # its docs list only other names
default_role = "code"  # `name` in a docstring is code
suppress_warnings = [
	"config.cache",
	"autosummary.import_cycle",  # only about the spelling of names outside of the main module
]

intersphinx_mapping = {
	"python": ("https://docs.python.org/3", None),
	"pandas": ("https://pandas.pydata.org/docs", None),
}


# --- REFERENCE ---

autodoc_preserve_defaults = True  # as written in the code
autodoc_typehints = "description"  # next to each parameter, so that signatures stay short
autodoc_typehints_description_target = "documented"
autodoc_typehints_format = "short"
autosummary_ignore_module_all = False
add_module_names = False
napoleon_numpy_docstring = False  # all docstrings are in Google style
templates_path = ["_templates"]
exclude_patterns = ["_templates"]


# --- FIGURES AND DIAGRAMS ---

plot_html_show_formats = False
plot_html_show_source_link = False
plot_formats = ["svg"]
plot_rcparams = dict(
	rc_params_from_file(ROOT / "docs/figures/look.mplstyle", use_default_template=False)
)
plot_apply_rcparams = True  # for every figure, not only the first
mermaid_height = "auto"  # as high as the diagram, instead of always 500 pixels


# --- LOOK ---

html_theme = "furo"
html_title = "pyquant"
html_baseurl = "https://danieljrgde.github.io/pyquant/"  # so that search engines know the address
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_js_files = ["sidebar.js"]
html_theme_options = {
	"source_repository": "https://github.com/danieljrgde/pyquant/",
	"source_branch": "main",
	"source_directory": "docs/",
}
