from __future__ import annotations

from collections import defaultdict
from tkinter import ttk
import tkinter as tk

from retina_suite.gui.views.widgets import MetricTree, ReadOnlyText, ScrollableFrame


class ResultsPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=16)
        self.run_select_command = None
        self.case_select_command = None
        self.refresh_command = None
        self.open_file_command = None
        self.open_directory_command = None
        self.artifact_select_command = None
        self.run_list = None
        self.case_list = None
        self.module_cards = None
        self.overview_view = None
        self.log_view = None
        self.file_tree = None
        self.artifact_modules = None
        self.artifact_list = None
        self.artifact_preview_label = None
        self.artifact_info_var = tk.StringVar(value="未选择图片")
        self.case_summary_var = tk.StringVar(value="请选择运行记录")
        self._artifact_lookup = {}
        self._image_ref = None
        self._build()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        header = ttk.Frame(self, style="Hero.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="结果中心", style="HeroTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, textvariable=self.case_summary_var, style="HeroSubtitle.TLabel").grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Button(header, text="刷新历史", command=self._emit_refresh).grid(row=0, column=1, rowspan=2, sticky="e")

        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.grid(row=1, column=0, sticky="nsew")

        run_frame = ttk.Frame(paned, padding=12)
        run_frame.columnconfigure(0, weight=1)
        run_frame.rowconfigure(1, weight=1)
        ttk.Label(run_frame, text="Run 历史", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.run_list = tk.Listbox(run_frame, exportselection=False, activestyle="none")
        self.run_list.grid(row=1, column=0, sticky="nsew")
        self.run_list.bind("<<ListboxSelect>>", self._on_run_selected)
        paned.add(run_frame, weight=1)

        case_frame = ttk.Frame(paned, padding=12)
        case_frame.columnconfigure(0, weight=1)
        case_frame.rowconfigure(2, weight=1)
        ttk.Label(case_frame, text="Case 列表", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        ttk.Label(case_frame, textvariable=self.case_summary_var, style="Body.TLabel", wraplength=300, justify="left").grid(
            row=1, column=0, sticky="ew", pady=(0, 8)
        )
        self.case_list = tk.Listbox(case_frame, exportselection=False, activestyle="none")
        self.case_list.grid(row=2, column=0, sticky="nsew")
        self.case_list.bind("<<ListboxSelect>>", self._on_case_selected)
        paned.add(case_frame, weight=1)

        detail_frame = ttk.Frame(paned, padding=12)
        detail_frame.columnconfigure(0, weight=1)
        detail_frame.rowconfigure(0, weight=1)
        notebook = ttk.Notebook(detail_frame)
        notebook.grid(row=0, column=0, sticky="nsew")
        paned.add(detail_frame, weight=4)

        overview_tab = ttk.Frame(notebook, padding=12)
        overview_tab.columnconfigure(0, weight=1)
        overview_tab.rowconfigure(0, weight=1)
        self.overview_view = ReadOnlyText(overview_tab, height=24)
        self.overview_view.grid(row=0, column=0, sticky="nsew")
        notebook.add(overview_tab, text="总览")

        modules_tab = ttk.Frame(notebook, padding=12)
        modules_tab.columnconfigure(0, weight=1)
        modules_tab.rowconfigure(0, weight=1)
        self.module_cards = ScrollableFrame(modules_tab)
        self.module_cards.grid(row=0, column=0, sticky="nsew")
        notebook.add(modules_tab, text="模块结果")

        artifacts_tab = ttk.Frame(notebook, padding=12)
        artifacts_tab.columnconfigure(2, weight=1)
        artifacts_tab.rowconfigure(1, weight=1)
        ttk.Label(artifacts_tab, text="模块", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(artifacts_tab, text="图片", style="Section.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Label(artifacts_tab, text="预览", style="Section.TLabel").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.artifact_modules = tk.Listbox(artifacts_tab, exportselection=False, activestyle="none", width=20)
        self.artifact_modules.grid(row=1, column=0, sticky="nsw")
        self.artifact_modules.bind("<<ListboxSelect>>", self._on_artifact_module_selected)
        self.artifact_list = tk.Listbox(artifacts_tab, exportselection=False, activestyle="none", width=24)
        self.artifact_list.grid(row=1, column=1, sticky="nsw", padx=(12, 0))
        self.artifact_list.bind("<<ListboxSelect>>", self._on_artifact_selected)
        preview = ttk.Frame(artifacts_tab, style="Card.TFrame", padding=12)
        preview.grid(row=1, column=2, sticky="nsew", padx=(12, 0))
        preview.columnconfigure(0, weight=1)
        preview.rowconfigure(0, weight=1)
        self.artifact_preview_label = ttk.Label(preview, text="暂无图片", anchor="center")
        self.artifact_preview_label.grid(row=0, column=0, sticky="nsew")
        ttk.Label(preview, textvariable=self.artifact_info_var, style="Body.TLabel", wraplength=420, justify="left").grid(
            row=1, column=0, sticky="ew", pady=(8, 0)
        )
        notebook.add(artifacts_tab, text="Artifacts")

        logs_tab = ttk.Frame(notebook, padding=12)
        logs_tab.columnconfigure(0, weight=1)
        logs_tab.rowconfigure(0, weight=1)
        self.log_view = ReadOnlyText(logs_tab, height=24)
        self.log_view.grid(row=0, column=0, sticky="nsew")
        notebook.add(logs_tab, text="日志")

        files_tab = ttk.Frame(notebook, padding=12)
        files_tab.columnconfigure(0, weight=1)
        files_tab.rowconfigure(0, weight=1)
        self.file_tree = ttk.Treeview(files_tab, columns=("path",), show="headings")
        self.file_tree.heading("path", text="文件路径")
        self.file_tree.column("path", anchor="w", width=520)
        self.file_tree.grid(row=0, column=0, columnspan=2, sticky="nsew")
        ttk.Button(files_tab, text="打开文件", command=self._emit_open_file).grid(row=1, column=0, sticky="ew", pady=(8, 0), padx=(0, 8))
        ttk.Button(files_tab, text="打开所在目录", command=self._emit_open_directory).grid(row=1, column=1, sticky="ew", pady=(8, 0))
        notebook.add(files_tab, text="文件")

    def set_runs(self, runs) -> None:
        self.run_list.delete(0, "end")
        for item in runs:
            self.run_list.insert("end", f"{item.run_id}  ({item.case_count} cases)")

    def select_run(self, index: int) -> None:
        self.run_list.selection_clear(0, "end")
        self.run_list.selection_set(index)
        self.run_list.activate(index)
        self._on_run_selected()

    def set_cases(self, cases) -> None:
        self.case_list.delete(0, "end")
        for item in cases:
            status_text = f"S{item.success_count}/K{item.skipped_count}/F{item.failed_count}"
            self.case_list.insert("end", f"{item.case_id}  [{status_text}]")

    def select_case(self, index: int) -> None:
        self.case_list.selection_clear(0, "end")
        self.case_list.selection_set(index)
        self.case_list.activate(index)
        self._on_case_selected()

    def set_case_summary(self, text: str) -> None:
        self.case_summary_var.set(text)

    def render_case(self, payload: dict) -> None:
        self._render_overview(payload)
        self._render_modules(payload)
        self._render_artifacts(payload)
        self._render_files(payload)

    def set_log_text(self, text: str) -> None:
        self.log_view.set_text(text)

    def set_preview_image(self, image, caption: str) -> None:
        self._image_ref = image
        if image is None:
            self.artifact_preview_label.configure(image="", text="暂无图片")
        else:
            self.artifact_preview_label.configure(image=image, text="")
        self.artifact_info_var.set(caption)

    def current_file_path(self) -> str:
        selected = self.file_tree.selection()
        if not selected:
            return ""
        return str(self.file_tree.item(selected[0], "values")[0])

    def _render_overview(self, payload: dict) -> None:
        case_info = payload.get("case_info") or {}
        module_results = payload.get("module_results") or []
        lines = [
            f"case_id: {case_info.get('case_id', '')}",
            f"patient_id: {case_info.get('patient_id', '')}",
            f"profile: {case_info.get('profile', '')}",
            f"generated_at: {payload.get('generated_at', '')}",
            "",
            "总体结论",
            str(payload.get("overall_conclusion", "")),
            "",
            "输入",
            json_like(case_info.get("inputs", {})),
            "",
            "模块执行",
        ]
        for item in module_results:
            lines.append(f"- {item.get('module_name')}: {item.get('status')} | {item.get('timing_ms')} ms | {item.get('summary')}")
        self.overview_view.set_text("\n".join(lines))

    def _render_modules(self, payload: dict) -> None:
        container = self.module_cards.container
        for child in container.winfo_children():
            child.destroy()
        for index, module in enumerate(payload.get("module_results") or []):
            card = ttk.LabelFrame(container, text=str(module.get("module_name", "module")), padding=12)
            card.grid(row=index, column=0, sticky="ew", pady=(0, 12))
            card.columnconfigure(0, weight=1)
            ttk.Label(card, text=f"状态: {module.get('status')}    耗时: {module.get('timing_ms')} ms", style="Body.TLabel").grid(
                row=0, column=0, sticky="w"
            )
            ttk.Label(card, text=f"摘要: {module.get('summary', '')}", style="Body.TLabel", wraplength=780, justify="left").grid(
                row=1, column=0, sticky="ew", pady=(6, 6)
            )
            if module.get("error"):
                ttk.Label(card, text=f"错误: {module.get('error')}", style="Error.TLabel", wraplength=780, justify="left").grid(
                    row=2, column=0, sticky="ew", pady=(0, 6)
                )
            metric_tree = MetricTree(card, height=6)
            metric_tree.grid(row=3, column=0, sticky="ew")
            metric_tree.load_mapping(module.get("metrics") or {})

    def _render_artifacts(self, payload: dict) -> None:
        self.artifact_modules.delete(0, "end")
        self.artifact_list.delete(0, "end")
        self._artifact_lookup = defaultdict(list)
        for module in payload.get("module_results") or []:
            module_name = str(module.get("module_name", ""))
            for artifact in module.get("artifacts") or []:
                if artifact.get("kind") == "image":
                    self._artifact_lookup[module_name].append(artifact)
        for module_name in sorted(self._artifact_lookup):
            self.artifact_modules.insert("end", module_name)
        self.set_preview_image(None, "未选择图片")

    def _render_files(self, payload: dict) -> None:
        self.file_tree.delete(*self.file_tree.get_children())
        for label, path in (payload.get("generated_files") or {}).items():
            self.file_tree.insert("", "end", iid=label, values=(path,))

    def _on_run_selected(self, _event=None) -> None:
        selection = self.run_list.curselection()
        if selection and self.run_select_command:
            self.run_select_command(selection[0])

    def _on_case_selected(self, _event=None) -> None:
        selection = self.case_list.curselection()
        if selection and self.case_select_command:
            self.case_select_command(selection[0])

    def _on_artifact_module_selected(self, _event=None) -> None:
        selection = self.artifact_modules.curselection()
        self.artifact_list.delete(0, "end")
        if not selection:
            return
        module_name = self.artifact_modules.get(selection[0])
        for artifact in self._artifact_lookup.get(module_name, []):
            self.artifact_list.insert("end", artifact.get("name", "image"))
        if self.artifact_list.size():
            self.artifact_list.selection_set(0)
            self._on_artifact_selected()

    def _on_artifact_selected(self, _event=None) -> None:
        module_selection = self.artifact_modules.curselection()
        artifact_selection = self.artifact_list.curselection()
        if not module_selection or not artifact_selection or not self.artifact_select_command:
            return
        module_name = self.artifact_modules.get(module_selection[0])
        artifact = self._artifact_lookup[module_name][artifact_selection[0]]
        self.artifact_select_command(module_name, artifact)

    def _emit_refresh(self) -> None:
        if self.refresh_command:
            self.refresh_command()

    def _emit_open_file(self) -> None:
        path = self.current_file_path()
        if path and self.open_file_command:
            self.open_file_command(path)

    def _emit_open_directory(self) -> None:
        path = self.current_file_path()
        if path and self.open_directory_command:
            self.open_directory_command(path)


def json_like(value) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, indent=2)
