import sys
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GtkSource", "5")
gi.require_version("Vte", "3.91")

from gi.repository import Adw
from ada_type.window import AdaIdeWindow


class AdaIdeApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="org.example.AdaType")

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = AdaIdeWindow(application=self)
        win.present()


def main():
    app = AdaIdeApp()
    sys.exit(app.run(sys.argv))


if __name__ == "__main__":
    main()

