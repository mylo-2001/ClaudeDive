"""The desktop of this session."""
from .x11 import wayland

if wayland():
    from .wayland import desktop
else:
    from .x11 import desktop  # noqa: F401
