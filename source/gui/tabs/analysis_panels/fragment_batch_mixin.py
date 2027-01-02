# -*- coding: utf-8 -*-
"""Fragment .ndx generator, donor-acceptor RDF batching, energy decomposition, and batch runner."""

import os
import glob
import shlex
import subprocess

from gui.qt_compat import (
    QTableWidgetItem, QFileDialog, QMessageBox
)

from core.io_safety import resolve_within_dir
from simulation.analysis import build_analysis_command
from gui.i18n import tr



class AnalysisFragmentBatchMixin:
    def add_batch_system(self):
        wd = self._get_work_dir()
        if not wd:
            return
        row = self.batch_table.rowCount()
        self.batch_table.insertRow(row)
        self.batch_table.setItem(row, 0, QTableWidgetItem(wd))
        self.batch_table.setItem(row, 1, QTableWidgetItem(self.ana_input_tpr.text().strip() or "md.tpr"))
        self.batch_table.setItem(row, 2, QTableWidgetItem(self.ana_input_xtc.text().strip() or "md.xtc"))

    def remove_batch_system(self):
        row = self.batch_table.currentRow()
        if row >= 0:
            self.batch_table.removeRow(row)

    def load_batch_from_directory(self):
        base_dir = QFileDialog.getExistingDirectory(self, tr("fd_batch_parent_dir"))
        if not base_dir:
            return

        found = 0
        for subdir in os.listdir(base_dir):
            subpath = os.path.join(base_dir, subdir)
            if not os.path.isdir(subpath):
                continue
            tpr_files = glob.glob(os.path.join(subpath, "*.tpr"))
            xtc_files = glob.glob(os.path.join(subpath, "*.xtc"))
            if tpr_files and xtc_files:
                row = self.batch_table.rowCount()
                self.batch_table.insertRow(row)
                self.batch_table.setItem(row, 0, QTableWidgetItem(subpath))
                self.batch_table.setItem(row, 1, QTableWidgetItem(os.path.basename(tpr_files[0])))
                self.batch_table.setItem(row, 2, QTableWidgetItem(os.path.basename(xtc_files[0])))
                found += 1

        self.log_requested.emit(tr("ana_batch_loaded").format(count=found), "success")

    def run_batch_processing(self):
        row_count = self.batch_table.rowCount()
        if row_count == 0:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_batch_warn_empty"))
            return

        flow_key = self.batch_flow.currentData() or self.batch_flow.currentText()
        self.log_requested.emit(
            tr("ana_batch_start").format(flow=self.batch_flow.currentText(), count=row_count),
            "info",
        )

        analysis_flows = {
            "std": ["rms", "rmsf", "rdf", "msd"],
            "struct": ["rms", "rmsf", "gyrate"],
            "interact": ["rdf", "hbond", "pairdist"],
            "diff": ["msd", "density"],
            "all": ["rms", "rmsf", "gyrate", "rdf", "hbond", "msd", "density", "sasa"],
            "标准流程 (RMSD + RMSF + g(r) + MSD)": ["rms", "rmsf", "rdf", "msd"],
            "结构稳定性 (RMSD + RMSF + Rg)": ["rms", "rmsf", "gyrate"],
            "相互作用 (g(r) + 氢键 + 最近邻)": ["rdf", "hbond", "pairdist"],
            "扩散动力学 (MSD + 密度)": ["msd", "density"],
            "全套分析 (全部)": ["rms", "rmsf", "gyrate", "rdf", "hbond", "msd", "density", "sasa"],
        }
        selected_analyses = analysis_flows.get(flow_key, ["rms", "rmsf"])

        batch_cmds = []
        skipped_systems = 0
        first_valid_wd = None
        for i in range(row_count):
            wd_item = self.batch_table.item(i, 0)
            tpr_item = self.batch_table.item(i, 1)
            xtc_item = self.batch_table.item(i, 2)
            if not wd_item or not tpr_item or not xtc_item:
                skipped_systems += 1
                continue

            wd = wd_item.text().strip()
            tpr = tpr_item.text().strip()
            xtc = xtc_item.text().strip()
            if not wd or not os.path.isdir(wd):
                skipped_systems += 1
                self.log_requested.emit(tr("ana_batch_skip_dir").format(wd=wd), "warning")
                continue

            if first_valid_wd is None:
                first_valid_wd = wd
            self.log_requested.emit(
                tr("ana_batch_enqueue").format(idx=i + 1, total=row_count, name=os.path.basename(wd)),
                "info",
            )
            files = {
                "wd": wd,
                "xtc": xtc,
                "tpr": tpr,
                "gro": self.ana_input_gro.text().strip() or "md.gro",
                "edr": self.ana_input_edr.text().strip() or "md.edr",
                "ndx": self.ana_index.text().strip() or "index.ndx",
            }
            gmx = self._get_gmx_path()
            for analysis in selected_analyses:
                w = self.analysis_widgets.get(analysis)
                opts = {
                    "b": self.ana_b.value(),
                    "e": self.ana_e.value(),
                    "dt": self.ana_dt.value(),
                    "sel": w["sel"].text().strip() if w else "",
                    "ref": w["ref"].text().strip() if w else "",
                    "out": w["out"].text().strip() if w else "",
                }
                res = build_analysis_command(analysis, gmx, files, opts)
                if res is not None:
                    cmd, _step_name, _stdin_in = res
                    # 保证批处理产物各自写入对应体系目录
                    batch_cmds.append(cmd)

        if not batch_cmds:
            self.log_requested.emit(tr("ana_batch_empty_queue"), "warning")
            return
        if row_count > 1:
            self.log_requested.emit(tr("ana_batch_serial_hint"), "warning")
        target_wd = first_valid_wd or self._get_work_dir()
        self.run_requested.emit(
            batch_cmds,
            target_wd,
            tr("ana_batch_step").format(count=len(batch_cmds)),
            None,
        )
        if skipped_systems:
            self.log_requested.emit(
                tr("ana_batch_skipped_summary").format(count=skipped_systems),
                "warning",
            )

    def run_energy_decomposition(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        edr = self.ana_input_edr.text().strip() or "md.edr"
        terms = self.ed_terms.text().strip()
        output = self.ed_output.text().strip() or "energy.xvg"
        extra_range = self.ed_range.text().strip()

        edr_path = edr if os.path.isabs(edr) else os.path.join(wd, edr)
        if not os.path.exists(edr_path):
            QMessageBox.warning(
                self,
                tr("ana_warn_title"),
                tr("ana_ed_missing_edr").format(path=edr),
            )
            return

        term_list = [t.strip() for t in terms.split() if t.strip()]
        if not term_list:
            self.log_requested.emit(tr("ana_ed_warn_no_terms"), "warning")
            return

        cmd = [gmx, "energy", "-f", edr, "-o", output]
        if extra_range:
            try:
                cmd.extend(shlex.split(extra_range))
            except ValueError as exc:
                self.log_requested.emit(
                    tr("ana_ed_err_range_syntax").format(err=exc),
                    "error",
                )
                return

        stdin_text = "\n".join(term_list + ["0"]) + "\n"
        self.log_requested.emit(
            tr("ana_ed_extracting").format(terms=" ".join(term_list)),
            "info",
        )
        try:
            resolve_within_dir(wd, output)
            startupinfo = None
            if os.name == "nt":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            result = subprocess.run(
                cmd,
                input=stdin_text,
                shell=False,
                cwd=wd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
                startupinfo=startupinfo,
            )
            if result.returncode == 0:
                self.log_requested.emit(tr("ana_ed_done").format(output=output), "success")
            else:
                err = result.stderr[:500] if result.stderr else tr("ana_ed_unknown_err")
                self.log_requested.emit(tr("ana_ed_fail").format(err=err), "error")
        except Exception as e:
            self.log_requested.emit(tr("ana_ed_exc").format(err=str(e)), "error")

    def remove_ndx_row(self):
        row = self.ndx_gen_table.currentRow()
        if row >= 0:
            self.ndx_gen_table.removeRow(row)

    def load_fragment_definition(self):
        wd = self._get_work_dir()
        if not wd:
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self, tr("fd_txt_title"), wd,
            tr("fd_txt_filter")
        )
        if not file_path:
            return
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = [line.strip() for line in f if line.strip()]

            self.ndx_gen_table.setRowCount(0)
            i = 0
            while i < len(lines):
                name = lines[i]
                i += 1
                if i < len(lines):
                    ranges = lines[i]
                    row = self.ndx_gen_table.rowCount()
                    self.ndx_gen_table.insertRow(row)
                    self.ndx_gen_table.setItem(row, 0, QTableWidgetItem(name))
                    self.ndx_gen_table.setItem(row, 1, QTableWidgetItem(ranges))
                    i += 1

            self.log_requested.emit(
                tr("ana_frag_loaded").format(name=os.path.basename(file_path)),
                "success",
            )
        except Exception as e:
            self.log_requested.emit(tr("ana_frag_load_fail").format(err=str(e)), "error")

    def _expand_ranges(self, rangestr: str) -> list:
        atoms = []
        for part in rangestr.split(','):
            part = part.strip()
            if not part:
                continue
            if '-' in part:
                bounds = part.split('-')
                if len(bounds) != 2:
                    raise ValueError(f"invalid range token: {part}")
                a, b = int(bounds[0].strip()), int(bounds[1].strip())
                if a < 1 or b < a:
                    raise ValueError(f"range must satisfy 1 <= start <= end: {part}")
                atoms.extend(range(a, b + 1))
            else:
                idx = int(part)
                if idx < 1:
                    raise ValueError(f"atom index must be >= 1: {part}")
                atoms.append(idx)
        return atoms

    def generate_fragment_ndx(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        nmol = self.ndx_gen_nmol.value()
        natom_per_mol = self.ndx_gen_natom.value()
        offset = self.ndx_gen_offset.value()
        output_file = self.ndx_gen_output.text().strip() or "fragment.ndx"

        groups = {}
        row_count = self.ndx_gen_table.rowCount()
        if row_count == 0:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_frag_warn_empty"))
            return

        for row in range(row_count):
            name_item = self.ndx_gen_table.item(row, 0)
            range_item = self.ndx_gen_table.item(row, 1)
            if not name_item or not range_item:
                continue
            name = name_item.text().strip()
            rangestr = range_item.text().strip()
            if not name or not rangestr:
                continue

            try:
                base_atoms = self._expand_ranges(rangestr)
            except Exception as e:
                self.log_requested.emit(
                    tr("ana_frag_err_range").format(name=name, err=str(e)),
                    "error",
                )
                return

            all_atoms = []
            for mol in range(nmol):
                shift = offset + mol * natom_per_mol
                all_atoms.extend([x + shift for x in base_atoms])
            groups[name] = all_atoms

        if not groups:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_frag_warn_empty"))
            return

        try:
            output_path = str(resolve_within_dir(wd, output_file))
        except ValueError as exc:
            self.log_requested.emit(tr("ana_frag_err_path").format(err=exc), "error")
            return
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                for name, atoms in groups.items():
                    f.write(f"[ {name} ]\n")
                    for i in range(0, len(atoms), 15):
                        line = atoms[i:i+15]
                        f.write(" ".join(map(str, line)) + "\n")
                    f.write("\n")

            total_atoms = sum(len(atoms) for atoms in groups.values())
            self.log_requested.emit(
                tr("ana_frag_done").format(
                    output=output_file,
                    groups=len(groups),
                    atoms=total_atoms,
                ),
                "success",
            )
            self.rdf_frag_ndx_input.setText(output_file)
        except Exception as e:
            self.log_requested.emit(tr("ana_frag_fail").format(err=str(e)), "error")

    def run_fragment_rdf_batch(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        xtc = self.ana_input_xtc.text().strip() or "md.xtc"
        tpr = self.ana_input_tpr.text().strip() or "md.tpr"
        ndx = self.rdf_frag_ndx_input.text().strip() or "fragment.ndx"

        ref_input = self.rdf_frag_ref.text().strip()
        sel_input = self.rdf_frag_sel.text().strip()

        if not ref_input or not sel_input:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_rdf_warn_groups"))
            return

        ref_groups = [g.strip() for g in ref_input.split(',') if g.strip()]
        sel_groups = [g.strip() for g in sel_input.split(',') if g.strip()]
        if not ref_groups or not sel_groups:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_rdf_warn_groups"))
            return

        seltype_text = self.rdf_frag_seltype.currentText()
        if "mol_com_nointra" in seltype_text:
            seltype = "mol_com"
            nointra_flag = True
        else:
            seltype = seltype_text.split()[0]
            nointra_flag = False

        bin_val = self.rdf_frag_bin.value()
        b = self.rdf_frag_b.value()
        e = self.rdf_frag_e.value()
        outdir = self.rdf_frag_outdir.text().strip() or "fragment_RDF"

        try:
            outdir_path = str(resolve_within_dir(wd, outdir))
        except ValueError as exc:
            self.log_requested.emit(tr("ana_rdf_err_outdir").format(err=exc), "error")
            return
        os.makedirs(outdir_path, exist_ok=True)

        commands = []
        for ref_group in ref_groups:
            for sel_group in sel_groups:
                outfile = os.path.join(outdir, f"rdf_{ref_group}_{sel_group}.xvg")
                if seltype == "mol_com":
                    ref_arg = f"mol_com of group {ref_group}"
                    sel_arg = f"mol_com of group {sel_group}"
                else:
                    ref_arg = f"group {ref_group}"
                    sel_arg = f"group {sel_group}"

                cmd = [gmx, "rdf", "-f", xtc, "-s", tpr, "-n", ndx,
                       "-ref", ref_arg, "-sel", sel_arg,
                       "-bin", str(bin_val), "-o", outfile]
                if b > 0:
                    cmd += ["-b", str(b)]
                if e > 0:
                    cmd += ["-e", str(e)]
                if nointra_flag:
                    cmd += ["-nointra"]

                commands.append(cmd)

        total = len(commands)
        self.log_requested.emit(
            tr("ana_rdf_batch_start").format(
                total=total,
                nref=len(ref_groups),
                nsel=len(sel_groups),
            ),
            "info",
        )
        self.run_requested.emit(
            commands,
            wd,
            tr("ana_rdf_batch_step").format(total=total),
            None,
        )

    def run_pairdist_analysis(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit(tr("ana_err_no_workdir"), "error")
            return

        gmx = self._get_gmx_path()
        xtc = self.ana_input_xtc.text().strip() or "md.xtc"
        tpr = self.ana_input_tpr.text().strip() or "md.tpr"
        ndx = self.rdf_frag_ndx_input.text().strip() or "fragment.ndx"

        ref_group = self.pairdist_ref.text().strip()
        sel_group = self.pairdist_sel.text().strip()

        if not ref_group or not sel_group:
            QMessageBox.warning(self, tr("ana_warn_title"), tr("ana_rdf_warn_groups"))
            return

        type_text = self.pairdist_type.currentText()
        pd_type = type_text.split()[0]
        out = self.pairdist_out.text().strip() or "pairdist.xvg"

        b = self.ana_b.value()
        e = self.ana_e.value()

        ref_arg = f"mol_com of group {ref_group}"
        sel_arg = f"mol_com of group {sel_group}"

        cmd = [gmx, "pairdist", "-f", xtc, "-s", tpr, "-n", ndx,
               "-ref", ref_arg, "-sel", sel_arg,
               "-type", pd_type, "-o", out]
        if b > 0:
            cmd += ["-b", str(b)]
        if e > 0:
            cmd += ["-e", str(e)]

        step_name = tr("ana_pairdist_step").format(
            ref=ref_group,
            sel=sel_group,
            pd_type=pd_type,
        )
        self.run_requested.emit([cmd], wd, step_name, None)
