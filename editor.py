import os
from pathlib import Path
from gi.repository import Gtk, Adw, GtkSource, GObject, Pango, GLib


class AlsCompletion(GObject.Object, GtkSource.CompletionProvider):
    def __init__(self, get_lsp, get_fp):
        super().__init__()
        self.get_lsp, self.get_fp = get_lsp, get_fp

    def do_get_title(self): return "ALS"

    def do_populate_async(self, ctx, cancel, cb, data):
        task = GObject.Task.new(self, cancel, cb, data)
        lsp, fp, (ok, s, _) = self.get_lsp(), self.get_fp(), ctx.get_bounds()
        if not (lsp and lsp.proc and fp and ok):
            return task.return_value(None)
        lsp.request_completion(fp, s.get_line(), s.get_line_offset(), lambda items: self._done(task, items))

    def _done(self, task, items):
        st = GObject.ListStore.new(GtkSource.CompletionProposal)
        for lbl in items[:50]: st.append(GtkSource.CompletionItem(label=lbl, text=lbl))
        task.return_value(st)

    def do_populate_finish(self, res): return res.propagate_value()


class EditorManager(Gtk.Box):
    def __init__(self, on_notify=None, on_active=None, on_open_proj=None, on_new_proj=None, lsp=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, vexpand=True, hexpand=True)
        self.on_notify, self.on_active, self.lsp, self.tabs, self._n = on_notify, on_active, lsp, {}, 1

        self.search_bar = Gtk.SearchBar()
        sb = Gtk.Box(spacing=4)
        self.s_ent = Gtk.SearchEntry(placeholder_text="Поиск...", width_chars=25)
        self.s_ent.connect("search-changed", lambda e: self._cur() and self._cur().ctx.get_settings().set_search_text(e.get_text()))
        self.s_ent.connect("activate", lambda _: self._find(True))
        sb.append(self.s_ent)
        for ico, cb in [("go-up-symbolic", lambda _: self._find(False)), ("go-down-symbolic", lambda _: self._find(True))]:
            b = Gtk.Button(icon_name=ico); b.connect("clicked", cb); sb.append(b)
        self.search_bar.set_child(sb)
        self.append(self.search_bar)

        self.stack = Gtk.Stack(vexpand=True, hexpand=True)
        st = Adw.StatusPage(icon_name="applications-engineering-symbolic", title="AdaType Studio", description="Ada IDE • Alire • ALS")
        row = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        for lbl, cb, sug in [("Открыть", on_open_proj, True), ("Создать", on_new_proj, False), ("Новый файл", self.new_file, False)]:
            b = Gtk.Button(label=lbl, css_classes=["pill"] + (["suggested-action"] if sug else []))
            if cb: b.connect("clicked", lambda _, f=cb: f())
            row.append(b)
        st.set_child(row)
        self.stack.add_named(st, "welcome")

        self.tv = Adw.TabView()
        self.tv.connect("close-page", self._close)
        self.tv.connect("notify::selected-page", lambda *_: self._emit())
        self.stack.add_named(self.tv, "editor")
        self.stack.set_visible_child_name("welcome")
        self.append(self.stack)

    def _cur(self): return p.get_child() if (p := self.tv.get_selected_page()) else None

    def new_file(self):
        n = f"untitled_{self._n}.adb"; self._n += 1; self._add_tab("", None, n)

    def open_file(self, fp: str):
        if fp in self.tabs:
            self.stack.set_visible_child_name("editor"); self.tv.set_selected_page(self.tabs[fp]); return
        try: txt = open(fp, encoding="utf-8").read()
        except Exception as e: return self.on_notify and self.on_notify(f"Ошибка: {e}")
        self._add_tab(txt, fp, os.path.basename(fp))
        if self.lsp: self.lsp.did_open(fp, txt)

    def _add_tab(self, txt, fp, title):
        lm, sm = GtkSource.LanguageManager.get_default(), GtkSource.StyleSchemeManager.get_default()
        buf = GtkSource.Buffer(language=lm.guess_language(title, None) or lm.get_language("ada"),
                               style_scheme=sm.get_scheme("Adwaita-dark") or sm.get_scheme("oblivion"))
        buf.create_tag("err", underline=Pango.Underline.ERROR); buf.set_text(txt); buf.set_modified(False)
        v = GtkSource.View(buffer=buf, show_line_numbers=True, highlight_current_line=True, monospace=True, tab_width=3, insert_spaces_instead_of_tabs=True, auto_indent=True, has_tooltip=True)
        sc = Gtk.ScrolledWindow(vexpand=True, hexpand=True, child=v)
        sc.fp, sc.title, sc.buf, sc.v, sc.diags = fp, title, buf, v, []
        sc.ctx = GtkSource.SearchContext(buffer=buf, settings=GtkSource.SearchSettings(wrap_around=True)); sc.ctx.set_highlight(True)
        v.get_completion().add_provider(AlsCompletion(lambda: self.lsp, lambda: sc.fp))
        v.connect("query-tooltip", self._tip, sc)
        p = self.tv.append(sc); p.set_title(title)
        if fp: p.set_tooltip(fp); self.tabs[fp] = p
        buf.connect("modified-changed", lambda b: p.set_title(f"{'• ' if b.get_modified() else ''}{sc.title}"))
        buf.connect("changed", self._changed, sc)
        self.stack.set_visible_child_name("editor"); self.tv.set_selected_page(p)

    def _tip(self, v, x, y, _kb, tip, sc):
        ok, it = v.get_iter_at_location(*v.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, x, y))
        if not ok: return False
        ln, col = it.get_line(), it.get_line_offset()
        for d in sc.diags:
            if d["range"]["start"]["line"] <= ln <= d["range"]["end"]["line"]:
                tip.set_text(d.get("message", "")); return True
        if self.lsp and sc.fp: self.lsp.request_hover(sc.fp, ln, col, lambda t: v.set_tooltip_text(t))
        return False

    def apply_diagnostics(self, uri: str, diags: list):
        for fp, p in self.tabs.items():
            if Path(fp).resolve().as_uri() == uri:
                sc = p.get_child(); sc.diags = diags; b = sc.buf
                b.remove_tag_by_name("err", b.get_start_iter(), b.get_end_iter())
                for d in diags:
                    s, e = d["range"]["start"], d["range"]["end"]
                    ok1, i1 = b.get_iter_at_line_offset(s["line"], s["character"])
                    ok2, i2 = b.get_iter_at_line_offset(e["line"], e["character"])
                    if ok1 and ok2:
                        if i1.equal(i2): i2.forward_to_line_end()
                        b.apply_tag_by_name("err", i1, i2)

    def _changed(self, b, sc):
        t = b.get_text(b.get_start_iter(), b.get_end_iter(), True)
        if self.lsp and sc.fp: self.lsp.did_change(sc.fp, t)
        if self.on_active: self.on_active(sc.fp, t)

    def save_current(self):
        if p := self.tv.get_selected_page(): self._save(p)

    def save_all(self):
        for i in range(self.tv.get_n_pages()): self._save(self.tv.get_nth_page(i))

    def _save(self, p):
        sc = p.get_child()
        if not sc.fp:
            return Gtk.FileDialog(title="Сохранить", initial_name=sc.title).save(self.get_root(), None, self._save_as, p)
        try:
            open(sc.fp, "w", encoding="utf-8").write(sc.buf.get_text(sc.buf.get_start_iter(), sc.buf.get_end_iter(), True))
            sc.buf.set_modified(False)
            if self.on_notify: self.on_notify(f"Сохранено: {sc.title}")
        except Exception as e:
            if self.on_notify: self.on_notify(f"Ошибка: {e}")

    def _save_as(self, dlg, res, p):
        try:
            if f := dlg.save_finish(res):
                sc = p.get_child(); sc.fp = f.get_path(); sc.title = os.path.basename(sc.fp)
                p.set_tooltip(sc.fp); self.tabs[sc.fp] = p; self._save(p)
                if self.lsp: self.lsp.did_open(sc.fp, sc.buf.get_text(sc.buf.get_start_iter(), sc.buf.get_end_iter(), True))
        except Exception: pass

    def switch_spec_body(self):
        if (sc := self._cur()) and sc.fp:
            b, e = os.path.splitext(sc.fp)
            t = b + (".adb" if e == ".ads" else ".ads") if e in (".ads", ".adb") else None
            if t and os.path.exists(t): self.open_file(t)

    def goto_definition(self):
        if self.lsp and (sc := self._cur()) and sc.fp:
            it = sc.buf.get_iter_at_mark(sc.buf.get_insert())
            self.lsp.request_definition(sc.fp, it.get_line(), it.get_line_offset(), lambda f, l: os.path.exists(f) and (self.open_file(f), GLib.idle_add(lambda: self.jump_to_line(l) or False)))

    def jump_to_line(self, line: int):
        if (sc := self._cur()) and (res := sc.buf.get_iter_at_line(max(0, line - 1)))[0]:
            sc.buf.place_cursor(res[1]); sc.v.scroll_to_iter(res[1], 0.2, False, 0.0, 0.5); sc.v.grab_focus()

    def toggle_search(self):
        if self.stack.get_visible_child_name() == "editor":
            self.search_bar.set_search_mode(not self.search_bar.get_search_mode())
            if self.search_bar.get_search_mode(): self.s_ent.grab_focus()

    def _find(self, fwd: bool):
        if sc := self._cur():
            it = sc.buf.get_iter_at_mark(sc.buf.get_insert() if fwd else sc.buf.get_selection_bound())
            ok, s, e, _ = (sc.ctx.forward if fwd else sc.ctx.backward)(it)
            if ok: sc.buf.select_range(s, e); sc.v.scroll_to_iter(s, 0.2, False, 0.0, 0.5)

    def _emit(self):
        if not (sc := self._cur()): return self.on_active and self.on_active(None, None)
        if self.lsp and sc.fp: self.lsp.request_symbols(sc.fp)
        elif self.on_active: self.on_active(sc.fp, sc.buf.get_text(sc.buf.get_start_iter(), sc.buf.get_end_iter(), True))

    def _close(self, _tv, p):
        if p.get_child().fp: self.tabs.pop(p.get_child().fp, None)
        GLib.idle_add(lambda: (self.tv.get_n_pages() == 0 and (self.search_bar.set_search_mode(False), self.stack.set_visible_child_name("welcome")), False)[-1])
        return False

