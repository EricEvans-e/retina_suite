from __future__ import annotations

import base64
from pathlib import Path
from tkinter import PhotoImage, Text, ttk
import tkinter as tk

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None


class ScrollableFrame(ttk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background="#EEF3F7")
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.container = ttk.Frame(self)
        self.container.bind("<Configure>", self._on_configure)
        self.canvas.create_window((0, 0), window=self.container, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def _on_configure(self, _event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))


class ReadOnlyText(ttk.Frame):
    def __init__(self, master, height: int = 8, **kwargs):
        super().__init__(master, **kwargs)
        self.text = Text(self, wrap="word", height=height, relief="flat", borderwidth=0, background="#FFFFFF")
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=self.scrollbar.set, state="disabled")
        self.text.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def set_text(self, value: str) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", value)
        self.text.configure(state="disabled")


class MetricTree(ttk.Treeview):
    def __init__(self, master, **kwargs):
        super().__init__(master, columns=("value",), show="tree headings", **kwargs)
        self.heading("#0", text="字段")
        self.heading("value", text="值")
        self.column("#0", width=220, anchor="w")
        self.column("value", width=380, anchor="w")

    def load_mapping(self, value) -> None:
        self.delete(*self.get_children())
        self._insert_value("", "metrics", value)

    def _insert_value(self, parent: str, key: str, value) -> None:
        if isinstance(value, dict):
            node = self.insert(parent, "end", text=str(key), values=("",))
            for child_key, child_value in value.items():
                self._insert_value(node, str(child_key), child_value)
            return
        if isinstance(value, list):
            node = self.insert(parent, "end", text=str(key), values=("",))
            for index, child_value in enumerate(value):
                self._insert_value(node, f"[{index}]", child_value)
            return
        self.insert(parent, "end", text=str(key), values=(str(value),))


def load_preview_image(image_path: str, max_size: tuple[int, int] = (700, 520)) -> PhotoImage | None:
    if cv2 is None:
        return None
    image = cv2.imread(str(Path(image_path)))
    if image is None:
        return None
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    height, width = image.shape[:2]
    scale = min(max_size[0] / max(width, 1), max_size[1] / max(height, 1), 1.0)
    resized = cv2.resize(image, (max(int(width * scale), 1), max(int(height * scale), 1)), interpolation=cv2.INTER_AREA)
    success, encoded = cv2.imencode(".png", cv2.cvtColor(resized, cv2.COLOR_RGB2BGR))
    if not success:
        return None
    return PhotoImage(data=base64.b64encode(encoded.tobytes()).decode("ascii"))
