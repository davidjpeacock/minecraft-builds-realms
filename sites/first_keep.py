"""Combined First Keep site: island, keep and dock at relative offsets."""

from tools.site import Site

SITE = Site(
    "first_keep",
    label="First Keep site",
    placement_hint=(
        "Island bottom is Y=51. From the surface, stand above the north-west "
        "corner and run the command at Y=51."
    ),
    members=(
        ("first_keep_island", (0, 0, 0)),
        ("first_keep", (4, 11, 4)),
        ("first_keep_dock", (11, 0, -9)),
    ),
)
