# -*- coding: utf-8 -*-
"""Stage 5 Solvent-Evaporation (SA) and Stage 6 Temperature-Annealing mixin for MdTab."""

import math
import os
import sys

from gui.qt_compat import (
    QTableWidgetItem
)
from gui.i18n import tr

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

    def _on_evap_restart_changed(self, _state):
        is_batch = self.evap_mode.currentIndex() == 0
        is_visible = is_batch and self.evap_restart_check.isChecked()
        self.evap_start_loop_label.setVisible(is_visible)
        self.evap_start_loop.setVisible(is_visible)

    def run_evap_step(self):
        try:
            wd = self._get_work_dir()
            if not wd:
                self.log_requested.emit(tr("md_err_no_workdir"), "error")
                return

            engine_backend = (self._get_engine_backend() or "gromacs").strip().lower()
            if engine_backend == ENGINE_DYNAMOL:
                input_gro = self.evap_gro_edit.text().strip()
                top_file = self.evap_top_edit.text().strip()
                mdp_file = self.evap_mdp_edit.text().strip()
                resname = self.evap_resname.text().strip()
                prefix = self.evap_prefix.text().strip() or "evap_film"
                if not all((input_gro, top_file, mdp_file, resname)):
                    self.log_requested.emit(tr("md_evap_err_dynamol_fields"), "error")
                    return
                for label_key, p in [
                    ("md_evap_lbl_gro", input_gro),
                    ("md_evap_lbl_top", top_file),
                    ("md_evap_lbl_mdp", mdp_file),
                ]:
                    if not os.path.isfile(resolve_path(wd, p)):
                        self.log_requested.emit(
                            tr("md_evap_err_file_missing").format(label=tr(label_key), path=p),
                            "error",
                        )
                        return
                dynamol_exe = self._get_dynamol_path()
                ok_bin, reason = validate_dynamol_executable_path(dynamol_exe, work_dir=wd)
                if not ok_bin:
                    self.log_requested.emit(tr("md_evap_err_dynamol_bin").format(reason=reason), "error")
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
                self.log_requested.emit(tr("md_evap_dynamol_started").format(bundle=bundle_path.name), "info")
                self.run_requested.emit([cmd], wd, tr("md_step_dynamol_evap"))
                return

            gmx = self._get_gmx_path()
            if not gmx or not os.path.isfile(gmx):
                self.log_requested.emit(tr("md_err_no_gmx").format(gmx=gmx), "error")
                return

            python_exe = sys.executable
            if getattr(sys, 'frozen', False):
                import shutil
                python_exe = shutil.which('python') or shutil.which('python3')
                if not python_exe:
                    self.log_requested.emit(tr("md_evap_err_no_python"), "error")
                    return
            if not python_exe or not os.path.isfile(python_exe):
                self.log_requested.emit(tr("md_evap_err_python_missing").format(path=python_exe), "error")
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
                    self.log_requested.emit(
                        tr("md_evap_auto_loop").format(max_loop=max_existing, start_loop=start_loop),
                        "info",
                    )

            ok, err_type = check_evap_permissions(wd)
            if not ok:
                if err_type == "not_exists":
                    self.log_requested.emit(tr("md_err_wd_not_exists").format(wd=wd), "error")
                elif err_type == "permission_denied":
                    self.log_requested.emit(tr("md_err_wd_no_write").format(wd=wd), "error")
                    self.log_requested.emit(tr("md_warn_wd_perm_tip"), "warning")
                return

            if not input_gro:
                self.log_requested.emit(tr("md_evap_err_no_gro"), "error")
                return
            if not top_file:
                self.log_requested.emit(tr("md_evap_err_no_top"), "error")
                return
            if not mdp_file:
                self.log_requested.emit(tr("md_evap_err_no_mdp"), "error")
                return
            if not resname:
                self.log_requested.emit(tr("md_evap_err_no_resname"), "error")
                return

            for label_key, p in [
                ("md_evap_lbl_gro", input_gro),
                ("md_evap_lbl_top", top_file),
                ("md_evap_lbl_mdp", mdp_file),
            ]:
                if not os.path.isfile(resolve_path(wd, p)):
                    self.log_requested.emit(
                        tr("md_evap_err_file_missing").format(label=tr(label_key), path=p),
                        "error",
                    )
                    return

            step_name = tr("md_step_evap")
            mw = self._confirm_maxwarn_override(wd, step_name)
            if mw is None:
                return

            delete_script = write_delete_script(wd, mode_idx, DELETE_SOLVENT_SCRIPT, DELETE_ADDITIVE_SCRIPT)
            self.log_requested.emit(
                tr("md_evap_script_written").format(path=os.path.join(wd, delete_script)),
                "info",
            )

            file_info = setup_evap_work_files(wd, input_gro, top_file, prefix, start_loop, mode_idx)
            if "error" in file_info:
                err = file_info["error"]
                if err.startswith("missing_prev_gro:"):
                    prev_gro = err.split(":", 1)[1]
                    self.log_requested.emit(tr("md_evap_err_prev_gro").format(path=prev_gro), "error")
                elif err == "missing_prev_top":
                    self.log_requested.emit(tr("md_evap_err_prev_top"), "error")
                    self.log_requested.emit(
                        tr("md_evap_err_searched").format(paths=", ".join(file_info["possible_tops"])),
                        "error",
                    )
                return

            original_gro = file_info["original_gro"]
            original_top = file_info["original_top"]
            work_gro = file_info["work_gro"]
            work_top = file_info["work_top"]
            current_gro = file_info["current_gro"]
            current_top = file_info["current_top"]

            if mode_idx == 0:
                if start_loop == 1:
                    self.log_requested.emit(
                        tr("md_evap_backup_done").format(gro=original_gro, top=original_top),
                        "info",
                    )
                else:
                    self.log_requested.emit(
                        tr("md_evap_resume_info").format(
                            start=start_loop,
                            gro=f"{prefix}_{start_loop - 1}.gro",
                            top=file_info["prev_top_basename"],
                        ),
                        "info",
                    )
            else:
                self.log_requested.emit(
                    tr("md_evap_backup_done").format(gro=original_gro, top=original_top),
                    "info",
                )

            all_cmds = []
            if mode_idx == 0:
                delete_num = self.evap_delete_num.value()
                loops = self.evap_loops.value()
                end_loop = start_loop + loops - 1

                self.log_requested.emit(
                    tr("md_evap_start_batch").format(
                        resname=resname, num=delete_num, start=start_loop, end=end_loop
                    ),
                    "info",
                )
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
                        self.log_requested.emit(
                            tr("md_evap_loop_cpt").format(idx=i, cpt=restart_cpt),
                            "info",
                        )
                    all_cmds.extend(loop_cmds)
            else:
                self.log_requested.emit(tr("md_evap_delete_all").format(resname=resname), "info")
                self.log_requested.emit(
                    tr("md_evap_naming").format(prefix=prefix, gro=current_gro, top=current_top),
                    "info",
                )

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
                self.log_requested.emit(tr("md_evap_all_cmds").format(count=len(all_cmds)), "info")
                for i, c in enumerate(all_cmds):
                    self.log_requested.emit(f"  [{i+1}] {' '.join(c)}", "info")

            self.log_requested.emit(tr("md_evap_total_cmds").format(count=len(all_cmds)), "info")
            self.run_requested.emit(all_cmds, wd, step_name)
        except Exception as e:
            self.log_requested.emit(tr("md_evap_err_run").format(err=str(e)), "error")

    def _reset_anneal_curve(self):
        self.anneal_table.setRowCount(7)
        default_times = ["0", "100", "300", "500", "700", "900", "1000"]
        default_temps = ["300", "373", "373", "373", "373", "300", "300"]
        for i in range(7):
            self.anneal_table.setItem(i, 0, QTableWidgetItem(default_times[i]))
            self.anneal_table.setItem(i, 1, QTableWidgetItem(default_temps[i]))
        self.log_requested.emit(tr("md_anneal_curve_reset"), "info")

    def run_anneal_step(self):
        try:
            wd = self._get_work_dir()
            if not wd:
                self.log_requested.emit(tr("md_err_no_workdir"), "error")
                return

            gmx = self._get_gmx_path()
            if not gmx or not os.path.isfile(gmx):
                self.log_requested.emit(tr("md_err_no_gmx").format(gmx=gmx), "error")
                return

            if not os.path.isdir(wd):
                self.log_requested.emit(tr("md_err_wd_not_exists").format(wd=wd), "error")
                return
            try:
                test_file = os.path.join(wd, "_test_write_permission.tmp")
                with open(test_file, "w") as f:
                    f.write("test")
                os.remove(test_file)
            except OSError:
                self.log_requested.emit(tr("md_err_wd_no_write").format(wd=wd), "error")
                self.log_requested.emit(tr("md_warn_wd_perm_tip"), "warning")
                return

            gro_file = self.anneal_gro_edit.text().strip()
            top_file = self.anneal_top_edit.text().strip()
            prefix = self.anneal_prefix.text().strip() or "anneal"
            annealing_mode = "single" if self.anneal_mode.currentIndex() == 0 else "periodic"

            if not gro_file:
                self.log_requested.emit(tr("md_evap_err_no_gro"), "error")
                return
            if not top_file:
                self.log_requested.emit(tr("md_evap_err_no_top"), "error")
                return

            gro_path = gro_file if os.path.isabs(gro_file) else os.path.join(wd, gro_file)
            top_path = top_file if os.path.isabs(top_file) else os.path.join(wd, top_file)
            if not os.path.isfile(gro_path):
                self.log_requested.emit(tr("md_anneal_err_gro_missing").format(path=gro_path), "error")
                return
            if not os.path.isfile(top_path):
                self.log_requested.emit(tr("md_err_top_missing").format(path=top_path), "error")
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
                            t_num = float(t_val)
                            temp_num = float(temp_val)
                        except ValueError:
                            self.log_requested.emit(
                                tr("md_anneal_err_nan").format(row=row + 1, t=t_val, temp=temp_val),
                                "error",
                            )
                            return
                        if not math.isfinite(t_num) or not math.isfinite(temp_num):
                            self.log_requested.emit(
                                tr("md_anneal_err_nan").format(row=row + 1, t=t_val, temp=temp_val),
                                "error",
                            )
                            return
                        if t_num < 0.0 or temp_num <= 0.0:
                            self.log_requested.emit(
                                tr("md_anneal_err_range").format(row=row + 1, t=t_val, temp=temp_val),
                                "error",
                            )
                            return
                        times.append(t_val)
                        temps.append(temp_val)

            if len(times) < 2:
                self.log_requested.emit(tr("md_anneal_err_min_points"), "error")
                return

            if len(times) != len(temps):
                self.log_requested.emit(tr("md_anneal_err_mismatch"), "error")
                return

            for i in range(1, len(times)):
                if float(times[i]) <= float(times[i - 1]):
                    self.log_requested.emit(
                        tr("md_anneal_err_non_inc").format(idx=i + 1, cur=times[i], prev=times[i - 1]),
                        "error",
                    )
                    return

            npoints = len(times)
            time_str = " ".join(times)
            temp_str = " ".join(temps)

            total_time_ps = float(times[-1])
            if total_time_ps <= 0.0:
                self.log_requested.emit(tr("md_anneal_err_total_time"), "error")
                return
            nsteps = int(total_time_ps / 0.002)

            mdp_file = os.path.join(wd, f"{prefix}.mdp")
            mdp_content = build_annealing_mdp(prefix, times, temps, annealing_mode)

            with open(mdp_file, 'w', encoding='utf-8') as f:
                f.write(mdp_content)

            self.log_requested.emit(tr("md_anneal_mdp_done").format(path=mdp_file), "success")
            self.log_requested.emit(tr("md_anneal_mode_info").format(mode=annealing_mode, npoints=npoints), "info")
            self.log_requested.emit(tr("md_anneal_times_info").format(times=time_str), "info")
            self.log_requested.emit(tr("md_anneal_temps_info").format(temps=temp_str), "info")
            self.log_requested.emit(tr("md_anneal_duration_info").format(total=total_time_ps, nsteps=nsteps), "info")

            anneal_step_name = tr("md_step_anneal")
            mw = self._confirm_maxwarn_override(wd, anneal_step_name)
            if mw is None:
                return

            grompp_cmd, mdrun_cmd = build_annealing_commands(
                gmx, prefix, gro_path, top_path, mdp_file,
                self._get_mdrun_extra(False), wd,
                maxwarn=mw
            )

            self.run_requested.emit([grompp_cmd, mdrun_cmd], wd, anneal_step_name)

        except Exception as e:
            self.log_requested.emit(tr("md_anneal_err_run").format(err=str(e)), "error")
