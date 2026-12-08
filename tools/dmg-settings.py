# dmgbuild settings for the release's disk image: the app on the left, the
# Applications shortcut on the right, our own background with the arrow.
#   dmgbuild -s tools/dmg-settings.py -D app=<path to .app> "Cat in the Hat Mac Port" out.dmg
import os
app = defines["app"]
name = os.path.basename(app)
format = "UDZO"
files = [app]
symlinks = {"Applications": "/Applications"}
background = defines["background"]
window_rect = ((200, 160), (660, 400))
icon_size = 112
text_size = 13
default_view = "icon-view"
show_toolbar = False
show_status_bar = False
show_pathbar = False
show_sidebar = False
icon_locations = {name: (170, 215), "Applications": (490, 215)}
