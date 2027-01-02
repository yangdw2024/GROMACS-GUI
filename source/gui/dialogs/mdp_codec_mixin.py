# -*- coding: utf-8 -*-
"""MDP parsing, UI synchronization, generation, and file I/O mixin."""

from datetime import datetime
import math
import os
import tempfile
from gui.qt_compat import QMessageBox


def _norm_mdp_key(key):
    """Canonicalize GROMACS .mdp key (case-insensitive, '_' equivalent to '-')."""
    return str(key).strip().lower().replace("_", "-")


def _safe_mdp_float(raw):
    """Parse a finite float from an .mdp value, returning None if malformed."""
    try:
        val = float(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return val if math.isfinite(val) else None


def _safe_mdp_int(raw):
    """Parse an integer (including scientific notation like '1e5') safely."""
    val = _safe_mdp_float(raw)
    if val is None or not val.is_integer():
        return None
    return int(val)


def _set_combo_ci(combo, value):
    """Select a QComboBox item matching value (exact first, then case-insensitive)."""
    target = str(value).strip()
    if not target:
        return False
    idx = combo.findText(target)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return True
    target_lower = target.lower()
    for i in range(combo.count()):
        if combo.itemText(i).strip().lower() == target_lower:
            combo.setCurrentIndex(i)
            return True
    return False


def _set_spin_float(spin, raw):
    """Apply a finite float value to a QDoubleSpinBox, ignoring invalid input."""
    val = _safe_mdp_float(raw)
    if val is None:
        return False
    spin.setValue(val)
    return True


def _set_spin_int(spin, raw):
    """Apply a safe integer value to a QSpinBox, ignoring invalid input."""
    val = _safe_mdp_int(raw)
    if val is None:
        return False
    spin.setValue(val)
    return True


class MdpCodecMixin:
    """Mixin handling .mdp text parsing, form synchronization, and serialization."""

    def parse_mdp(self, content):
        self._updating = True
        try:
            self._params.clear()
            for line in (content or "").splitlines():
                line = line.strip()
                if not line or line.startswith(";") or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, value = line.partition("=")
                    key = key.strip()
                    value = value.strip()
                    if ";" in value:
                        value = value.split(";", 1)[0].strip()
                    if key:
                        self._params[key] = value
            self._apply_params_to_ui()
        finally:
            self._updating = False
        self._update_preview()

    def _apply_params_to_ui(self):
        p = {_norm_mdp_key(k): v for k, v in self._params.items()}

        if "integrator" in p:
            _set_combo_ci(self.integrator_combo, p["integrator"])
        if "dt" in p:
            _set_spin_float(self.dt_spin, p["dt"])
        if "nsteps" in p:
            _set_spin_int(self.nsteps_spin, p["nsteps"])
        if "tinit" in p:
            _set_spin_float(self.tinit_spin, p["tinit"])
        if "emtol" in p:
            _set_spin_float(self.emtol_spin, p["emtol"])
        if "emstep" in p:
            _set_spin_float(self.emstep_spin, p["emstep"])

        if "nstxout" in p:
            _set_spin_int(self.nstxout_spin, p["nstxout"])
        if "nstvout" in p:
            _set_spin_int(self.nstvout_spin, p["nstvout"])
        if "nstfout" in p:
            _set_spin_int(self.nstfout_spin, p["nstfout"])
        if "nstenergy" in p:
            _set_spin_int(self.nstenergy_spin, p["nstenergy"])
        if "nstlog" in p:
            _set_spin_int(self.nstlog_spin, p["nstlog"])
        if "nstcheckpoint" in p:
            _set_spin_int(self.nstcheckpoint_spin, p["nstcheckpoint"])
        if "nstxout-compressed" in p:
            _set_spin_int(self.nstxtcout_spin, p["nstxout-compressed"])
        elif "nstxtcout" in p:
            _set_spin_int(self.nstxtcout_spin, p["nstxtcout"])
        if "compressed-x-precision" in p:
            _set_spin_int(self.xtc_precision_spin, p["compressed-x-precision"])
        elif "xtc-precision" in p:
            _set_spin_int(self.xtc_precision_spin, p["xtc-precision"])

        if "cutoff-scheme" in p:
            _set_combo_ci(self.cutoff_scheme_combo, p["cutoff-scheme"])
        if "nstlist" in p:
            _set_spin_int(self.nstlist_spin, p["nstlist"])
        if "ns-type" in p:
            _set_combo_ci(self.ns_type_combo, p["ns-type"])
        if "rlist" in p:
            _set_spin_float(self.rlist_spin, p["rlist"])
        if "pbc" in p:
            _set_combo_ci(self.pbc_combo, p["pbc"])

        if "coulombtype" in p:
            _set_combo_ci(self.coulombtype_combo, p["coulombtype"])
        if "rcoulomb" in p:
            _set_spin_float(self.rcoulomb_spin, p["rcoulomb"])
        if "pme-order" in p:
            _set_spin_int(self.pme_order_spin, p["pme-order"])
        if "fourierspacing" in p:
            _set_spin_float(self.fourierspacing_spin, p["fourierspacing"])
        if "ewald-rtol" in p:
            _set_spin_float(self.ewald_rtol_spin, p["ewald-rtol"])

        if "vdw-type" in p:
            _set_combo_ci(self.vdw_type_combo, p["vdw-type"])
        if "rvdw" in p:
            _set_spin_float(self.rvdw_spin, p["rvdw"])
        if "dispcorr" in p:
            _set_combo_ci(self.dispcorr_combo, p["dispcorr"])

        if "tcoupl" in p:
            _set_combo_ci(self.tcoupl_combo, p["tcoupl"])
        if "tc-grps" in p:
            self.tc_grps_edit.setText(p["tc-grps"])
        if "tau-t" in p:
            self.tau_t_edit.setText(p["tau-t"])
        if "ref-t" in p:
            self.ref_t_edit.setText(p["ref-t"])

        if "pcoupl" in p:
            _set_combo_ci(self.pcoupl_combo, p["pcoupl"])
        if "pcoupltype" in p:
            _set_combo_ci(self.pcoupltype_combo, p["pcoupltype"])
        if "tau-p" in p:
            self.tau_p_edit.setText(p["tau-p"])
        if "ref-p" in p:
            self.ref_p_edit.setText(p["ref-p"])
        if "compressibility" in p:
            self.compressibility_edit.setText(p["compressibility"])
        if "refcoord-scaling" in p:
            _set_combo_ci(self.refcoord_scaling_combo, p["refcoord-scaling"])

        if "gen-vel" in p:
            _set_combo_ci(self.gen_vel_combo, p["gen-vel"])
        if "gen-temp" in p:
            _set_spin_float(self.gen_temp_spin, p["gen-temp"])
        if "gen-seed" in p:
            _set_spin_int(self.gen_seed_spin, p["gen-seed"])
        if "constraints" in p:
            _set_combo_ci(self.constraints_combo, p["constraints"])
        if "constraint-algorithm" in p:
            _set_combo_ci(self.constraint_algorithm_combo, p["constraint-algorithm"])
        if "lincs-iter" in p:
            _set_spin_int(self.lincs_iter_spin, p["lincs-iter"])
        if "lincs-order" in p:
            _set_spin_int(self.lincs_order_spin, p["lincs-order"])
        if "continuation" in p:
            _set_combo_ci(self.continuation_combo, p["continuation"])

        if "annealing" in p:
            _set_combo_ci(self.annealing_combo, p["annealing"])
        if "annealing-npoints" in p:
            _set_spin_int(self.annealing_npoints_spin, p["annealing-npoints"])
        if "annealing-time" in p:
            self.annealing_time_edit.setText(p["annealing-time"])
        if "annealing-temp" in p:
            self.annealing_temp_edit.setText(p["annealing-temp"])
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
            if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                from gui.i18n import tr

                QMessageBox.critical(
                    self, tr("mdp_ed_load_failed"), tr("mdp_ed_load_err").format(err=e)
                )
            return False

    def save_to_file(self, filepath):
        tmp_path = None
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

            target_dir = os.path.dirname(os.path.abspath(filepath)) or "."
            fd, tmp_path = tempfile.mkstemp(prefix=".mdp_", suffix=".tmp", dir=target_dir)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
                f.flush()
            os.replace(tmp_path, filepath)
            tmp_path = None
            return True
        except Exception as e:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                from gui.i18n import tr

                QMessageBox.critical(
                    self, tr("mdp_ed_save_failed"), tr("mdp_ed_save_err").format(err=e)
                )
            return False
