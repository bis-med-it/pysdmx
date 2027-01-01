"""Sphinx configuration."""

import asyncio
import os
import sys

from docutils import nodes

if (
    sys.version_info[0] == 3
    and sys.version_info[1] >= 8
    and sys.platform.startswith("win")
):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

package_path = os.path.abspath("../src")
sys.path.insert(0, package_path)
os.environ["PYTHONPATH"] = ";".join(
    (package_path, os.environ.get("PYTHONPATH", ""))
)


# -- Project information -----------------------------------------------------

project = "pysdmx"
copyright = "2025, BIS"
author = "BIS, MeaningfulData"


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx_rtd_theme",
    "sphinx_autodoc_typehints",
    "sphinx_llm.txt",
]

# Publish Markdown for agents alongside the HTML documentation.
llms_txt_full_build = True
llms_txt_suffix_mode = "replace"
markdown_http_base = "https://py.sdmx.io"

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#
html_theme = "sphinx_rtd_theme"


def preserve_markdown_abbreviations(app, doctree, docname):
    """Render abbreviations as text in the generated Markdown."""
    if app.builder.name != "llms-markdown":
        return
    for node in list(doctree.findall(nodes.abbreviation)):
        text = node.astext()
        explanation = node.get("explanation")
        if explanation:
            text = f"{text} ({explanation})"
        node.replace_self(nodes.Text(text))


def setup(app):
    """Register documentation transforms."""
    app.connect("doctree-resolved", preserve_markdown_abbreviations)
