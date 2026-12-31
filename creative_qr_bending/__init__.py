"""Picture-like QR codes that surprisingly still scan."""
from .layout import Layout, smallest_version
from .solve import Solution, solve

__all__ = ["Layout", "Solution", "smallest_version", "solve"]
__version__ = "0.1.0"
