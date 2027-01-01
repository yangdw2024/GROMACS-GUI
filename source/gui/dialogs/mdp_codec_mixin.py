# -*- coding: utf-8 -*-
"""MDP parsing, UI synchronization, generation, and file I/O mixin."""

from datetime import datetime
import os
from gui.qt_compat import QMessageBox


class MdpCodecMixin:
    """Mixin handling .mdp text parsing, form synchronization, and serialization."""

    def parse_mdp(self, content):
        self._updating = True
        self._params.clear()
        for line in content.split("\n"):
            line = line.strip()
            if not line or line.startswith(";") or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip()
                if ";" in value:
                    value = value.split(";")[0].strip()
                self._params[key] = value
        self._apply_params_to_ui()
        self._updating = False
        self._update_preview()

    def _apply_params_to_ui(self):
        p = self._params

        if "integrator" in p:
            idx = self.integrator_combo.findText(p["integrator"])
            if idx >= 0:
                self.integrator_combo.setCurrentIndex(idx)
        if "dt" in p:
            self.dt_spin.setValue(float(p["dt"]))
        if "nsteps" in p:
            self.nsteps_spin.setValue(int(p["nsteps"]))
        if "tinit" in p:
            self.tinit_spin.setValue(float(p["tinit"]))
        if "emtol" in p:
            self.emtol_spin.setValue(float(p["emtol"]))
        if "emstep" in p:
            self.emstep_spin.setValue(float(p["emstep"]))

        if "nstxout" in p:
            self.nstxout_spin.setValue(int(p["nstxout"]))
        if "nstvout" in p:
            self.nstvout_spin.setValue(int(p["nstvout"]))
        if "nstfout" in p:
            self.nstfout_spin.setValue(int(p["nstfout"]))
        if "nstenergy" in p:
            self.nstenergy_spin.setValue(int(p["nstenergy"]))
        if "nstlog" in p:
            self.nstlog_spin.setValue(int(p["nstlog"]))
        if "nstcheckpoint" in p:
            self.nstcheckpoint_spin.setValue(int(p["nstcheckpoint"]))
        if "nstxout-compressed" in p:
            self.nstxtcout_spin.setValue(int(p["nstxout-compressed"]))
        elif "nstxtcout" in p:
            self.nstxtcout_spin.setValue(int(p["nstxtcout"]))
        if "compressed-x-precision" in p:
            self.xtc_precision_spin.setValue(int(p["compressed-x-precision"]))
        elif "xtc-precision" in p:
            self.xtc_precision_spin.setValue(int(p["xtc-precision"]))

        if "cutoff-scheme" in p:
            idx = self.cutoff_scheme_combo.findText(p["cutoff-scheme"])
            if idx >= 0:
                self.cutoff_scheme_combo.setCurrentIndex(idx)
        if "nstlist" in p:
            self.nstlist_spin.setValue(int(p["nstlist"]))
        ns_type_val = p.get("ns-type") or p.get("ns_type")
        if ns_type_val:
            idx = self.ns_type_combo.findText(ns_type_val)
            if idx >= 0:
                self.ns_type_combo.setCurrentIndex(idx)
        if "rlist" in p:
            self.rlist_spin.setValue(float(p["rlist"]))
        if "pbc" in p:
            idx = self.pbc_combo.findText(p["pbc"])
            if idx >= 0:
                self.pbc_combo.setCurrentIndex(idx)

        if "coulombtype" in p:
            idx = self.coulombtype_combo.findText(p["coulombtype"])
            if idx >= 0:
                self.coulombtype_combo.setCurrentIndex(idx)
        if "rcoulomb" in p:
            self.rcoulomb_spin.setValue(float(p["rcoulomb"]))
        if "pme_order" in p:
            self.pme_order_spin.setValue(int(p["pme_order"]))
        if "fourierspacing" in p:
            self.fourierspacing_spin.setValue(float(p["fourierspacing"]))
        if "ewald-rtol" in p:
            self.ewald_rtol_spin.setValue(float(p["ewald-rtol"]))

        if "vdw-type" in p:
            idx = self.vdw_type_combo.findText(p["vdw-type"])
            if idx >= 0:
                self.vdw_type_combo.setCurrentIndex(idx)
        if "rvdw" in p:
            self.rvdw_spin.setValue(float(p["rvdw"]))
        if "DispCorr" in p:
            idx = self.dispcorr_combo.findText(p["DispCorr"])
            if idx >= 0:
                self.dispcorr_combo.setCurrentIndex(idx)

        if "tcoupl" in p:
            idx = self.tcoupl_combo.findText(p["tcoupl"])
            if idx >= 0:
                self.tcoupl_combo.setCurrentIndex(idx)
        if "tc-grps" in p:
            self.tc_grps_edit.setText(p["tc-grps"])
        if "tau_t" in p:
            self.tau_t_edit.setText(p["tau_t"])
        if "ref_t" in p:
            self.ref_t_edit.setText(p["ref_t"])

        if "pcoupl" in p:
            idx = self.pcoupl_combo.findText(p["pcoupl"])
            if idx >= 0:
                self.pcoupl_combo.setCurrentIndex(idx)
        if "pcoupltype" in p:
            idx = self.pcoupltype_combo.findText(p["pcoupltype"])
            if idx >= 0:
                self.pcoupltype_combo.setCurrentIndex(idx)
        if "tau_p" in p:
            self.tau_p_edit.setText(p["tau_p"])
        if "ref_p" in p:
            self.ref_p_edit.setText(p["ref_p"])
        if "compressibility" in p:
            self.compressibility_edit.setText(p["compressibility"])
        if "refcoord_scaling" in p:
            idx = self.refcoord_scaling_combo.findText(p["refcoord_scaling"])
            if idx >= 0:
                self.refcoord_scaling_combo.setCurrentIndex(idx)

        if "gen_vel" in p:
            idx = self.gen_vel_combo.findText(p["gen_vel"])
            if idx >= 0:
                self.gen_vel_combo.setCurrentIndex(idx)
        if "gen_temp" in p:
            self.gen_temp_spin.setValue(float(p["gen_temp"]))
        if "gen_seed" in p:
            self.gen_seed_spin.setValue(int(p["gen_seed"]))
        if "constraints" in p:
            idx = self.constraints_combo.findText(p["constraints"])
            if idx >= 0:
                self.constraints_combo.setCurrentIndex(idx)
        if "constraint_algorithm" in p:
            idx = self.constraint_algorithm_combo.findText(p["constraint_algorithm"])
            if idx >= 0:
                self.constraint_algorithm_combo.setCurrentIndex(idx)
        if "lincs_iter" in p:
            self.lincs_iter_spin.setValue(int(p["lincs_iter"]))
        if "lincs_order" in p:
            self.lincs_order_spin.setValue(int(p["lincs_order"]))
        if "continuation" in p:
            idx = self.continuation_combo.findText(p["continuation"])
            if idx >= 0:
                self.continuation_combo.setCurrentIndex(idx)

        if "annealing" in p:
            idx = self.annealing_combo.findText(p["annealing"])
            if idx >= 0:
                self.annealing_combo.setCurrentIndex(idx)
        if "annealing_npoints" in p:
            self.annealing_npoints_spin.setValue(int(p["annealing_npoints"]))
        if "annealing_time" in p:
            self.annealing_time_edit.setText(p["annealing_time"])
        if "annealing_temp" in p:
            self.annealing_temp_edit.setText(p["annealing_temp"])
        if "energygrps" in p:
            self.energygrps_edit.setText(p["energygrps"])

    def generate_mdp(self):
        lines = []
        lines.append("; Generated by GROMACS GUI MDP Editor")
        lines.append("; " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 运行参数")
        lines.append("; ============================================================")
        lines.append("integrator = " + self.integrator_combo.currentText())
        lines.append("dt = " + str(self.dt_spin.value()))
        lines.append("nsteps = " + str(self.nsteps_spin.value()))
        lines.append("tinit = " + str(self.tinit_spin.value()))
        integrator = self.integrator_combo.currentText().lower()
        if integrator in ["steep", "cg"]:
            lines.append("emtol = " + str(self.emtol_spin.value()))
            lines.append("emstep = " + str(self.emstep_spin.value()))
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 输出控制")
        lines.append("; ============================================================")
        lines.append("nstxout = " + str(self.nstxout_spin.value()))
        lines.append("nstvout = " + str(self.nstvout_spin.value()))
        lines.append("nstfout = " + str(self.nstfout_spin.value()))
        lines.append("nstenergy = " + str(self.nstenergy_spin.value()))
        lines.append("nstlog = " + str(self.nstlog_spin.value()))
        lines.append("nstxout-compressed = " + str(self.nstxtcout_spin.value()))
        lines.append("compressed-x-precision = " + str(self.xtc_precision_spin.value()))
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 近邻列表")
        lines.append("; ============================================================")
        lines.append("cutoff-scheme = " + self.cutoff_scheme_combo.currentText())
        lines.append("nstlist = " + str(self.nstlist_spin.value()))
        lines.append("rlist = " + str(self.rlist_spin.value()))
        lines.append("pbc = " + self.pbc_combo.currentText())
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 静电相互作用")
        lines.append("; ============================================================")
        lines.append("coulombtype = " + self.coulombtype_combo.currentText())
        lines.append("rcoulomb = " + str(self.rcoulomb_spin.value()))
        ct = self.coulombtype_combo.currentText().lower()
        if ct in ["pme", "ewald", "pme-switch", "pme-user"]:
            lines.append("pme_order = " + str(self.pme_order_spin.value()))
            lines.append("fourierspacing = " + str(self.fourierspacing_spin.value()))
            lines.append("ewald-rtol = " + str(self.ewald_rtol_spin.value()))
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 范德华相互作用")
        lines.append("; ============================================================")
        lines.append("vdw-type = " + self.vdw_type_combo.currentText())
        lines.append("rvdw = " + str(self.rvdw_spin.value()))
        lines.append("DispCorr = " + self.dispcorr_combo.currentText())
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 温度耦合")
        lines.append("; ============================================================")
        lines.append("tcoupl = " + self.tcoupl_combo.currentText())
        tcoupl = self.tcoupl_combo.currentText().lower()
        if tcoupl != "no":
            lines.append("tc-grps = " + self.tc_grps_edit.text().strip())
            lines.append("tau_t = " + self.tau_t_edit.text().strip())
            lines.append("ref_t = " + self.ref_t_edit.text().strip())
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 压力耦合")
        lines.append("; ============================================================")
        lines.append("pcoupl = " + self.pcoupl_combo.currentText())
        pcoupl = self.pcoupl_combo.currentText().lower()
        if pcoupl != "no":
            lines.append("pcoupltype = " + self.pcoupltype_combo.currentText())
            lines.append("tau_p = " + self.tau_p_edit.text().strip())
            lines.append("ref_p = " + self.ref_p_edit.text().strip())
            lines.append("compressibility = " + self.compressibility_edit.text().strip())
            lines.append("refcoord_scaling = " + self.refcoord_scaling_combo.currentText())
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 速度生成 & 约束")
        lines.append("; ============================================================")
        lines.append("gen_vel = " + self.gen_vel_combo.currentText())
        if self.gen_vel_combo.currentText().lower() == "yes":
            lines.append("gen_temp = " + str(self.gen_temp_spin.value()))
            lines.append("gen_seed = " + str(self.gen_seed_spin.value()))
        lines.append("constraints = " + self.constraints_combo.currentText())
        if self.constraints_combo.currentText().lower() != "none":
            lines.append("constraint_algorithm = " + self.constraint_algorithm_combo.currentText())
            ca = self.constraint_algorithm_combo.currentText().lower()
            if "lincs" in ca:
                lines.append("lincs_iter = " + str(self.lincs_iter_spin.value()))
                lines.append("lincs_order = " + str(self.lincs_order_spin.value()))
        lines.append("continuation = " + self.continuation_combo.currentText())
        lines.append("")

        lines.append("; ============================================================")
        lines.append("; 退火 & 能量组")
        lines.append("; ============================================================")
        lines.append("annealing = " + self.annealing_combo.currentText())
        if self.annealing_combo.currentText().lower() != "no":
            lines.append("annealing_npoints = " + str(self.annealing_npoints_spin.value()))
            at = self.annealing_time_edit.text().strip()
            atp = self.annealing_temp_edit.text().strip()
            if at:
                lines.append("annealing_time = " + at)
            if atp:
                lines.append("annealing_temp = " + atp)
        eg = self.energygrps_edit.text().strip()
        if eg:
            lines.append("energygrps = " + eg)
        lines.append("")

        return "\n".join(lines)

    def load_from_file(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            self.parse_mdp(content)
            return True
        except Exception as e:
            from gui.i18n import tr

            QMessageBox.critical(self, tr("mdp_ed_load_failed"), tr("mdp_ed_load_err").format(err=e))
            return False

    def save_to_file(self, filepath):
        try:
            content = self.generate_mdp()
            from simulation.validation import validate_mdp_parameters

            vres = validate_mdp_parameters(content)
            if vres.status == "BLOCKED" and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                from gui.i18n import tr

                details = "\n".join(f"- [{i.code}] {i.message}" for i in vres.issues[:5])
                reply = QMessageBox.warning(
                    self,
                    tr("mdp_ed_warn_title"),
                    tr("mdp_ed_warn_body").format(details=details),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if reply != QMessageBox.Yes:
                    return False

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        except Exception as e:
            from gui.i18n import tr

            QMessageBox.critical(self, tr("mdp_ed_save_failed"), tr("mdp_ed_save_err").format(err=e))
            return False
