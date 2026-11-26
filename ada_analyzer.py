class AdaSemanticEngine:
    def __init__(self):
        self.available = False
        self.ctx = None
        try:
            import libadalang as lal
            self.lal = lal
            self.ctx = lal.AnalysisContext()
            self.available = True
        except ImportError:
            self.lal = None

    def get_outline(self, filepath: str, content: str | None = None):
        """Возвращает список (имя, тип_узла, строка) для дерева символов."""
        if not self.available or not self.ctx:
            return []

        if content is not None:
            unit = self.ctx.get_from_buffer(filepath, buffer=content)
        else:
            unit = self.ctx.get_from_file(filepath)

        if not unit or not unit.root:
            return []

        symbols = []
        target_types = (
            self.lal.SubpSpec,
            self.lal.PackageDecl,
            self.lal.PackageBody,
            self.lal.TypeDecl,
            self.lal.TaskTypeDecl,
            self.lal.ProtectedTypeDecl,
        )

        kind_labels = {
            "SubpSpec": "subprogram",
            "PackageDecl": "package spec",
            "PackageBody": "package body",
            "TypeDecl": "type",
            "TaskTypeDecl": "task",
            "ProtectedTypeDecl": "protected",
        }

        for node in unit.root.findall(target_types):
            line = node.sloc_range.start.line
            raw_type = type(node).__name__
            label = kind_labels.get(raw_type, raw_type)

            name_text = ""
            if hasattr(node, "f_name") and node.f_name:
                name_text = node.f_name.text
            elif hasattr(node, "f_subp_name") and node.f_subp_name:
                name_text = node.f_subp_name.text

            if not name_text:
                name_text = node.text.splitlines()[:50]

            symbols.append((name_text.strip(), label, line))

        return symbols

