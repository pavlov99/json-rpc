"""Sphinx configuration: https://www.sphinx-doc.org/en/master/usage/configuration.html

Build locally (pip install -r docs/requirements.txt): make docs
"""

import os
import sys

# Document the source tree, not an installed copy.
sys.path.insert(0, os.path.abspath("../.."))

from jsonrpc import __version__

project = "json-rpc"
author = "Kirill Pavlov"
copyright = "2013, Kirill Pavlov and contributors"
release = __version__
version = ".".join(__version__.split(".")[:2])

extensions = [
    "myst_parser",  # Markdown pages
    "sphinx.ext.autodoc",  # API reference from docstrings
    "sphinx.ext.napoleon",  # Google and NumPy style docstrings
    "sphinx.ext.intersphinx",  # links to the Python docs
    "sphinx.ext.viewcode",  # "[source]" links
]

source_suffix = {".md": "markdown"}
exclude_patterns = ["_build"]

myst_enable_extensions = [
    "colon_fence",  # ::: blocks for notes and other directives
    "deflist",
]
myst_heading_anchors = 3

# Optional frameworks: document the backends without installing them.
autodoc_mock_imports = ["django", "flask"]
autodoc_member_order = "bysource"
autodoc_typehints = "description"
intersphinx_mapping = {"python": ("https://docs.python.org/3", None)}

html_theme = "furo"
html_title = f"json-rpc {release}"
