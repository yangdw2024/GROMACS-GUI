# -*- coding: utf-8 -*-
"""Stage 5 Solvent-Evaporation (SA) and Stage 6 Temperature-Annealing mixin for MdTab."""

import os
import sys

from gui.qt_compat import Qt
from gui.qt_compat import (
    QTableWidgetItem
)

from simulation.engine_adapter import (
    ENGINE_DYNAMOL,
    MdEngineAdapter,
    validate_dynamol_executable_path,
)
from simulation.mdp_builder import (
    build_annealing_mdp
)
from simulation.md_runner import (
    build_annealing_commands,
    build_evap_loop_commands, detect_existing_loops, check_evap_permissions, resolve_path,
    write_delete_script, setup_evap_work_files
)
from gui.embedded_scripts import DELETE_SOLVENT_SCRIPT, DELETE_ADDITIVE_SCRIPT



class MdSaAnnealMixin:
    def _on_evap_mode_changed(self):
        is_batch = self.evap_mode.currentIndex() == 0
        self.evap_label_delete.setVisible(is_batch)
        self.evap_delete_num.setVisible(is_batch)
        self.evap_label_loops.setVisible(is_batch)
        self.evap_loops.setVisible(is_batch)
        self.evap_restart_check.setVisible(is_batch)
        self.evap_start_loop_label.setVisible(is_batch and self.evap_restart_check.isChecked())
        self.evap_start_loop.setVisible(is_batch and self.evap_restart_check.isChecked())

    def _on_evap_restart_changed(self, state):
        is_checked = state == Qt.Checked
        self.evap_start_loop_label.setVisible(is_checked)
        self.evap_start_loop.setVisible(is_checked)
        if is_checked:
            self.evap_start_loop_label.show()
            self.evap_start_loop.show()

    def run_evap_step(self):
        try:
            wd = self._get_work_dir()
            if not wd:
                self.log_requested.emit("错误: 工作目录未设置", "error")
                return

            engine_backend = (self._get_engine_backend() or "gromacs").strip().lower()
            if engine_backend == ENGINE_DYNAMOL:
                input_gro = self.evap_gro_edit.text().strip()
                top_file = self.evap_top_edit.text().strip()
                mdp_file = self.evap_mdp_edit.text().strip()
                resname = self.evap_resname.text().strip()
                prefix = self.evap_prefix.text().strip() or "evap_film"
                if not all((input_gro, top_file, mdp_file, resname)):
                    self.log_requested.emit("错误: DynaMol 原位蒸发模式需填写 GRO / TOP / MDP 与溶剂残基名", "error")
                    return
                for label, p in [("输入GRO", input_gro), ("拓扑TOP", top_file), ("MDP", mdp_file)]:
                    if not os.path.isfile(resolve_path(wd, p)):
                        self.log_requested.emit(f"错误: {label}文件不存在 - {p}", "error")
                        return
                dynamol_exe = self._get_dynamol_path()
                ok_bin, reason = validate_dynamol_executable_path(dynamol_exe, work_dir=wd)
                if not ok_bin:
                    self.log_requested.emit(f"错误: {reason}（请配置 DYNAMOL_BIN 或切换回 GROMACS 引擎）", "error")
                    return
                mode_val = str(self.evap_source.currentData() or "z_top")
                del_num = self.evap_delete_num.value()
                loops = self.evap_loops.value()
                use_gpu = bool((self._get_sys_gpu_info() or {}).get("available", False))
                bundle_path = MdEngineAdapter.build_run_bundle_manifest(
                    work_dir=wd,
                    gro_file=input_gro,
                    top_file=top_file,
                    mdp_file=mdp_file,
                    engine=ENGINE_DYNAMOL,
                    stage="solvent_evaporation",
                    extra_meta={"resname": resname, "delete_per_loop": del_num, "total_loops": loops, "mode": mode_val},
                )
                cmd = MdEngineAdapter.build_dynamol_evap_command(
                    dynamol_exe=dynamol_exe,
                    gro_file=input_gro,
                    top_file=top_file,
                    mdp_file=mdp_file,
                    resname=resname,
                    delete_per_loop=del_num,
                    total_loops=loops,
                    mode=mode_val,
                    output_prefix=prefix,
                    use_gpu=use_gpu,
                )
                self.log_requested.emit(f"[DynaMol 原位蒸发] 已生成 {bundle_path.name}，单次 GPU 驻留蒸发启动", "info")
                self.run_requested.emit([cmd], wd, "DynaMol 原位溶剂蒸发")
                return

            gmx = self._get_gmx_path()
            if not gmx or not os.path.isfile(gmx):
                self.log_requested.emit(f"错误: GROMACS可执行文件不存在 - {gmx}", "error")
                return

            python_exe = sys.executable
            if getattr(sys, 'frozen', False):
                import shutil
                python_exe = shutil.which('python') or shutil.which('python3')
                if not python_exe:
                    self.log_requested.emit("错误: 无法找到Python解释器，请确保Python已添加到系统PATH", "error")
                    return
            if not python_exe or not os.path.isfile(python_exe):
                self.log_requested.emit(f"错误: 找不到Python解释器 - {python_exe}", "error")
                return

            mode_idx = self.evap_mode.currentIndex()
            input_gro = self.evap_gro_edit.text().strip()
            top_file = self.evap_top_edit.text().strip()
            mdp_file = self.evap_mdp_edit.text().strip()
            resname = self.evap_resname.text().strip()
            atoms_per_mol = self.evap_atoms_per_mol.value()
            prefix = self.evap_prefix.text().strip() or "evap"

            restart_check = self.evap_restart_check.isChecked()
            start_loop = self.evap_start_loop.value()

            if not restart_check:
                start_loop, max_existing = detect_existing_loops(wd, prefix)
                if max_existing is not None:
                    self.log_requested.emit(f"自动检测到已存在第{max_existing}轮，将从第{start_loop}轮开始", "info")

            ok, err_type = check_evap_permissions(wd)
            if not ok:
                if err_type == "not_exists":
                    self.log_requested.emit(f"错误: 工作目录不存在 - {wd}", "error")
                elif err_type == "permission_denied":
                    self.log_requested.emit(f"错误: 工作目录没有写入权限 - {wd}", "error")
                    self.log_requested.emit("建议: 1) 以管理员身份运行程序 2) 更换工作目录为用户文件夹 3) 检查目标目录权限设置", "warning")
                return

            if not input_gro:
                self.log_requested.emit("错误: 请指定输入GRO文件", "error")
                return
            if not top_file:
                self.log_requested.emit("错误: 请指定拓扑TOP文件", "error")
                return
            if not mdp_file:
                self.log_requested.emit("错误: 请指定MDP文件", "error")
                return
            if not resname:
                self.log_requested.emit("错误: 请指定残基名", "error")
                return

            for label, p in [("输入GRO", input_gro), ("拓扑TOP", top_file), ("MDP", mdp_file)]:
                if not os.path.isfile(resolve_path(wd, p)):
                    self.log_requested.emit(f"错误: {label}文件不存在 - {p}", "error")
                    return

            mw = self._confirm_maxwarn_override(wd, "溶剂/添加剂蒸发")
            if mw is None:
                return

            delete_script = write_delete_script(wd, mode_idx, DELETE_SOLVENT_SCRIPT, DELETE_ADDITIVE_SCRIPT)
            self.log_requested.emit(f"已写出脚本: {os.path.join(wd, delete_script)}", "info")

            file_info = setup_evap_work_files(wd, input_gro, top_file, prefix, start_loop, mode_idx)
            if "error" in file_info:
                err = file_info["error"]
                if err.startswith("missing_prev_gro:"):
                    prev_gro = err.split(":", 1)[1]
                    self.log_requested.emit(f"错误: 断点续跑失败，未找到上一轮的GRO文件 - {prev_gro}", "error")
                elif err == "missing_prev_top":
                    self.log_requested.emit("错误: 断点续跑失败，未找到可用拓扑文件", "error")
                    self.log_requested.emit("已查找: " + ", ".join(file_info["possible_tops"]), "error")
                return

            original_gro = file_info["original_gro"]
            original_top = file_info["original_top"]
            work_gro = file_info["work_gro"]
            work_top = file_info["work_top"]
            current_gro = file_info["current_gro"]
            current_top = file_info["current_top"]

            if mode_idx == 0:
                if start_loop == 1:
                    self.log_requested.emit(f"已备份原始文件: {original_gro}, {original_top}", "info")
                else:
                    self.log_requested.emit(f"断点续跑: 从第{start_loop}轮开始，使用 {prefix}_{start_loop - 1}.gro 和 {file_info['prev_top_basename']}", "info")
            else:
                self.log_requested.emit(f"已备份原始文件: {original_gro}, {original_top}", "info")

            all_cmds = []
            if mode_idx == 0:
                delete_num = self.evap_delete_num.value()
                loops = self.evap_loops.value()
                end_loop = start_loop + loops - 1

                self.log_requested.emit(f"开始蒸发溶剂: {resname}, 每轮删除{delete_num}个, 从第{start_loop}轮到第{end_loop}轮", "info")
                delete_from = self.evap_source.currentData() or ("bottom" if self.evap_source.currentIndex() == 0 else "top")

                for i in range(start_loop, end_loop + 1):
                    loop_cmds, restart_cpt = build_evap_loop_commands(
                        loop_idx=i, prefix=prefix, gmx=gmx, python_exe=python_exe,
                        delete_script=delete_script, resname=resname,
                        delete_num=delete_num, atoms_per_mol=atoms_per_mol,
                        delete_from=delete_from, mdp_file=mdp_file,
                        work_gro=work_gro, work_top=work_top,
                        current_gro=current_gro, current_top=current_top,
                        mdrun_extra=self._get_mdrun_extra(False), wd=wd,
                        restart_check=restart_check, start_loop=start_loop,
                        mode="solvent",
                        maxwarn=mw
                    )
                    if restart_cpt:
                        self.log_requested.emit(f"第{i}轮将从检查点文件续跑: {restart_cpt}", "info")
                    all_cmds.extend(loop_cmds)
            else:
                self.log_requested.emit(f"删除全部添加剂: {resname}", "info")
                self.log_requested.emit(f"文件命名: prefix={prefix}, deffnm={prefix}, current_gro={current_gro}, current_top={current_top}", "info")

                loop_cmds, _ = build_evap_loop_commands(
                    loop_idx=0, prefix=prefix, gmx=gmx, python_exe=python_exe,
                    delete_script=delete_script, resname=resname,
                    delete_num=0, atoms_per_mol=atoms_per_mol,
                    delete_from="", mdp_file=mdp_file,
                    work_gro=input_gro, work_top=top_file,
                    current_gro=current_gro, current_top=current_top,
                    mdrun_extra=self._get_mdrun_extra(False), wd=wd,
                    restart_check=False, start_loop=0,
                    mode="additive",
                    maxwarn=mw
                )
                all_cmds.extend(loop_cmds)
                self.log_requested.emit(f"一次性删除模式命令列表 ({len(all_cmds)} 个):", "info")
                for i, c in enumerate(all_cmds):
                    self.log_requested.emit(f"  [{i+1}] {' '.join(c)}", "info")

            step_name = "溶剂/添加剂蒸发"
            self.log_requested.emit(f"共 {len(all_cmds)} 个命令待执行", "info")
            self.run_requested.emit(all_cmds, wd, step_name)
        except Exception as e:
            self.log_requested.emit(f"运行蒸发步骤时发生错误: {str(e)}", "error")

    def _reset_anneal_curve(self):
        self.anneal_table.setRowCount(7)
        default_times = ["0", "100", "300", "500", "700", "900", "1000"]
        default_temps = ["300", "373", "373", "373", "373", "300", "300"]
        for i in range(7):
            self.anneal_table.setItem(i, 0, QTableWidgetItem(default_times[i]))
            self.anneal_table.setItem(i, 1, QTableWidgetItem(default_temps[i]))
        self.log_requested.emit("退火曲线已重置为默认值", "info")

    def run_anneal_step(self):
        try:
            wd = self._get_work_dir()
            if not wd:
                self.log_requested.emit("错误: 工作目录未设置", "error")
                return

            gmx = self._get_gmx_path()
            if not gmx or not os.path.isfile(gmx):
                self.log_requested.emit(f"错误: GROMACS可执行文件不存在 - {gmx}", "error")
                return

            if not os.path.exists(wd):
                self.log_requested.emit(f"错误: 工作目录不存在 - {wd}", "error")
                return
            try:
                test_file = os.path.join(wd, "_test_write_permission.tmp")
                with open(test_file, "w") as f:
                    f.write("test")
                os.remove(test_file)
            except PermissionError:
                self.log_requested.emit(f"错误: 工作目录没有写入权限 - {wd}", "error")
                self.log_requested.emit("建议: 1) 以管理员身份运行程序 2) 更换工作目录为用户文件夹 3) 检查目标目录权限设置", "warning")
                return

            gro_file = self.anneal_gro_edit.text().strip()
            top_file = self.anneal_top_edit.text().strip()
            prefix = self.anneal_prefix.text().strip() or "anneal"
            mode_text = self.anneal_mode.currentText()
            annealing_mode = "single" if "single" in mode_text else "periodic"

            if not gro_file:
                self.log_requested.emit("错误: 请指定输入GRO文件", "error")
                return
            if not top_file:
                self.log_requested.emit("错误: 请指定拓扑TOP文件", "error")
                return

            gro_path = gro_file if os.path.isabs(gro_file) else os.path.join(wd, gro_file)
            top_path = top_file if os.path.isabs(top_file) else os.path.join(wd, top_file)
            if not os.path.isfile(gro_path):
                self.log_requested.emit(f"错误: GRO文件不存在 - {gro_path}", "error")
                return
            if not os.path.isfile(top_path):
                self.log_requested.emit(f"错误: TOP文件不存在 - {top_path}", "error")
                return

            times = []
            temps = []
            for row in range(self.anneal_table.rowCount()):
                t_item = self.anneal_table.item(row, 0)
                temp_item = self.anneal_table.item(row, 1)
                if t_item and temp_item:
                    t_val = t_item.text().strip()
                    temp_val = temp_item.text().strip()
                    if t_val and temp_val:
                        try:
                            float(t_val)
                            float(temp_val)
                            times.append(t_val)
                            temps.append(temp_val)
                        except ValueError:
                            self.log_requested.emit(f"错误: 第{row+1}行数据不是有效数字 (时间={t_val}, 温度={temp_val})", "error")
                            return

            if len(times) < 2:
                self.log_requested.emit("错误: 退火曲线至少需要2个时间-温度点对", "error")
                return

            if len(times) != len(temps):
                self.log_requested.emit("错误: 时间点数与温度点数不一致", "error")
                return

            for i in range(1, len(times)):
                if float(times[i]) <= float(times[i-1]):
                    self.log_requested.emit(f"错误: 时间点必须递增 (第{i}个点 {times[i]} <= {times[i-1]})", "error")
                    return

            npoints = len(times)
            time_str = " ".join(times)
            temp_str = " ".join(temps)

            total_time_ps = float(times[-1])
            nsteps = int(total_time_ps / 0.002)

            mdp_file = os.path.join(wd, f"{prefix}.mdp")
            mdp_content = build_annealing_mdp(prefix, times, temps, annealing_mode)

            with open(mdp_file, 'w', encoding='utf-8') as f:
                f.write(mdp_content)

            self.log_requested.emit(f"退火MDP文件已生成: {mdp_file}", "success")
            self.log_requested.emit(f"退火模式: {annealing_mode}, 点数: {npoints}", "info")
            self.log_requested.emit(f"时间点: {time_str}", "info")
            self.log_requested.emit(f"温度点: {temp_str}", "info")
            self.log_requested.emit(f"模拟时长: {total_time_ps}ps ({nsteps} steps)", "info")

            mw = self._confirm_maxwarn_override(wd, "退火模拟")
            if mw is None:
                return

            grompp_cmd, mdrun_cmd = build_annealing_commands(
                gmx, prefix, gro_path, top_path, mdp_file,
                self._get_mdrun_extra(False), wd,
                maxwarn=mw
            )

            self.run_requested.emit([grompp_cmd, mdrun_cmd], wd, "退火模拟")

        except Exception as e:
            self.log_requested.emit(f"运行退火步骤时发生错误: {str(e)}", "error")
