from __future__ import annotations

import queue
import threading
from pathlib import Path
from tkinter import messagebox

from retina_suite.gui.services import GuiBatchResult, GuiRunResult, GuiService, ValidationError
from retina_suite.gui.views.widgets import load_preview_image


class GuiController:
    def __init__(self, app, service: GuiService):
        self.app = app
        self.root = app.root
        self.service = service
        self.events: queue.Queue = queue.Queue()
        self.job_running = False
        self.current_job_kind = ""
        self.current_run_id = ""
        self.current_log_path = ""
        self.last_output_path = ""
        self.run_entries = []
        self.case_entries = []
        self.app.run_panel.validate_command = self.validate_single_form
        self.app.run_panel.run_command = self.start_single_run
        self.app.run_panel.load_single_example_command = self.load_single_example
        self.app.run_panel.load_dual_example_command = self.load_dual_example
        self.app.run_panel.on_config_change = self.refresh_run_profiles
        self.app.batch_panel.scan_command = self.scan_manifest_dir
        self.app.batch_panel.run_command = self.start_batch_run
        self.app.batch_panel.open_output_command = self.open_last_output
        self.app.batch_panel.on_config_change = self.refresh_batch_profiles
        self.app.results_panel.run_select_command = self.select_run
        self.app.results_panel.case_select_command = self.select_case
        self.app.results_panel.refresh_command = self.refresh_results
        self.app.results_panel.open_file_command = self.open_path
        self.app.results_panel.open_directory_command = self.open_parent_directory
        self.app.results_panel.artifact_select_command = self.preview_artifact
        self._initialize_defaults()
        self.root.after(150, self._poll_events)

    def _initialize_defaults(self) -> None:
        default_config = self.service.default_config_path()
        self.app.run_panel.vars["config_path"].set(default_config)
        self.app.batch_panel.config_var.set(default_config)
        self.app.batch_panel.manifest_dir_var.set(str((self.service.project_root / "cases" / "examples").resolve()))
        self.refresh_run_profiles(default_config)
        self.refresh_batch_profiles(default_config)
        self.load_single_example()
        self.refresh_results()
        self.app.set_status("界面已就绪")

    def refresh_run_profiles(self, config_path: str) -> None:
        try:
            profiles = self.service.profile_names(config_path)
        except Exception as exc:
            self.app.run_panel.set_feedback(str(exc))
            return
        self.app.run_panel.set_profiles(profiles)

    def refresh_batch_profiles(self, config_path: str) -> None:
        try:
            profiles = self.service.profile_names(config_path)
        except Exception as exc:
            self.app.batch_panel.set_preview(str(exc))
            return
        self.app.batch_panel.set_profiles(profiles)

    def validate_single_form(self, form_data: dict) -> None:
        try:
            manifest = self.service.build_case_manifest(form_data)
        except ValidationError as exc:
            self.app.run_panel.set_feedback(str(exc))
            self.app.run_panel.set_status("校验失败")
            return
        self.app.run_panel.set_feedback(
            f"校验通过\ncase_id: {manifest.case_id}\npatient_id: {manifest.patient_id}\n"
            f"left fundus: {manifest.eyes.left.fundus or '-'}\nright fundus: {manifest.eyes.right.fundus or '-'}"
        )
        self.app.run_panel.set_status("校验通过")

    def load_single_example(self) -> None:
        self.app.run_panel.apply_form_data(self.service.example_single_form())
        self.app.run_panel.set_feedback("已载入单眼示例。")

    def load_dual_example(self) -> None:
        self.app.run_panel.apply_form_data(self.service.example_dual_form())
        self.app.run_panel.set_feedback("已载入双眼示例。")

    def scan_manifest_dir(self, form_data: dict) -> None:
        try:
            manifest_paths = self.service.scan_manifest_dir(form_data["manifest_dir"])
        except ValidationError as exc:
            self.app.batch_panel.set_preview(str(exc))
            self.app.batch_panel.set_status("目录检查失败")
            return
        preview = "\n".join(manifest_paths[:20]) or "目录中没有 YAML manifest。"
        if len(manifest_paths) > 20:
            preview += f"\n... 共 {len(manifest_paths)} 个 manifest"
        self.app.batch_panel.set_preview(preview)
        self.app.batch_panel.set_summary(f"待执行 manifest 数量: {len(manifest_paths)}")
        self.app.batch_panel.set_status("目录检查完成")

    def start_single_run(self, form_data: dict) -> None:
        if self.job_running:
            return
        self.job_running = True
        self.current_job_kind = "single"
        self.app.run_panel.set_running(True)
        self.app.batch_panel.set_running(True)
        self.app.run_panel.set_status("正在运行...")
        self.app.set_status("正在执行单例推理")
        thread = threading.Thread(
            target=self._run_single_worker,
            args=(form_data,),
            daemon=True,
        )
        thread.start()

    def start_batch_run(self, form_data: dict) -> None:
        if self.job_running:
            return
        self.job_running = True
        self.current_job_kind = "batch"
        self.app.run_panel.set_running(True)
        self.app.batch_panel.set_running(True)
        self.app.batch_panel.set_status("正在批量执行...")
        self.app.set_status("正在执行批量推理")
        thread = threading.Thread(
            target=self._run_batch_worker,
            args=(form_data,),
            daemon=True,
        )
        thread.start()

    def _run_single_worker(self, form_data: dict) -> None:
        try:
            result = self.service.run_single_case(
                config_path=form_data["config_path"],
                profile_name=form_data["profile"],
                form_data=form_data,
                status_callback=self.events.put,
            )
        except Exception as exc:
            self.events.put({"event": "job_error", "message": str(exc)})
            return
        self.events.put({"event": "single_finished", "result": result})

    def _run_batch_worker(self, form_data: dict) -> None:
        try:
            result = self.service.run_batch_cases(
                config_path=form_data["config_path"],
                profile_name=form_data["profile"],
                manifest_dir=form_data["manifest_dir"],
                status_callback=self.events.put,
            )
        except Exception as exc:
            self.events.put({"event": "job_error", "message": str(exc)})
            return
        self.events.put({"event": "batch_finished", "result": result})

    def _poll_events(self) -> None:
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            self._handle_event(event)
        if self.job_running and self.current_run_id:
            try:
                log_tail = self.service.read_run_log(self.current_run_id, tail=100)
            except Exception:
                log_tail = ""
            if self.current_job_kind == "batch":
                self.app.batch_panel.set_log_preview(log_tail)
            else:
                self.app.run_panel.set_feedback(log_tail or "正在写入日志...")
        self.root.after(200, self._poll_events)

    def _handle_event(self, event: dict) -> None:
        name = event.get("event")
        if name == "job_prepared":
            self.current_run_id = str(event.get("run_id", ""))
            self.current_log_path = str(event.get("log_path", ""))
            self.last_output_path = str(Path(self.current_log_path).parent) if self.current_log_path else ""
            return
        if name == "case_started":
            self.app.batch_panel.set_status(f"正在执行: {event.get('case_id')}")
            return
        if name == "job_finished":
            return
        if name == "job_error":
            self.job_running = False
            self.app.run_panel.set_running(False)
            self.app.batch_panel.set_running(False)
            self.app.set_status("运行失败")
            self.app.run_panel.set_status("失败")
            self.app.batch_panel.set_status("失败")
            messagebox.showerror("运行失败", str(event.get("message", "未知错误")))
            return
        if name == "single_finished":
            self._handle_single_finished(event["result"])
            return
        if name == "batch_finished":
            self._handle_batch_finished(event["result"])

    def _handle_single_finished(self, result: GuiRunResult) -> None:
        self.job_running = False
        self.current_run_id = result.run_id
        self.current_log_path = result.log_path
        self.last_output_path = result.run_root
        self.app.run_panel.set_running(False)
        self.app.batch_panel.set_running(False)
        self.app.run_panel.set_status(f"完成: {result.report.case_info.get('case_id')}")
        self.app.run_panel.set_feedback(f"运行完成\nrun_id: {result.run_id}\nlog: {result.log_path}")
        self.app.set_status("单例推理完成")
        self.refresh_results(select_run_id=result.run_id, select_case_id=str(result.report.case_info.get("case_id", "")))
        self.app.show_results()

    def _handle_batch_finished(self, result: GuiBatchResult) -> None:
        self.job_running = False
        self.current_run_id = result.run_id
        self.current_log_path = result.log_path
        self.last_output_path = result.run_root
        self.app.run_panel.set_running(False)
        self.app.batch_panel.set_running(False)
        success = sum(1 for report in result.reports for item in report.module_results if item.status == "success")
        skipped = sum(1 for report in result.reports for item in report.module_results if item.status == "skipped")
        failed = sum(1 for report in result.reports for item in report.module_results if item.status == "failed")
        self.app.batch_panel.set_status("批量完成")
        self.app.batch_panel.set_summary(
            f"run_id: {result.run_id} | case 数: {len(result.reports)} | success: {success} | skipped: {skipped} | failed: {failed}"
        )
        self.app.batch_panel.set_log_preview(self.service.read_run_log(result.run_id, tail=100))
        self.app.set_status("批量推理完成")
        self.refresh_results(select_run_id=result.run_id)
        self.app.show_results()

    def refresh_results(self, select_run_id: str | None = None, select_case_id: str | None = None) -> None:
        self.run_entries = self.service.list_runs()
        self.app.results_panel.set_runs(self.run_entries)
        if not self.run_entries:
            self.app.results_panel.set_case_summary("暂无历史结果。")
            return
        target_index = 0
        if select_run_id:
            for index, item in enumerate(self.run_entries):
                if item.run_id == select_run_id:
                    target_index = index
                    break
        self.select_run(target_index, select_case_id=select_case_id, update_selection=True)

    def select_run(self, index: int, select_case_id: str | None = None, update_selection: bool = False) -> None:
        if not self.run_entries:
            return
        if index >= len(self.run_entries):
            index = 0
        run_entry = self.run_entries[index]
        if update_selection:
            self.app.results_panel.select_run(index)
        self.case_entries = self.service.list_cases(run_entry.run_id)
        self.app.results_panel.set_cases(self.case_entries)
        self.app.results_panel.set_case_summary(
            f"当前 run_id: {run_entry.run_id} | case 数: {run_entry.case_count} | log: {'有' if run_entry.has_run_log else '无'}"
        )
        if self.case_entries:
            case_index = 0
            if select_case_id:
                for idx, item in enumerate(self.case_entries):
                    if item.case_id == select_case_id:
                        case_index = idx
                        break
            self.select_case(case_index, update_selection=True)
        else:
            self.app.results_panel.render_case({"generated_files": {}, "module_results": [], "case_info": {}})
            self.app.results_panel.set_log_text(self.service.read_run_log(run_entry.run_id, tail=200))

    def select_case(self, index: int, update_selection: bool = False) -> None:
        run_selection = self.app.results_panel.run_list.curselection()
        if not run_selection or not self.case_entries:
            return
        run_entry = self.run_entries[run_selection[0]]
        if index >= len(self.case_entries):
            index = 0
        case_entry = self.case_entries[index]
        if update_selection:
            self.app.results_panel.select_case(index)
        payload = self.service.load_case_result(run_entry.run_id, case_entry.case_id)
        self.app.results_panel.render_case(payload)
        self.app.results_panel.set_log_text(self.service.read_run_log(run_entry.run_id, tail=200))
        self.app.results_panel.set_case_summary(
            f"case_id: {case_entry.case_id} | patient_id: {case_entry.patient_id} | "
            f"success: {case_entry.success_count} | skipped: {case_entry.skipped_count} | failed: {case_entry.failed_count}"
        )

    def preview_artifact(self, _module_name: str, artifact: dict) -> None:
        image = load_preview_image(str(artifact.get("path", "")))
        caption = f"{artifact.get('name', '')}\n{artifact.get('description', '')}\n{artifact.get('path', '')}"
        self.app.results_panel.set_preview_image(image, caption)

    def open_last_output(self) -> None:
        if self.last_output_path:
            self.service.open_path(self.last_output_path)

    def open_path(self, path: str) -> None:
        self.service.open_path(path)

    def open_parent_directory(self, path: str) -> None:
        self.service.open_path(str(Path(path).resolve().parent))
