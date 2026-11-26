import os
from gi.repository import Gtk, Adw, GLib


class ProjectTreePanel(Gtk.Box):
    def __init__(self, on_file_selected, on_notify=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.on_file_selected = on_file_selected
        self.on_notify = on_notify
        self.project_dir = None

        top_bar = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            margin_start=12, margin_end=6, margin_top=4, margin_bottom=4
        )
        self.project_label = Gtk.Label(label="Проект не открыт", xalign=0, hexpand=True)
        self.project_label.add_css_class("dim-label")
        top_bar.append(self.project_label)

        self.new_file_btn = Gtk.Button(
            icon_name="document-new-symbolic",
            tooltip_text="Новый файл в проекте",
            sensitive=False
        )
        self.new_file_btn.add_css_class("flat")
        self.new_file_btn.connect("clicked", self._on_new_file_clicked)
        top_bar.append(self.new_file_btn)

        self.refresh_btn = Gtk.Button(
            icon_name="view-refresh-symbolic",
            tooltip_text="Обновить дерево",
            sensitive=False
        )
        self.refresh_btn.add_css_class("flat")
        self.refresh_btn.connect("clicked", lambda _: self.refresh())
        top_bar.append(self.refresh_btn)

        self.append(top_bar)

        self.files_list = Gtk.ListBox()
        self.files_list.add_css_class("navigation-sidebar")
        self.files_list.connect("row-activated", self._on_row_activated)

        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_child(self.files_list)
        self.append(scroll)

    def refresh(self):
        if self.project_dir:
            self.load_project(self.project_dir)

    def load_project(self, path: str):
        self.project_dir = path
        self.project_label.set_label(os.path.basename(path))
        self.new_file_btn.set_sensitive(True)
        self.refresh_btn.set_sensitive(True)

        while True:
            row = self.files_list.get_row_at_index(0)
            if not row:
                break
            self.files_list.remove(row)

        valid_exts = (".ads", ".adb", ".gpr", ".toml", ".md")
        found_files = []

        for root, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if d not in ("obj", "bin", ".git", "alire")]
            for file in sorted(files):
                if file.endswith(valid_exts):
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, path)
                    found_files.append((rel_path, full_path))

        for rel_path, full_path in sorted(found_files):
            row = Adw.ActionRow(
                title=GLib.markup_escape_text(os.path.basename(rel_path)),
                subtitle=GLib.markup_escape_text(os.path.dirname(rel_path) or "/")
            )
            row.set_activatable(True)
            row.filepath = full_path

            icon_name = "text-x-generic-symbolic"
            if rel_path.endswith(".ads"):
                icon_name = "document-properties-symbolic"
            elif rel_path.endswith(".adb"):
                icon_name = "accessories-text-editor-symbolic"
            elif rel_path.endswith(".gpr") or rel_path.endswith(".toml"):
                icon_name = "emblem-system-symbolic"

            row.add_prefix(Gtk.Image(icon_name=icon_name))
            self.files_list.append(row)

    def _on_new_file_clicked(self, button):
        if not self.project_dir:
            return

        dialog = Adw.AlertDialog(
            heading="Новый файл",
            body="Укажите имя файла относительно корня проекта (например, src/utils.ads):"
        )
        entry = Gtk.Entry(placeholder_text="src/module.adb", text="src/")
        dialog.set_extra_child(entry)
        dialog.add_response("cancel", "Отмена")
        dialog.add_response("create", "Создать")
        dialog.set_response_appearance("create", Adw.ResponseAppearance.SUGGESTED)
        dialog.connect("response", self._on_create_file_response, entry)
        dialog.present(self.get_root())

    def _on_create_file_response(self, dialog, response, entry):
        if response != "create" or not self.project_dir:
            return

        rel_name = entry.get_text().strip()
        if not rel_name or rel_name.endswith("/"):
            return

        full_path = os.path.join(self.project_dir, rel_name)
        try:
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            if not os.path.exists(full_path):
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write("")
            self.refresh()
            if self.on_file_selected:
                self.on_file_selected(full_path)
            if self.on_notify:
                self.on_notify(f"Создан файл: {rel_name}")
        except Exception as e:
            if self.on_notify:
                self.on_notify(f"Ошибка создания файла: {e}")

    def _on_row_activated(self, listbox, row):
        filepath = getattr(row, "filepath", None)
        if filepath and self.on_file_selected:
            self.on_file_selected(filepath)

