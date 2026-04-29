from __future__ import annotations

import json
from tkinter import filedialog, ttk
import tkinter as tk

from retina_suite.gui.views.widgets import ReadOnlyText


class RunPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=16)
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.vars = {
            "config_path": tk.StringVar(),
            "profile": tk.StringVar(),
            "case_id": tk.StringVar(),
            "patient_id": tk.StringVar(),
            "left_fundus": tk.StringVar(),
            "left_cropped": tk.StringVar(),
            "left_fov_mask": tk.StringVar(),
            "right_fundus": tk.StringVar(),
            "right_cropped": tk.StringVar(),
            "right_fov_mask": tk.StringVar(),
        }
        self.profile_box = None
        self.validate_command = None
        self.run_command = None
        self.load_single_example_command = None
        self.load_dual_example_command = None
        self.on_config_change = None
        self.metadata_text = tk.Text(self, height=6, wrap="word", relief="flat", borderwidth=0)
        self.status_var = tk.StringVar(value="待命")
        self.validation_view = ReadOnlyText(self, height=8)
        self._build()

    def _build(self) -> None:
        header = ttk.Frame(self, style="Hero.TFrame")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 16))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="单例运行", style="HeroTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, textvariable=self.status_var, style="HeroSubtitle.TLabel").grid(row=1, column=0, sticky="w", pady=(4, 0))

        basic_card = ttk.LabelFrame(self, text="基础配置", padding=12)
        basic_card.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(0, 12))
        basic_card.columnconfigure(1, weight=1)
        ttk.Label(basic_card, text="配置文件").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(basic_card, textvariable=self.vars["config_path"]).grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Button(basic_card, text="选择", command=self._choose_config).grid(row=0, column=2, padx=(8, 0), pady=4)
        ttk.Button(basic_card, text="刷新 Profile", command=self._refresh_profiles).grid(row=0, column=3, padx=(8, 0), pady=4)
        ttk.Label(basic_card, text="Profile").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.profile_box = ttk.Combobox(basic_card, textvariable=self.vars["profile"], state="readonly")
        self.profile_box.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(basic_card, text="case_id").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(basic_card, textvariable=self.vars["case_id"]).grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(basic_card, text="patient_id").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(basic_card, textvariable=self.vars["patient_id"]).grid(row=3, column=1, sticky="ew", pady=4)

        left_card = ttk.LabelFrame(self, text="左眼输入", padding=12)
        left_card.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        left_card.columnconfigure(1, weight=1)
        self._build_eye_fields(left_card, "left")

        right_card = ttk.LabelFrame(self, text="右眼输入", padding=12)
        right_card.grid(row=2, column=1, sticky="nsew", padx=(8, 0))
        right_card.columnconfigure(1, weight=1)
        self._build_eye_fields(right_card, "right")

        meta_card = ttk.LabelFrame(self, text="Metadata JSON", padding=12)
        meta_card.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(12, 12))
        meta_card.columnconfigure(0, weight=1)
        self.metadata_text.grid(in_=meta_card, row=0, column=0, sticky="nsew")

        action_bar = ttk.Frame(self)
        action_bar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        for index in range(5):
            action_bar.columnconfigure(index, weight=1)
        self.validate_button = ttk.Button(action_bar, text="校验输入", command=self._emit_validate)
        self.validate_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.run_button = ttk.Button(action_bar, text="开始运行", style="Accent.TButton", command=self._emit_run)
        self.run_button.grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(action_bar, text="加载示例单眼", command=self._emit_single_example).grid(row=0, column=2, sticky="ew", padx=8)
        ttk.Button(action_bar, text="加载示例双眼", command=self._emit_dual_example).grid(row=0, column=3, sticky="ew", padx=8)
        ttk.Button(action_bar, text="清空", command=self.clear_form).grid(row=0, column=4, sticky="ew", padx=(8, 0))

        result_card = ttk.LabelFrame(self, text="校验 / 运行反馈", padding=12)
        result_card.grid(row=5, column=0, columnspan=2, sticky="nsew")
        result_card.columnconfigure(0, weight=1)
        self.validation_view.grid(in_=result_card, row=0, column=0, sticky="nsew")

    def _build_eye_fields(self, parent, eye: str) -> None:
        labels = [("fundus", "Fundus"), ("cropped", "Cropped"), ("fov_mask", "FOV Mask")]
        for row, (suffix, title) in enumerate(labels):
            key = f"{eye}_{suffix}"
            ttk.Label(parent, text=title).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=4)
            ttk.Entry(parent, textvariable=self.vars[key]).grid(row=row, column=1, sticky="ew", pady=4)
            ttk.Button(parent, text="选择", command=lambda item=key: self._choose_file(item)).grid(row=row, column=2, padx=(8, 0), pady=4)

    def set_profiles(self, profiles) -> None:
        self.profile_box["values"] = list(profiles)
        if profiles and self.vars["profile"].get() not in profiles:
            self.vars["profile"].set(profiles[0])

    def get_form_data(self) -> dict:
        return {
            **{key: value.get() for key, value in self.vars.items()},
            "metadata": self.metadata_text.get("1.0", "end").strip(),
        }

    def apply_form_data(self, data: dict) -> None:
        for key, value in data.items():
            if key in self.vars:
                self.vars[key].set(str(value))
        metadata = data.get("metadata", {})
        if isinstance(metadata, dict):
            metadata = json.dumps(metadata, ensure_ascii=False, indent=2)
        self.metadata_text.delete("1.0", "end")
        self.metadata_text.insert("1.0", str(metadata))

    def clear_form(self) -> None:
        for var in self.vars.values():
            var.set("")
        self.metadata_text.delete("1.0", "end")
        self.validation_view.set_text("")
        self.status_var.set("待命")

    def set_feedback(self, text: str) -> None:
        self.validation_view.set_text(text)

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def set_running(self, running: bool) -> None:
        state = "disabled" if running else "normal"
        self.validate_button.configure(state=state)
        self.run_button.configure(state=state)

    def _choose_config(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("YAML", "*.yaml"), ("All files", "*.*")])
        if path:
            self.vars["config_path"].set(path)
            self._refresh_profiles()

    def _choose_file(self, key: str) -> None:
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp"), ("All files", "*.*")])
        if path:
            self.vars[key].set(path)

    def _refresh_profiles(self) -> None:
        if self.on_config_change:
            self.on_config_change(self.vars["config_path"].get())

    def _emit_validate(self) -> None:
        if self.validate_command:
            self.validate_command(self.get_form_data())

    def _emit_run(self) -> None:
        if self.run_command:
            self.run_command(self.get_form_data())

    def _emit_single_example(self) -> None:
        if self.load_single_example_command:
            self.load_single_example_command()

    def _emit_dual_example(self) -> None:
        if self.load_dual_example_command:
            self.load_dual_example_command()
