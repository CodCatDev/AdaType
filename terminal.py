import os
from gi.repository import Gtk, Vte, GLib


class TerminalPanel(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        header = Gtk.Box(margin_start=10, margin_end=6, margin_top=4, margin_bottom=4)
        header.append(Gtk.Label(label="Терминал / Вывод сборки", xalign=0, hexpand=True, css_classes=["heading"]))

        clear_btn = Gtk.Button(icon_name="edit-clear-symbolic", tooltip_text="Очистить", css_classes=["flat"])
        clear_btn.connect("clicked", lambda _: self.terminal.reset(True, True))
        header.append(clear_btn)
        self.append(header)

        self.terminal = Vte.Terminal(scroll_on_output=True)
        self.terminal.spawn_async(
            Vte.PtyFlags.DEFAULT, os.path.expanduser("~"),
            [os.environ.get("SHELL", "/bin/bash")], None, GLib.SpawnFlags.DEFAULT, None, None, -1, None, None
        )
        self.append(Gtk.ScrolledWindow(vexpand=True, child=self.terminal))

    def run_command(self, cmd: str):
        self.terminal.feed_child(cmd.encode("utf-8"))

