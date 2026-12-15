"""Combined keep site: island, keep and dock at relative offsets."""

from tools.site import Site

SITE = Site(
    "keep",
    label="Keep site",
    placement_hint=(
        "Island bottom is Y=51. From the surface, stand above the north-west "
        "corner and run the command at Y=51."
    ),
    members=(
        ("terrain/keep_island", (0, 0, 0)),
        ("buildings/fortifications/keep", (4, 11, 4)),
        ("infrastructure/keep_dock", (11, 0, -9)),
    ),
)
