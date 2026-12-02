"""Reusable, train-only recommendation algorithms for Libria.

Algorithm modules are intentionally not eagerly imported here.  This keeps
the lightweight metric helpers usable when optional ML dependencies have not
yet been installed, while production use imports the required implementation
directly (for example ``ai.recommendation.hybrid``).
"""
