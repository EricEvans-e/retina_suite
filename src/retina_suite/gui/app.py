from __future__ import annotations

import tkinter as tk
from tkinter import font, ttk

from retina_suite.gui.controller import GuiController
from retina_suite.gui.services import GuiService
from retina_suite.gui.views import BatchPanel, ResultsPanel, RunPanel


class RetinaGuiApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("retina_suite 控制台")
        self.root.geometry("1560x960")
        self.root.minsize(1280, 860)
        self.status_var = tk.StringVar(value="初始化中")
        self._configure_style()
        self._build()
        self.controller = GuiController(self, GuiService())

    def _configure_style(self) -> None:
        family = self._pick_font_family()
        default_font = font.nametofont("TkDefaultFont")
        default_font.configure(family=family, size=10)
        text_font = font.nametofont("TkTextFont")
        text_font.configure(family=family, size=10)
        self.root.configure(background="#E8EEF3")
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=(family, 10))
        style.configure("TFrame", background="#E8EEF3")
        style.configure("Card.TFrame", background="#FFFFFF")
        style.configure("Hero.TFrame", background="#123A4A")
        style.configure("HeroTitle.TLabel", background="#123A4A", foreground="#FFFFFF", font=(family, 18, "bold"))
        style.configure("HeroSubtitle.TLabel", background="#123A4A", foreground="#D7E8EF", font=(family, 10))
        style.configure("Section.TLabel", background="#E8EEF3", foreground="#123A4A", font=(family, 11, "bold"))
        style.configure("Body.TLabel", background="#E8EEF3", foreground="#223548")
        style.configure("Error.TLabel", background="#FFFFFF", foreground="#A62D2D")
        style.configure("TLabelframe", background="#F7FAFC", bordercolor="#D4DEE6")
        style.configure("TLabelframe.Label", background="#F7FAFC", foreground="#123A4A", font=(family, 11, "bold"))
        style.configure("TButton", padding=(10, 8), background="#DCE7EE")
        style.map("TButton", background=[("active", "#C8D8E2")])
        style.configure("Accent.TButton", background="#1F6D7A", foreground="#FFFFFF")
        style.map("Accent.TButton", background=[("active", "#185863")], foreground=[("disabled", "#EAF2F5")])
        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=4)
        style.configure("TNotebook", background="#E8EEF3", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(16, 8), background="#D7E3EA")
        style.map("TNotebook.Tab", background=[("selected", "#FFFFFF")], foreground=[("selected", "#123A4A")])
        style.configure("Treeview", rowheight=24, fieldbackground="#FFFFFF", background="#FFFFFF")
        style.configure("Treeview.Heading", background="#123A4A", foreground="#FFFFFF", relief="flat")

    def _pick_font_family(self) -> str:
        families = set(font.families())
        for family in ("Noto Sans CJK SC", "DejaVu Sans", "Arial Unicode MS"):
            if family in families:
                return family
        return font.nametofont("TkDefaultFont").cget("family")

    def _build(self) -> None:
        shell = ttk.Frame(self.root, padding=14)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(0, weight=1)
        self.notebook = ttk.Notebook(shell)
        self.notebook.grid(row=0, column=0, sticky="nsew")
        self.run_panel = RunPanel(self.notebook)
        self.batch_panel = BatchPanel(self.notebook)
        self.results_panel = ResultsPanel(self.notebook)
        self.notebook.add(self.run_panel, text="单例运行")
        self.notebook.add(self.batch_panel, text="批量运行")
        self.notebook.add(self.results_panel, text="结果中心")
        status_bar = ttk.Frame(shell, style="Card.TFrame", padding=(12, 8))
        status_bar.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        status_bar.columnconfigure(0, weight=1)
        ttk.Label(status_bar, textvariable=self.status_var, style="Body.TLabel").grid(row=0, column=0, sticky="w")

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def show_results(self) -> None:
        self.notebook.select(self.results_panel)


def main() -> None:
    root = tk.Tk()
    RetinaGuiApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
