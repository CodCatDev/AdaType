import os, subprocess, threading
from gi.repository import Gtk, Adw, Gio, GLib
from ada_type.editor import EditorManager
from ada_type.project_tree import ProjectTreePanel
from ada_type.alire_browser import AlireBrowserPanel
from ada_type.outline_panel import OutlinePanel
from ada_type.ada_analyzer import AdaSemanticEngine
from ada_type.lsp_client import AdaLspClient
from ada_type.terminal import TerminalPanel


class AdaIdeWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.set_title("AdaType Studio"); self.set_default_size(1380, 840)
        self.toast = Adw.ToastOverlay(); self.set_content(self.toast)

        self.lsp = AdaLspClient(
            on_diagnostics=lambda u, d: self.ed.apply_diagnostics(u, d),
            on_symbols=lambda fp, s: self.out.update_from_lsp(s) if s else self.out.update_fallback(fp),
            on_status=self.notify,
        )
        self.term = TerminalPanel()
        self.ed = EditorManager(self.notify, lambda fp, t: self.out.update_fallback(fp, t), self._open_dlg, self._new_dlg, self.lsp)
        self.tree = ProjectTreePanel(self.ed.open_file, self.notify)
        self.out = OutlinePanel(AdaSemanticEngine(), self.ed.jump_to_line)
        self.alire = AlireBrowserPanel(lambda: self.tree.project_dir, self._install)

        self.connect("close-request", lambda *_: self.lsp.stop() or False)
        self._keys()

        sh = Adw.HeaderBar()
        for ico, cb in [("folder-open-symbolic", self._open_dlg), ("folder-new-symbolic", self._new_dlg)]:
            b = Gtk.Button(icon_name=ico); b.connect("clicked", lambda _, f=cb: f()); sh.pack_start(b)
        self.stack = Adw.ViewStack()
        for w, k, t, ico in [(self.tree, "files", "Проект", "folder-symbolic"), (self.out, "out", "Символы", "view-list-symbolic"), (self.alire, "alire", "Alire", "system-software-install-symbolic")]:
            self.stack.add_titled_with_icon(w, k, t, ico)
        sh.set_title_widget(Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.NARROW))
        sb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); sb.append(sh); sb.append(self.stack)

        ch = Adw.HeaderBar()
        for ico, cb in [("document-new-symbolic", self.ed.new_file), ("document-save-symbolic", self.ed.save_current),
                        ("object-flip-horizontal-symbolic", self.ed.switch_spec_body), ("edit-find-symbolic", self.ed.toggle_search)]:
            b = Gtk.Button(icon_name=ico); b.connect("clicked", lambda _, f=cb: f()); ch.pack_start(b)

        menu = Gio.Menu()
        for l, a in [("Сохранить все", "win.save-all"), ("Определение (F12)", "win.def"), ("Синтаксис", "win.syn"), ("Очистить", "win.clean")]:
            menu.append(l, a)
        ch.pack_end(Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu))
        for l, ico, cmd, sug in [("Build", "system-run-symbolic", "alr build", True), ("Run", "media-playback-start-symbolic", "alr run", False)]:
            b = Gtk.Button(label=l, icon_name=ico, css_classes=["suggested-action"] if sug else [])
            b.connect("clicked", lambda _, c=cmd: (self.ed.save_all(), self.term.run_command(f"{c}\n"))); ch.pack_end(b)

        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, vexpand=True, position=540, start_child=self.ed, end_child=self.term)
        cb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cb.append(ch); cb.append(Adw.TabBar(view=self.ed.tv, autohide=False)); cb.append(paned)

        split = Adw.NavigationSplitView(min_sidebar_width=300, max_sidebar_width=440)
        split.set_sidebar(Adw.NavigationPage(title="Explorer", child=sb))
        split.set_content(Adw.NavigationPage(title="Workspace", child=cb))
        self.toast.set_child(split)

    def notify(self, m: str): self.toast.add_toast(Adw.Toast(title=m, timeout=3))

    def _keys(self):
        for n, cb in [("save-all", self.ed.save_all), ("def", self.ed.goto_definition),
                      ("syn", lambda: self.term.run_command("alr build -- -gnatc\n")), ("clean", lambda: self.term.run_command("alr clean\n"))]:
            a = Gio.SimpleAction.new(n, None); a.connect("activate", lambda *_, f=cb: f()); self.add_action(a)
        ctrl = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
        for k, cb in [("<Control>o", self._open_dlg), ("<Control>n", self.ed.new_file), ("<Control>s", self.ed.save_current),
                      ("<Control><Shift>s", self.ed.save_all), ("<Control>f", self.ed.toggle_search), ("<Alt>o", self.ed.switch_spec_body),
                      ("F12", self.ed.goto_definition), ("<Control>b", lambda: (self.ed.save_all(), self.term.run_command("alr build\n"))),
                      ("<Control>r", lambda: (self.ed.save_all(), self.term.run_command("alr run\n")))]:
            ctrl.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string(k), action=Gtk.CallbackAction.new(lambda *_, f=cb: f() or True)))
        self.add_controller(ctrl)

    def _open_dlg(self): Gtk.FileDialog(title="Проект").select_folder(self, None, lambda d, r: (f := d.select_folder_finish(r)) and self._open_path(f.get_path()))

    def _open_path(self, path: str):
        self.tree.load_project(path); self.stack.set_visible_child_name("files")
        self.term.run_command(f'cd "{path}"\n'); self.lsp.start(path); self.notify(f"Проект: {os.path.basename(path)}")

    def _new_dlg(self):
        dlg = Adw.AlertDialog(heading="Новый проект Alire", body="Имя крейта:")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        ent = Gtk.Entry(placeholder_text="my_ada_app"); kind = Gtk.DropDown.new_from_strings(["--bin", "--lib"])
        box.append(ent); box.append(kind); dlg.set_extra_child(box)
        dlg.add_response("cancel", "Отмена"); dlg.add_response("next", "Папка..."); dlg.set_response_appearance("next", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda _d, r: r == "next" and ent.get_text().strip() and Gtk.FileDialog(title="Куда").select_folder(
            self, None, lambda d, res: (p := d.select_folder_finish(res)) and threading.Thread(
                target=self._init, args=(p.get_path(), ent.get_text().strip(), "--bin" if kind.get_selected() == 0 else "--lib"), daemon=True).start()))
        dlg.present(self)

    def _init(self, parent: str, name: str, flag: str):
        try:
            subprocess.run(["alr", "init", flag, name], cwd=parent, check=True, capture_output=True)
            GLib.idle_add(self._open_path, os.path.join(parent, name))
        except Exception as e: GLib.idle_add(self.notify, f"Ошибка: {e}")

    def _install(self, crate: str):
        if d := self.tree.project_dir:
            self.term.run_command(f"alr with {crate}\n")
            GLib.timeout_add(3000, lambda: (self.tree.refresh(), self.lsp.start(d), False)[-1])

