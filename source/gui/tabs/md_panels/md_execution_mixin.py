# -*- coding: utf-8 -*-
"""MD step execution, -maxwarn audit guard, MDP template generation, and i18n mixin for MdTab."""

import os
from typing import Optional, List

from gui.qt_compat import Qt
from gui.qt_compat import (
    QInputDialog
)

from simulation.mdp_builder import (
    build_simple_mdp, build_full_mdp
)
from simulation.md_runner import (
    build_md_step_command, build_full_md_pipeline
)
from simulation.validation import extract_grompp_warnings, record_maxwarn_override_manifest
from gui.i18n import tr



class MdExecutionMixin:
    def _collect_recent_grompp_warnings(self, wd: str) -> List[str]:
        warnings_list: List[str] = []
        try:
            from_worker = self._get_last_grompp_warnings() or []
            warnings_list.extend(from_worker)
        except Exception:
            pass
        if not warnings_list and wd and os.path.isdir(wd):
            try:
                import glob
                logs = sorted(glob.glob(os.path.join(wd, "*.log")), key=os.path.getmtime, reverse=True)
                for lp in logs[:3]:
                    with open(lp, "r", encoding="utf-8", errors="replace") as f:
                        extracted = extract_grompp_warnings(f.read())
                    if extracted:
                        warnings_list.extend(extracted)
                        break
            except Exception:
                pass
        return warnings_list

    def _confirm_maxwarn_override(self, wd: str, step_name: str, command_hint: str = "") -> Optional[int]:
        mw = self.md_maxwarn.value()
        if mw <= 0:
            return 0

        warnings_list = self._collect_recent_grompp_warnings(wd)
        preset_reason = getattr(self, "_maxwarn_override_reason", None)
        is_headless = (os.environ.get("QT_QPA_PLATFORM") == "offscreen") or self.testAttribute(Qt.WA_DontShowOnScreen)

        if is_headless and preset_reason is not None:
            reason = str(preset_reason).strip()
            ok = bool(reason)
        else:
            if warnings_list:
                warn_preview = "\n\n".join(warnings_list[:5])
                if len(warnings_list) > 5:
                    warn_preview += f"\n\n... (共检测到 {len(warnings_list)} 条警告)"
            else:
                warn_preview = (
                    "尚未捕获到上一次 grompp 警告原文（将允许最多 "
                    f"{mw} 条非致命编译警告）。建议先以 -maxwarn 0 运行排查警告原因。"
                )
            prompt_msg = (
                f"步骤 [{step_name}] 请求放行 grompp 警告 (-maxwarn {mw})。\n\n"
                f"警告原文：\n{warn_preview}\n\n"
                "请输入放行理由（将写入工作目录 simulation_manifest.json 模拟清单）："
            )
            reason, ok = QInputDialog.getText(self, "科研安全确认：grompp 告警放行", prompt_msg)
            reason = (reason or "").strip()

        if not ok or not reason:
            self.log_requested.emit(
                f"[科研安全拦截] 未提供有效的 -maxwarn={mw} 放行理由，已取消执行 {step_name}。",
                "error",
            )
            return None

        manifest_path = record_maxwarn_override_manifest(
            work_dir=wd,
            step_name=step_name,
            maxwarn=mw,
            reason=reason,
            warnings_list=warnings_list,
            command=command_hint,
        )
        self.log_requested.emit(
            f"[科研安全审计] 已确认放行 -maxwarn={mw}，理由已记录至 {os.path.basename(manifest_path)}",
            "warning",
        )
        return mw

    def run_md_step(self, step_key: str):
        try:
            wd = self._get_work_dir()
            if not wd:
                self.log_requested.emit("错误: 工作目录未设置", "error")
                return

            gmx = self._get_gmx_path()
            if not gmx or not os.path.isfile(gmx):
                self.log_requested.emit(f"错误: GROMACS可执行文件不存在 - {gmx}", "error")
                return

            if step_key not in self.md_step_btns:
                self.log_requested.emit(f"错误: 步骤不存在 - {step_key}", "error")
                return

            mw = 0
            if step_key in ("Step 4", "Step 5", "Step 7", "Step 9", "Step 11"):
                mw = self._confirm_maxwarn_override(wd, step_key)
                if mw is None:
                    return

            info = self.md_step_btns[step_key]
            edits = info["edits"]

            mdrun_widgets = {}
            box_widgets = {}
            custom_check = info.get("custom_out_check")
            custom_edit = info.get("custom_out_edit")
            restart_check = info.get("restart_check")
            if custom_check is not None:
                mdrun_widgets = {
                    "custom_out_checked": custom_check.isChecked(),
                    "custom_out": custom_edit.text().strip() if custom_edit else "",
                    "restart_checked": restart_check.isChecked() if restart_check else False,
                }
            if "box_type_combo" in info:
                box_widgets = {
                    "box_type": info["box_type_combo"].currentText(),
                    "size_mode": info["size_mode_combo"].currentText(),
                    "center": info["center_check"].isChecked(),
                    "princ": info["princ_check"].isChecked(),
                    "box_x": info["box_x_spin"].value(),
                    "box_y": info["box_y_spin"].value(),
                    "box_z": info["box_z_spin"].value(),
                    "box_a": info["box_a_spin"].value(),
                    "angle_alpha": info["angle_alpha_spin"].value(),
                    "angle_beta": info["angle_beta_spin"].value(),
                    "angle_gamma": info["angle_gamma_spin"].value(),
                    "box_size": info["box_size_spin"].value(),
                }

            state = {
                "ff": self.md_ff.currentText(),
                "water": self.md_water.currentText(),
                "ion_conc": self.md_ion_conc.value(),
                "pdb": self.md_pdb.text().strip() or "protein.pdb",
                "use_existing_top": self.use_existing_top.isChecked(),
                "se_gro": self.se_gro_edit.text().strip(),
                "se_top": self.se_top_edit.text().strip(),
                "edits": [e.text().strip() for e in edits],
                "box_widgets": box_widgets,
                "mdrun_widgets": mdrun_widgets,
                "mdrun_extra": self._get_mdrun_extra(is_em=(step_key == "Step 6")),
                "wd": wd,
                "maxwarn": mw,
            }

            result = build_md_step_command(step_key, gmx, state)
            kind = result[0]

            if kind == "unknown":
                self.log_requested.emit(f"未知步骤: {step_key}", "error")
                return

            if kind == "skip":
                struct_file, top = result[1], result[2]
                struct_path = os.path.join(wd, struct_file)
                top_path = os.path.join(wd, top)
                if not os.path.isfile(struct_path):
                    self.log_requested.emit(f"错误: 结构文件不存在 - {struct_path}", "error")
                    return
                if not os.path.isfile(top_path):
                    self.log_requested.emit(f"错误: TOP文件不存在 - {top_path}", "error")
                    return
                self.log_requested.emit(f"使用已有拓扑: STRUCT={struct_file}, TOP={top}", "info")
                self.log_requested.emit("已跳过pdb2gmx，直接使用现有文件", "success")
                return

            if kind == "multi":
                cmds, step_name = result[1], result[2]
                self.run_requested.emit(cmds, wd, step_name)
                return

            cmd = result[1]
            step_name = result[2]
            if len(result) > 3:
                dup_warning = result[3]
                restart_msg = result[4]
                deffnm = result[5]
                if dup_warning:
                    self.log_requested.emit(f"警告: {dup_warning}", "warning")
                if restart_msg == "found":
                    self.log_requested.emit(f"检测到检查点文件，将断点续跑: {deffnm}.cpt", "info")
                elif restart_msg == "not_found":
                    self.log_requested.emit(f"警告: 未找到检查点文件 {deffnm}.cpt，将从头开始", "warning")

            self.run_requested.emit([cmd], wd, step_name)
        except Exception as e:
            self.log_requested.emit(f"运行步骤 {step_key} 时发生错误: {str(e)}", "error")

    def run_all_md(self):
        try:
            wd = self._get_work_dir()
            if not wd:
                self.log_requested.emit("错误: 工作目录未设置", "error")
                return

            gmx = self._get_gmx_path()
            if not gmx or not os.path.isfile(gmx):
                self.log_requested.emit(f"错误: GROMACS可执行文件不存在 - {gmx}", "error")
                return

            use_existing = self.use_existing_top.isChecked()
            if use_existing:
                first_struct = self.se_gro_edit.text().strip() or "input.gro"
                top = self.se_top_edit.text().strip() or "topol.top"
                struct_path = os.path.join(wd, first_struct)
                top_path = os.path.join(wd, top)
                if not os.path.isfile(struct_path):
                    self.log_requested.emit(f"错误: 结构文件不存在 - {struct_path}", "error")
                    return
                if not os.path.isfile(top_path):
                    self.log_requested.emit(f"错误: TOP文件不存在 - {top_path}", "error")
                    return
                self.log_requested.emit(f"使用已有拓扑: STRUCT={first_struct}, TOP={top}", "info")

            mw = self._confirm_maxwarn_override(wd, "完整MD流程")
            if mw is None:
                return

            state = {
                "ff": self.md_ff.currentText(),
                "water": self.md_water.currentText(),
                "ion_conc": self.md_ion_conc.value(),
                "pdb": self.md_pdb.text().strip() or "protein.pdb",
                "use_existing_top": use_existing,
                "se_gro": self.se_gro_edit.text().strip(),
                "se_top": self.se_top_edit.text().strip(),
                "skip_editconf": self.skip_editconf.isChecked(),
                "skip_solvate": self.skip_solvate.isChecked(),
                "skip_genion": self.skip_genion.isChecked(),
                "box_params": self._get_box_params(),
                "extra_mdrun": self._get_mdrun_extra(False),
                "extra_em": self._get_mdrun_extra(True),
                "maxwarn": mw,
            }
            commands = build_full_md_pipeline(gmx, state)
            self.run_requested.emit(commands, wd, "完整MD流程")
        except Exception as e:
            self.log_requested.emit(f"运行完整MD流程时发生错误: {str(e)}", "error")

    def _get_full_mdp_template(self, mdp_type: str) -> str:
        dt = self.md_dt.value()
        nsteps = self.md_nsteps.value()
        temp = self.md_temp.value()
        press = self.md_pressure.value()
        return build_full_mdp(mdp_type, dt=dt, nsteps=nsteps, temp=temp, press=press)

    def generate_mdp_template(self, mdp_type: str):
        wd = self._get_work_dir()
        if not wd:
            return

        dt = self.md_dt.value()
        nsteps = self.md_nsteps.value()
        temp = self.md_temp.value()
        press = self.md_pressure.value()

        content = build_simple_mdp(mdp_type, dt=dt, nsteps=nsteps, temp=temp, press=press)
        fname = f"{mdp_type}.mdp"
        fpath = os.path.join(wd, fname)
        try:
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(content)
            self.log_requested.emit(f"已生成 MDP 模板: {fpath}", "success")
        except Exception as e:
            self.log_requested.emit(f"生成 MDP 模板失败: {e}", "error")

    def set_running_state(self, running: bool):
        for widgets in self.md_step_btns.values():
            widgets["run_btn"].setEnabled(not running)
        if hasattr(self, "se_run_btn"):
            self.se_run_btn.setEnabled(not running)
        if hasattr(self, "evap_run_btn"):
            self.evap_run_btn.setEnabled(not running)
        if hasattr(self, "anneal_run_btn"):
            self.anneal_run_btn.setEnabled(not running)
        if hasattr(self, "load_demo02_btn"):
            # 运行中禁止一键载入 Demo 02，避免覆盖正在使用的 SA 蒸发字段
            self.load_demo02_btn.setEnabled(not running)


    def retranslate_ui(self, lang: str):
        self.common_group.setTitle(tr("md_global_group", lang=lang))
        self.prep_phase.setTitle(tr("md_phase_prep", lang=lang))
        self.em_phase.setTitle(tr("md_phase_em", lang=lang))
        self.equil_phase.setTitle(tr("md_phase_equil", lang=lang))
        self.prod_phase.setTitle(tr("md_phase_prod", lang=lang))
        self.evap_phase.setTitle(tr("md_phase_evap", lang=lang))
        self.anneal_phase.setTitle(tr("md_phase_anneal", lang=lang))

        self.lbl_ff.setText(tr("md_ff", lang=lang))
        self.lbl_water.setText(tr("md_water", lang=lang))
        self.lbl_box_type.setText(tr("md_box_type", lang=lang))
        self.lbl_box_mode.setText(tr("md_box_mode", lang=lang))
        self.lbl_ion.setText(tr("md_ion_conc", lang=lang))
        self.lbl_temp.setText(tr("md_temp", lang=lang))
        self.lbl_press.setText(tr("md_press", lang=lang))
        self.lbl_dt.setText(tr("md_dt", lang=lang))
        self.lbl_nsteps.setText(tr("md_nsteps", lang=lang))
        self.lbl_engine.setText(tr("md_engine", lang=lang))
        self.lbl_nt.setText(tr("md_nt", lang=lang))
        self.lbl_maxwarn.setText(tr("md_maxwarn", lang=lang))
        self.lbl_pdb.setText(tr("md_pdb", lang=lang))
        self.lbl_box_size.setText(tr("md_box_dist", lang=lang))

        self.md_princ.setText(tr("md_princ", lang=lang))
        self.use_existing_top.setText(tr("md_use_existing", lang=lang))
        self.skip_solvate.setText(tr("md_skip_solvate", lang=lang))
        self.skip_genion.setText(tr("md_skip_genion", lang=lang))
        self.skip_editconf.setText(tr("md_skip_editconf", lang=lang))

        self.md_box_size_mode.setItemText(0, tr("md_box_opt_margin", lang=lang))
        self.md_box_size_mode.setItemText(1, tr("md_box_opt_dims", lang=lang))
        self.evap_mode.setItemText(0, tr("md_evap_mode_batch", lang=lang))
        self.evap_mode.setItemText(1, tr("md_evap_mode_all", lang=lang))

        self.evap_run_btn.setText(tr("md_evap_start", lang=lang))
        self.anneal_run_btn.setText(tr("md_anneal_start", lang=lang))
        for widgets in self.md_step_btns.values():
            widgets["run_btn"].setText(tr("run_step", lang=lang))
