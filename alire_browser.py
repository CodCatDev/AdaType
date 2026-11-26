import json
import subprocess
import threading
from gi.repository import Gtk, Adw, GLib


class AlireBrowserPanel(Gtk.Box):
    def __init__(self, get_project_dir, on_install_crate):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.get_project_dir = get_project_dir
        self.on_install_crate = on_install_crate
        self.all_crates = []

        self.search_entry = Gtk.SearchEntry(
            placeholder_text="Поиск крейтов Alire...",
            margin_start=8, margin_end=8, margin_top=6, margin_bottom=6
        )
        self.search_entry.connect("search-changed", self._on_search_changed)
        self.append(self.search_entry)

        self.crates_list = Gtk.ListBox()
        self.crates_list.add_css_class("navigation-sidebar")
        self.crates_list.connect("row-activated", self._on_row_activated)

        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_child(self.crates_list)
        self.append(scroll)

        threading.Thread(target=self._load_crates, daemon=True).start()

    def _load_crates(self):
        try:
            res = subprocess.run(
                ["alr", "--format=JSON", "search", "--crates"],
                capture_output=True, text=True, check=True
            )
            self.all_crates = json.loads(res.stdout)
            GLib.idle_add(self._render_list, self.all_crates, 250)
        except Exception as e:
            GLib.idle_add(self._show_error, f"Ошибка alr: {e}")

    def _render_list(self, crates, limit: int | None = 250):
        while True:
            row = self.crates_list.get_row_at_index(0)
            if not row:
                break
            self.crates_list.remove(row)

        items = crates[:limit] if limit else crates
        for crate in items:
            safe_name = GLib.markup_escape_text(crate.get("name", "unknown"))
            safe_desc = GLib.markup_escape_text(crate.get("description", ""))
            row = Adw.ActionRow(title=safe_name, subtitle=safe_desc)
            row.set_activatable(True)
            row.crate_data = crate
            self.crates_list.append(row)

    def _on_search_changed(self, entry):
        query = entry.get_text().strip().lower()
        if not query:
            self._render_list(self.all_crates, limit=250)
            return

        filtered = [
            c for c in self.all_crates
            if query in c.get("name", "").lower() or query in c.get("description", "").lower()
        ]
        self._render_list(filtered, limit=None)

    def _on_row_activated(self, listbox, row):
        crate = getattr(row, "crate_data", None)
        if crate:
            self._show_details_dialog(crate)

    def _format_deps(self, deps) -> str:
        if not deps:
            return "нет"
        formatted = []
        for item in deps:
            if isinstance(item, dict):
                formatted.extend(f"{k} ({v})" for k, v in item.items())
            else:
                formatted.append(str(item))
        return ", ".join(formatted) if formatted else "нет"

    def _show_details_dialog(self, crate):
        name = crate.get("name", "unknown")
        desc = crate.get("description", "Нет описания")

        dialog = Adw.AlertDialog(
            heading=f"Крейт: {name}",
            body=f"{desc}\n\nЗагружаем детали зависимостей..."
        )
        dialog.add_response("close", "Закрыть")

        if self.get_project_dir():
            dialog.add_response("install", "Добавить в проект (alr with)")
            dialog.set_response_appearance("install", Adw.ResponseAppearance.SUGGESTED)

        dialog.connect("response", self._on_dialog_response, name)
        dialog.present(self.get_root())

        def fetch_details():
            try:
                res = subprocess.run(
                    ["alr", "--format=JSON", "show", "--system", name],
                    capture_output=True, text=True, check=True
                )
                info = json.loads(res.stdout)
                version = info.get("version", "latest")
                deps_str = self._format_deps(info.get("depends-on", []))
                full_body = f"{desc}\n\n• Версия: {version}\n• Зависимости: {deps_str}"
                GLib.idle_add(dialog.set_body, full_body)
            except Exception as e:
                GLib.idle_add(dialog.set_body, f"{desc}\n\nНе удалось загрузить детали: {e}")

        threading.Thread(target=fetch_details, daemon=True).start()

    def _on_dialog_response(self, dialog, response, crate_name):
        if response == "install" and self.on_install_crate:
            self.on_install_crate(crate_name)

    def _show_error(self, msg):
        self.crates_list.append(Adw.ActionRow(title=GLib.markup_escape_text(msg)))

