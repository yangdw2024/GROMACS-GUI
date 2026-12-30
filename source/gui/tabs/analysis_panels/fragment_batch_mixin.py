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

        self.log_requested.emit(f"从目录加载了 {found} 个模拟体系", "success")

    def run_batch_processing(self):
        row_count = self.batch_table.rowCount()
        if row_count == 0:
            QMessageBox.warning(self, "警告", "请先添加模拟体系！")
            return

        flow_key = self.batch_flow.currentData() or self.batch_flow.currentText()
        self.log_requested.emit(f"开始批量处理: {self.batch_flow.currentText()} | 共 {row_count} 个体系", "info")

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
        for i in range(row_count):
            wd_item = self.batch_table.item(i, 0)
            tpr_item = self.batch_table.item(i, 1)
            xtc_item = self.batch_table.item(i, 2)
            if not wd_item or not tpr_item or not xtc_item:
                continue

            wd = wd_item.text().strip()
            tpr = tpr_item.text().strip()
            xtc = xtc_item.text().strip()
            if not wd or not os.path.isdir(wd):
                skipped_systems += 1
                self.log_requested.emit(f"[跳过] 目录不存在: {wd}", "warning")
                continue

            self.log_requested.emit(f"[{i+1}/{row_count}] 加入队列: {os.path.basename(wd)}", "info")
            files = {
                "wd": wd,
                "xtc": xtc,
                "tpr": tpr,
                "gro": self.ana_input_gro.text().strip() or "md.gro",
                "edr": self.ana_input_edr.text().strip() or "md.edr",
                "ndx": self.ana_index.text().strip() or "index.ndx",
            }
            opts = {
                "b": self.ana_b.value(),
                "e": self.ana_e.value(),
                "dt": self.ana_dt.value(),
            }
            gmx = self._get_gmx_path()
            for analysis in selected_analyses:
                res = build_analysis_command(analysis, gmx, files, opts)
                if res is not None:
                    cmd, _step_name, _stdin_in = res
                    # 保证批处理产物各自写入对应体系目录
                    batch_cmds.append(cmd)

        if not batch_cmds:
            self.log_requested.emit("批量处理队列为空（未生成有效命令）", "warning")
            return
        if row_count > 1:
            self.log_requested.emit(
                "提示：为避免异步并发丢任务，批量分析已合并为单一串行命令队列执行；如需多体系独立工作目录，请按体系依次运行。",
                "warning",
            )
        target_wd = self.batch_table.item(0, 0).text().strip() or self._get_work_dir()
        self.run_requested.emit(batch_cmds, target_wd, f"批量分析 ({len(batch_cmds)} 条命令)", None)
        if skipped_systems:
            self.log_requested.emit(f"已跳过 {skipped_systems} 个无效体系目录", "warning")

    def run_energy_decomposition(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit("错误: 工作目录未设置", "error")
            return

        gmx = self._get_gmx_path()
        edr = self.ana_input_edr.text().strip() or "md.edr"
        terms = self.ed_terms.text().strip()
        output = self.ed_output.text().strip() or "energy.xvg"
        extra_range = self.ed_range.text().strip()

        if not os.path.exists(os.path.join(wd, edr)):
            QMessageBox.warning(self, "警告", f"能量文件不存在: {edr}")
            return

        cmd = [gmx, "energy", "-f", edr, "-o", output]
        if extra_range:
            cmd.extend(shlex.split(extra_range))
        if terms:
            term_list = [t.strip() for t in terms.split() if t.strip()]
            stdin_text = "\n".join(term_list + ["0"]) + "\n"
            self.log_requested.emit(f"提取能量项: {' '.join(term_list)}", "info")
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
                    self.log_requested.emit(f"能量分析完成: {output}", "success")
                else:
                    err = result.stderr[:500] if result.stderr else "未知错误"
                    self.log_requested.emit(f"能量分析失败: {err}", "error")
            except Exception as e:
                self.log_requested.emit(f"能量分析异常: {str(e)}", "error")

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

            self.log_requested.emit(f"已从 {os.path.basename(file_path)} 加载片段定义", "success")
        except Exception as e:
            self.log_requested.emit(f"加载片段定义失败: {str(e)}", "error")

    def _expand_ranges(self, rangestr: str) -> list:
        atoms = []
        for part in rangestr.split(','):
            part = part.strip()
            if not part:
                continue
            if '-' in part:
                a, b = map(int, part.split('-'))
                atoms.extend(range(a, b + 1))
            else:
                atoms.append(int(part))
        return atoms

    def generate_fragment_ndx(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit("错误: 工作目录未设置", "error")
            return

        nmol = self.ndx_gen_nmol.value()
        natom_per_mol = self.ndx_gen_natom.value()
        offset = self.ndx_gen_offset.value()
        output_file = self.ndx_gen_output.text().strip() or "fragment.ndx"

        groups = {}
        row_count = self.ndx_gen_table.rowCount()
        if row_count == 0:
            QMessageBox.warning(self, "警告", "请至少定义一个片段！")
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
                self.log_requested.emit(f"片段 '{name}' 的原子范围解析失败: {str(e)}", "error")
                return

            all_atoms = []
            for mol in range(nmol):
                shift = offset + mol * natom_per_mol
                all_atoms.extend([x + shift for x in base_atoms])
            groups[name] = all_atoms

        try:
            output_path = str(resolve_within_dir(wd, output_file))
        except ValueError as exc:
            self.log_requested.emit(f"输出路径非法: {exc}", "error")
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
                f"片段索引文件生成成功: {output_file} | "
                f"共 {len(groups)} 个组, {total_atoms} 个原子", "success"
            )
            self.rdf_frag_ndx_input.setText(output_file)
        except Exception as e:
            self.log_requested.emit(f"生成索引文件失败: {str(e)}", "error")

    def run_fragment_rdf_batch(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit("错误: 工作目录未设置", "error")
            return

        gmx = self._get_gmx_path()
        xtc = self.ana_input_xtc.text().strip() or "md.xtc"
        tpr = self.ana_input_tpr.text().strip() or "md.tpr"
        ndx = self.rdf_frag_ndx_input.text().strip() or "fragment.ndx"

        ref_input = self.rdf_frag_ref.text().strip()
        sel_input = self.rdf_frag_sel.text().strip()

        if not ref_input or not sel_input:
            QMessageBox.warning(self, "警告", "请填写参考组和选择组！")
            return

        ref_groups = [g.strip() for g in ref_input.split(',') if g.strip()]
        sel_groups = [g.strip() for g in sel_input.split(',') if g.strip()]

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
            self.log_requested.emit(f"输出目录非法: {exc}", "error")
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

                step_name = f"片段RDF: {ref_group} <-> {sel_group}"
                commands.append((cmd, step_name))

        total = len(commands)
        self.log_requested.emit(f"开始批量计算片段RDF（串行队列）: 共 {total} 组 ({len(ref_groups)} ref x {len(sel_groups)} sel)", "info")
        cmd_queue = [cmd for cmd, _step_name in commands]
        self.run_requested.emit(cmd_queue, wd, f"批量片段RDF ({total} 组)", None)

    def run_pairdist_analysis(self):
        wd = self._get_work_dir()
        if not wd:
            self.log_requested.emit("错误: 工作目录未设置", "error")
            return

        gmx = self._get_gmx_path()
        xtc = self.ana_input_xtc.text().strip() or "md.xtc"
        tpr = self.ana_input_tpr.text().strip() or "md.tpr"
        ndx = self.rdf_frag_ndx_input.text().strip() or "fragment.ndx"

        ref_group = self.pairdist_ref.text().strip()
        sel_group = self.pairdist_sel.text().strip()

        if not ref_group or not sel_group:
            QMessageBox.warning(self, "警告", "请填写参考组和选择组！")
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

        step_name = f"最近邻距离: {ref_group} <-> {sel_group} ({pd_type})"
        self.run_requested.emit([cmd], wd, step_name, None)
