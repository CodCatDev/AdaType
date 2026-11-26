from gi.repository import Gtk, Adw, GLib


LSP_KIND_MAP = {
    2: ("module", "folder-symbolic"),
    3: ("namespace", "folder-symbolic"),
    4: ("package", "document-properties-symbolic"),
    5: ("type", "view-grid-symbolic"),
    6: ("method", "system-run-symbolic"),
    10: ("enum", "view-list-symbolic"),
    12: ("subprogram", "system-run-symbolic"),
    13: ("variable", "code-context-symbolic"),
    14: ("constant", "security-high-symbolic"),
    23: ("record", "view-grid-symbolic"),
}


class OutlinePanel(Gtk.Box):
    def __init__(self, fallback_engine, on_jump_to_line):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.engine = fallback_engine
        self.on_jump_to_line = on_jump_to_line

        self.status_label = Gtk.Label(
            label="Откройте файл Ada (.ads / .adb)",
            xalign=0, margin_start=12, margin_top=6, margin_bottom=6,
            css_classes=["dim-label"]
        )
        self.append(self.status_label)

        self.symbols_list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.symbols_list.connect("row-activated", lambda _, r: self.on_jump_to_line(r.line_number))
        self.append(Gtk.ScrolledWindow(vexpand=True, child=self.symbols_list))

    def _clear(self):
        while row := self.symbols_list.get_row_at_index(0):
            self.symbols_list.remove(row)

    def _add_row(self, name: str, subtitle: str, line: int, icon: str):
        row = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=subtitle, activatable=True)
        row.line_number = line
        row.add_prefix(Gtk.Image(icon_name=icon))
        self.symbols_list.append(row)

    def update_from_lsp(self, lsp_symbols: list):
        self._clear()
        flat = []

        def collect(items, depth=0):
            for it in items:
                name = ("  " * depth) + it.get("name", "?")
                kind_label, icon = LSP_KIND_MAP.get(it.get("kind", 12), ("symbol", "code-context-symbolic"))
                rng = it.get("range") or it.get("location", {}).get("range", {})
                line = rng.get("start", {}).get("line", 0) + 1
                flat.append((name, kind_label, line, icon))
                if children := it.get("children"):
                    collect(children, depth + 1)

        collect(lsp_symbols)
        self.status_label.set_label(f"ALS • символов: {len(flat)}")
        for name, kind, line, icon in flat:
            self._add_row(name, f"{kind} • строка {line}", line, icon)

    def update_fallback(self, filepath: str | None, content: str | None = None):
        self._clear()
        if not filepath or not filepath.endswith((".ads", ".adb")):
            self.status_label.set_label("Нет символов для отображения")
            return

        symbols = self.engine.get_outline(filepath, content)
        self.status_label.set_label(f"Символов: {len(symbols)}")
        for name, kind, line in symbols:
            self._add_row(name, f"{kind} • строка {line}", line, "system-run-symbolic")

