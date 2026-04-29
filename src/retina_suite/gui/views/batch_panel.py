from __future__ import annotations

from tkinter import filedialog, ttk
import tkinter as tk

from retina_suite.gui.views.widgets import ReadOnlyText


class BatchPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=16)
        self.columnconfigure(0, weight=1)
        self.profile_var = tk.StringVar()
        self.config_var = tk.StringVar()
        self.manifest_dir_var = tk.StringVar()
        self.status_var = tk.StringVar(value="待命")
        self.summary_var = tk.StringVar(value="尚未执行批量任务。")
        self.scan_command = None
        self.run_command = None
        self.open_output_command = None
        self.on_config_change = None
        self.profile_box = None
        self.preview_view = ReadOnlyText(self, height=10)
        self.log_view = ReadOnlyText(self, height=14)
        self._build()

    def _build(self) -> None:
        header = ttk.Frame(self, style="Hero.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="批量运行", style="HeroTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, textvariable=self.status_var, style="HeroSubtitle.TLabel").grid(row=1, column=0, sticky="w", pady=(4, 0))

        form = ttk.LabelFrame(self, text="批量配置", padding=12)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text="配置文件").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(form, textvariable=self.config_var).grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Button(form, text="选择", command=self._choose_config).grid(row=0, column=2, padx=(8, 0), pady=4)
        ttk.Button(form, text="刷新 Profile", command=self._refresh_profiles).grid(row=0, column=3, padx=(8, 0), pady=4)
        ttk.Label(form, text="Profile").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.profile_box = ttk.Combobox(form, textvariable=self.profile_var, state="readonly")
        self.profile_box.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(form, text="Manifest 目录").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(form, textvariable=self.manifest_dir_var).grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Button(form, text="选择", command=self._choose_dir).grid(row=2, column=2, padx=(8, 0), pady=4)

        button_bar = ttk.Frame(self)
        button_bar.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        button_bar.columnconfigure(0, weight=1)
        button_bar.columnconfigure(1, weight=1)
        button_bar.columnconfigure(2, weight=1)
        self.scan_button = ttk.Button(button_bar, text="检查目录", command=self._emit_scan)
        self.scan_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.run_button = ttk.Button(button_bar, text="开始批量", style="Accent.TButton", command=self._emit_run)
        self.run_button.grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(button_bar, text="打开输出目录", command=self._emit_open_output).grid(row=0, column=2, sticky="ew", padx=(8, 0))

        summary = ttk.LabelFrame(self, text="任务摘要", padding=12)
        summary.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(summary, textvariable=self.summary_var, style="Body.TLabel").grid(row=0, column=0, sticky="w")

        preview = ttk.LabelFrame(self, text="Manifest 预览", padding=12)
        preview.grid(row=4, column=0, sticky="nsew", pady=(0, 12))
        preview.columnconfigure(0, weight=1)
        self.preview_view.grid(in_=preview, row=0, column=0, sticky="nsew")

        logs = ttk.LabelFrame(self, text="最近日志", padding=12)
        logs.grid(row=5, column=0, sticky="nsew")
        logs.columnconfigure(0, weight=1)
        self.log_view.grid(in_=logs, row=0, column=0, sticky="nsew")
        self.rowconfigure(5, weight=1)

    def set_profiles(self, profiles) -> None:
        self.profile_box["values"] = list(profiles)
        if profiles and self.profile_var.get() not in profiles:
            self.profile_var.set(profiles[0])

    def get_form_data(self) -> dict:
        return {
            "config_path": self.config_var.get(),
            "profile": self.profile_var.get(),
            "manifest_dir": self.manifest_dir_var.get(),
        }

    def set_preview(self, text: str) -> None:
        self.preview_view.set_text(text)

    def set_log_preview(self, text: str) -> None:
        self.log_view.set_text(text)

    def set_summary(self, text: str) -> None:
        self.summary_var.set(text)

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def set_running(self, running: bool) -> None:
        state = "disabled" if running else "normal"
        self.scan_button.configure(state=state)
        self.run_button.configure(state=state)

    def _choose_config(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("YAML", "*.yaml"), ("All files", "*.*")])
        if path:
            self.config_var.set(path)
            self._refresh_profiles()

    def _choose_dir(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.manifest_dir_var.set(path)

    def _refresh_profiles(self) -> None:
        if self.on_config_change:
            self.on_config_change(self.config_var.get())

    def _emit_scan(self) -> None:
        if self.scan_command:
            self.scan_command(self.get_form_data())

    def _emit_run(self) -> None:
        if self.run_command:
            self.run_command(self.get_form_data())

    def _emit_open_output(self) -> None:
        if self.open_output_command:
            self.open_output_command()
