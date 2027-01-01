# -*- coding: utf-8 -*-
"""
配置与状态管理服务 (ConfigStateService)
负责应用持久化配置读写、工作区 JSON 配置保存/加载、
以及实时监控/MDP 可视化编辑器弹窗调度。
"""

import json
import os

from gui.qt_compat import exec_dialog
from gui.qt_compat import QDialog, QFileDialog, QMessageBox

from core.io_safety import validate_gmx_executable_path
from gui.dialogs.mdp_editor import MdpEditorDialog
from gui.dialogs.simulation_monitor import SimulationMonitorDialog
from gui.i18n import get_language as i18n_get_language, tr


def _select_box_type_combo(combo, raw_value: str) -> bool:
    """Select box type across zh/en localized labels by exact match or leading keyword token."""
    if not raw_value:
        return False
    val = str(raw_value).strip()
    idx = combo.findText(val)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return True
    token = val.split("(")[0].strip().lower()
    if token:
        for i in range(combo.count()):
            item_token = combo.itemText(i).split("(")[0].strip().lower()
            if item_token == token:
                combo.setCurrentIndex(i)
                return True
    return False


def _select_size_mode_combo(combo, raw_value: str) -> bool:
    """Select box size mode across zh/en labels and canonical itemData ('margin' / 'box')."""
    if not raw_value:
        return False
    val = str(raw_value).strip()
    idx = combo.findData(val)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return True
    idx = combo.findText(val)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return True
    low = val.lower()
    canonical = "box" if ("-box" in low or "边长" in val or "dimensions" in low or low == "box") else "margin"
    idx = combo.findData(canonical)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return True
    return False


class ConfigStateService:
    """管理持久化配置与工作区参数快照的保存与恢复。"""

    def __init__(self, gui):
        self._gui = gui

    def load_persistent_config(self) -> None:
        """从 app_config 加载持久化配置到 UI 控件。"""
        gui = self._gui
        try:
            mem_enabled = gui.config.get("simulation.mem_limit_enabled", False)
            mem_value = gui.config.get("simulation.mem_limit_gb", 8.0)
            gui.cfg_mem_limit.setChecked(mem_enabled)
            max_mem = float(gui.sys_memory_gb)
            mem_value = max(0.5, min(mem_value, max_mem))
            gui.cfg_mem_value.setValue(mem_value)
            gui.cfg_mem_value.setEnabled(mem_enabled)

            gpu_enabled = gui.config.get("simulation.use_gpu", False)
            if gui.sys_gpu_info["available"]:
                gui.cfg_gpu.setChecked(gpu_enabled)
                gpu_id = gui.config.get("simulation.gpu_id", 0)
                if gpu_id < gui.cfg_gpu_id.count():
                    gui.cfg_gpu_id.setCurrentIndex(gpu_id)
            else:
                gui.cfg_gpu.setChecked(False)
                gui.cfg_gpu.setEnabled(False)
                gui.cfg_gpu_id.setEnabled(False)

            nt = gui.config.get("simulation.nt", 6)
            gui.cfg_nt.setValue(nt)

            work_dir = gui.config.get("system.work_dir", "")
            if work_dir and os.path.isdir(work_dir):
                gui.path_edit.setText(work_dir)

            gui.add_log(tr("cfg_persistent_loaded"), "info")
        except Exception as e:
            gui.add_log(tr("cfg_persistent_load_failed").format(err=e), "warning")

    def save_persistent_config(self) -> None:
        """保存 UI 控件当前值到 app_config。"""
        gui = self._gui
        try:
            gui.config.set("simulation.mem_limit_enabled", gui.cfg_mem_limit.isChecked(), auto_save=False)
            gui.config.set("simulation.mem_limit_gb", gui.cfg_mem_value.value(), auto_save=False)
            gui.config.set("simulation.use_gpu", gui.cfg_gpu.isChecked(), auto_save=False)
            gui.config.set("simulation.gpu_id", gui.cfg_gpu_id.currentIndex(), auto_save=False)
            gui.config.set("simulation.nt", gui.cfg_nt.value(), auto_save=False)
            gui.config.set("system.work_dir", gui.path_edit.text().strip(), auto_save=False)
            if hasattr(gui, "_save_splitter_sizes"):
                gui._save_splitter_sizes()
            gui.config._save()
        except Exception:
            pass

    def open_monitor(self) -> None:
        gui = self._gui
        wd = gui._get_work_dir()
        dlg = SimulationMonitorDialog(gui, wd, gui.gmx_path)
        exec_dialog(dlg)

    def open_mdp_editor(self, mdp_type: str = "md") -> None:
        gui = self._gui
        wd = gui._get_work_dir()
        default_content = ""
        template_map = {
            "em": "EM-1 (最速下降法)",
            "nvt": "NPT-1 (初始平衡)",
            "npt": "NPT-1 (初始平衡)",
            "md": "MD (生产模拟, 10ns)",
            "ions": "EM-1 (最速下降法)",
            "sa": "SA溶剂蒸发 (10ps/轮)",
            "annealing": "退火 (温度循环)",
        }
        if mdp_type and mdp_type in template_map:
            template_name = template_map[mdp_type]
            template_dict = MdpEditorDialog.MDP_TEMPLATES.get(template_name, {})
            if template_dict:
                lines = [f"{key} = {value}" for key, value in template_dict.items()]
                default_content = "\n".join(lines)

        dlg = MdpEditorDialog(gui, default_content)
        if wd:
            dlg.set_default_dir(wd)
        if exec_dialog(dlg) == QDialog.Accepted:
            dlg.get_mdp_content()
            gui.add_log(tr("cfg_mdp_confirmed"), "success")

    def save_config(self) -> None:
        gui = self._gui
        try:
            wd = gui._get_work_dir() or os.getcwd()
            filepath, _ = QFileDialog.getSaveFileName(
                gui, tr("cfg_dlg_save_title"), wd,
                tr("cfg_dlg_filter"),
            )
            if not filepath:
                return

            config = {
                "version": "1.0",
                "global": {
                    "gmx_path": gui.gmx_path,
                    "work_dir": gui.path_edit.text().strip(),
                    "num_threads": gui.cfg_nt.value(),
                    "gpu_enabled": gui.cfg_gpu.isChecked(),
                    "gpu_id": gui.cfg_gpu_id.currentIndex(),
                    "gpu_auto": gui.cfg_gpu_auto.isChecked(),
                    "box_type": gui.md_box_type.currentText(),
                    "size_mode": gui.md_box_size_mode.currentData() or gui.md_box_size_mode.currentText(),
                    "box_size": gui.md_box_size.value(),
                    "box_a": gui.md_box_a.value(),
                    "box_x": gui.md_box_x.value(),
                    "box_y": gui.md_box_y.value(),
                    "box_z": gui.md_box_z.value(),
                    "angle_alpha": gui.md_angle_alpha.value(),
                    "angle_beta": gui.md_angle_beta.value(),
                    "angle_gamma": gui.md_angle_gamma.value(),
                    "ff": gui.md_ff.currentText(),
                    "water": gui.md_water.currentText(),
                    "ion_conc": gui.md_ion_conc.value(),
                    "temp": gui.md_temp.value(),
                    "pressure": gui.md_pressure.value(),
                    "dt": gui.md_dt.value(),
                    "nsteps": gui.md_nsteps.value(),
                    "engine": gui.md_engine.currentText(),
                    "md_nt": gui.md_nt.value(),
                    "maxwarn": gui.md_maxwarn.value() if hasattr(gui, "md_maxwarn") else 0,
                    "pdb": gui.md_pdb.text().strip(),
                    "use_existing_top": gui.use_existing_top.isChecked(),
                    "mem_limit_enabled": gui.cfg_mem_limit.isChecked(),
                    "mem_limit_gb": gui.cfg_mem_value.value(),
                    "se_gro": gui.se_gro_edit.text().strip(),
                    "se_top": gui.se_top_edit.text().strip(),
                    "skip_editconf": gui.skip_editconf.isChecked(),
                    "skip_solvate": gui.skip_solvate.isChecked(),
                    "skip_genion": gui.skip_genion.isChecked(),
                },
                "part1_steps": {},
                "script_type": (
                    gui.script_type.currentData() or gui.script_type.currentText()
                    if hasattr(gui, "script_type")
                    else "PowerShell (.ps1)"
                ),
                "mmpbsa": gui.mmpbsa_tab.get_config() if hasattr(gui, "mmpbsa_tab") else {},
                "language": i18n_get_language(),
            }

            for step_key, step_info in gui.md_step_btns.items():
                step_data = {
                    "labels": step_info["labels"],
                    "values": [edit.text().strip() for edit in step_info["edits"]],
                }
                if "box_type_combo" in step_info:
                    step_data["box_type"] = step_info["box_type_combo"].currentText()
                if "size_mode_combo" in step_info:
                    step_data["size_mode"] = step_info["size_mode_combo"].currentData() or step_info["size_mode_combo"].currentText()
                if "box_size_spin" in step_info:
                    step_data["box_size"] = step_info["box_size_spin"].value()
                if "box_a_spin" in step_info:
                    step_data["box_a"] = step_info["box_a_spin"].value()
                if "box_x_spin" in step_info:
                    step_data["box_x"] = step_info["box_x_spin"].value()
                if "box_y_spin" in step_info:
                    step_data["box_y"] = step_info["box_y_spin"].value()
                if "box_z_spin" in step_info:
                    step_data["box_z"] = step_info["box_z_spin"].value()
                if "angle_alpha_spin" in step_info:
                    step_data["angle_alpha"] = step_info["angle_alpha_spin"].value()
                if "angle_beta_spin" in step_info:
                    step_data["angle_beta"] = step_info["angle_beta_spin"].value()
                if "angle_gamma_spin" in step_info:
                    step_data["angle_gamma"] = step_info["angle_gamma_spin"].value()
                if "center_check" in step_info:
                    step_data["center_check"] = step_info["center_check"].isChecked()
                if "princ_check" in step_info:
                    step_data["princ_check"] = step_info["princ_check"].isChecked()
                if "custom_out_check" in step_info and step_info["custom_out_check"] is not None:
                    step_data["custom_out_check"] = step_info["custom_out_check"].isChecked()
                if "custom_out_edit" in step_info and step_info["custom_out_edit"]:
                    step_data["custom_out_edit"] = step_info["custom_out_edit"].text().strip()
                if "restart_check" in step_info and step_info["restart_check"] is not None:
                    step_data["restart_check"] = step_info["restart_check"].isChecked()
                config["part1_steps"][step_key] = step_data

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            gui.add_log(tr("cfg_saved_log").format(path=filepath), "success")
        except Exception as e:
            msg = tr("cfg_save_failed_log").format(err=str(e))
            gui.add_log(msg, "error")
            QMessageBox.critical(gui, tr("cfg_err_title"), msg)

    def load_config(self) -> None:
        gui = self._gui
        try:
            wd = gui._get_work_dir() or os.getcwd()
            filepath, _ = QFileDialog.getOpenFileName(
                gui, tr("cfg_dlg_load_title"), wd,
                tr("cfg_dlg_filter"),
            )
            if not filepath:
                return

            with open(filepath, "r", encoding="utf-8") as f:
                config = json.load(f)

            if config.get("version") != "1.0":
                QMessageBox.warning(gui, tr("cfg_warn_title"), tr("cfg_version_incompatible"))
                return

            global_config = config.get("global", {})

            loaded_work_dir = global_config.get("work_dir", "")
            gui.path_edit.setText(loaded_work_dir)
            loaded_gmx = global_config.get("gmx_path", "")
            if loaded_gmx:
                ok_gmx, reason_gmx = validate_gmx_executable_path(loaded_gmx, loaded_work_dir)
                if ok_gmx:
                    gui.gmx_path = loaded_gmx
                else:
                    gui.add_log(tr("cfg_gmx_blocked_log").format(reason=reason_gmx), "warning")

            gui.cfg_nt.setValue(global_config.get("num_threads", gui.cfg_nt.value()))
            if gui.sys_gpu_info["available"]:
                gui.cfg_gpu.setChecked(global_config.get("gpu_enabled", False))
                gui.cfg_gpu_id.setCurrentIndex(global_config.get("gpu_id", 0))
                gui.cfg_gpu_auto.setChecked(global_config.get("gpu_auto", True))
            else:
                gui.cfg_gpu.setChecked(False)
                gui.cfg_gpu.setEnabled(False)
                gui.cfg_gpu_id.setEnabled(False)

            _select_box_type_combo(gui.md_box_type, global_config.get("box_type", "cubic"))
            _select_size_mode_combo(gui.md_box_size_mode, global_config.get("size_mode", "margin"))
            gui.md_box_size.setValue(global_config.get("box_size", 1.0))
            gui.md_box_a.setValue(global_config.get("box_a", 5.0))
            gui.md_box_x.setValue(global_config.get("box_x", 1.0))
            gui.md_box_y.setValue(global_config.get("box_y", 1.5))
            gui.md_box_z.setValue(global_config.get("box_z", 2.0))
            gui.md_angle_alpha.setValue(global_config.get("angle_alpha", 90.0))
            gui.md_angle_beta.setValue(global_config.get("angle_beta", 90.0))
            gui.md_angle_gamma.setValue(global_config.get("angle_gamma", 90.0))

            gui.md_ff.setCurrentText(global_config.get("ff", "amber99sb-ildn"))
            gui.md_water.setCurrentText(global_config.get("water", "tip3p"))
            gui.md_ion_conc.setValue(global_config.get("ion_conc", 0.15))
            gui.md_temp.setValue(global_config.get("temp", 300.0))
            gui.md_pressure.setValue(global_config.get("pressure", 1.0))
            gui.md_dt.setValue(global_config.get("dt", 0.002))
            gui.md_nsteps.setValue(global_config.get("nsteps", 50000000))
            gui.md_engine.setCurrentText(global_config.get("engine", "auto"))
            gui.md_nt.setValue(global_config.get("md_nt", gui.md_nt.value()))
            if hasattr(gui, "md_maxwarn"):
                gui.md_maxwarn.setValue(int(global_config.get("maxwarn", 0)))
            gui.md_pdb.setText(global_config.get("pdb", ""))

            gui.use_existing_top.setChecked(global_config.get("use_existing_top", False))
            gui.cfg_mem_limit.setChecked(global_config.get("mem_limit_enabled", False))
            gui.cfg_mem_value.setEnabled(gui.cfg_mem_limit.isChecked())
            mem_val = global_config.get("mem_limit_gb", 8.0)
            mem_val = max(0.5, min(mem_val, float(gui.sys_memory_gb)))
            gui.cfg_mem_value.setValue(mem_val)
            gui.se_gro_edit.setText(global_config.get("se_gro", "input.gro"))
            gui.se_top_edit.setText(global_config.get("se_top", "topol.top"))
            gui.skip_editconf.setChecked(global_config.get("skip_editconf", False))
            gui.skip_solvate.setChecked(global_config.get("skip_solvate", False))
            gui.skip_genion.setChecked(global_config.get("skip_genion", False))

            gui._on_box_type_changed(gui.md_box_type.currentText())
            gui._on_use_existing_toggled(gui.use_existing_top.isChecked())
            gui._update_skip_steps_visibility()

            part1_steps = config.get("part1_steps", {})
            for step_key, step_data in part1_steps.items():
                if step_key in gui.md_step_btns:
                    step_info = gui.md_step_btns[step_key]
                    values = step_data.get("values", [])
                    for i, edit in enumerate(step_info["edits"]):
                        if i < len(values):
                            edit.setText(values[i])
                    if "box_type_combo" in step_info and "box_type" in step_data:
                        _select_box_type_combo(step_info["box_type_combo"], step_data["box_type"])
                    if "size_mode_combo" in step_info and "size_mode" in step_data:
                        _select_size_mode_combo(step_info["size_mode_combo"], step_data["size_mode"])
                    if "box_size_spin" in step_info and "box_size" in step_data:
                        step_info["box_size_spin"].setValue(step_data["box_size"])
                    if "box_a_spin" in step_info and "box_a" in step_data:
                        step_info["box_a_spin"].setValue(step_data["box_a"])
                    if "box_x_spin" in step_info and "box_x" in step_data:
                        step_info["box_x_spin"].setValue(step_data["box_x"])
                    if "box_y_spin" in step_info and "box_y" in step_data:
                        step_info["box_y_spin"].setValue(step_data["box_y"])
                    if "box_z_spin" in step_info and "box_z" in step_data:
                        step_info["box_z_spin"].setValue(step_data["box_z"])
                    if "angle_alpha_spin" in step_info and "angle_alpha" in step_data:
                        step_info["angle_alpha_spin"].setValue(step_data["angle_alpha"])
                    if "angle_beta_spin" in step_info and "angle_beta" in step_data:
                        step_info["angle_beta_spin"].setValue(step_data["angle_beta"])
                    if "angle_gamma_spin" in step_info and "angle_gamma" in step_data:
                        step_info["angle_gamma_spin"].setValue(step_data["angle_gamma"])
                    if "center_check" in step_info and "center_check" in step_data:
                        step_info["center_check"].setChecked(step_data["center_check"])
                    if "princ_check" in step_info and "princ_check" in step_data:
                        step_info["princ_check"].setChecked(step_data["princ_check"])
                    if (
                        "custom_out_check" in step_info
                        and step_info["custom_out_check"] is not None
                        and "custom_out_check" in step_data
                    ):
                        step_info["custom_out_check"].setChecked(step_data["custom_out_check"])
                    if "custom_out_edit" in step_info and step_info["custom_out_edit"] and "custom_out_edit" in step_data:
                        step_info["custom_out_edit"].setText(step_data["custom_out_edit"])
                    if (
                        "restart_check" in step_info
                        and step_info["restart_check"] is not None
                        and "restart_check" in step_data
                    ):
                        step_info["restart_check"].setChecked(step_data["restart_check"])

            if hasattr(gui, "script_type") and "script_type" in config:
                val = str(config["script_type"])
                idx = gui.script_type.findData(val)
                if idx < 0:
                    idx = gui.script_type.findText(val)
                if idx >= 0:
                    gui.script_type.setCurrentIndex(idx)

            if hasattr(gui, "mmpbsa_tab") and "mmpbsa" in config:
                gui.mmpbsa_tab.set_config(config["mmpbsa"])

            if "language" in config:
                gui.set_language(config["language"])

            gui.add_log(tr("cfg_loaded_log").format(path=filepath), "success")
        except Exception as e:
            msg = tr("cfg_load_failed_log").format(err=str(e))
            gui.add_log(msg, "error")
            QMessageBox.critical(gui, tr("cfg_err_title"), msg)
