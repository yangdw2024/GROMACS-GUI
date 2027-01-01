#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
高级 MDP 参数编辑器对话框
"""

import os

from gui.qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox,
    QSpinBox, QDoubleSpinBox, QFileDialog, QSplitter, QTabWidget, QPlainTextEdit, QDialog, QFormLayout
)


from gui.qt_compat import Qt


from gui.qt_compat import QFont


from gui.dialogs.mdp_codec_mixin import MdpCodecMixin
from gui.dialogs.mdp_templates_data import MDP_TEMPLATES as _DEFAULT_MDP_TEMPLATES
from gui.i18n import tr

_TEMPLATE_I18N_KEYS = {
    "EM-1 (最速下降法)": "mdp_tmpl_em1",
    "EM-2 (共轭梯度法)": "mdp_tmpl_em2",
    "NPT-1 (初始平衡)": "mdp_tmpl_npt1",
    "NPT-2 (进一步平衡, 2ns)": "mdp_tmpl_npt2",
    "MD (生产模拟, 10ns)": "mdp_tmpl_md",
    "SA溶剂蒸发 (10ps/轮)": "mdp_tmpl_sa",
    "evapDIO (删添加剂, 1ns)": "mdp_tmpl_evap_dio",
    "退火 (温度循环)": "mdp_tmpl_annealing",
    "MD2 (最终生产模拟)": "mdp_tmpl_md2",
}


# =============================================================================
# 高级MDP参数编辑器对话框
# =============================================================================
class MdpEditorDialog(MdpCodecMixin, QDialog):
    MDP_TEMPLATES = _DEFAULT_MDP_TEMPLATES

    def __init__(self, parent=None, mdp_content=""):
        super().__init__(parent)
        self.setWindowTitle(tr("mdp_ed_title"))
        self.resize(1100, 750)
        self._params = {}
        self._updating = False
        self._default_dir = ""
        self._create_ui()
        if mdp_content:
            self.parse_mdp(mdp_content)
        else:
            self._on_param_changed()

    def _create_ui(self):
        main_layout = QHBoxLayout(self)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        template_layout = QHBoxLayout()
        template_label = QLabel(tr("mdp_ed_template_label"))
        self.template_combo = QComboBox()
        self.template_combo.addItem(tr("mdp_ed_template_select"), "")
        for name in self.MDP_TEMPLATES.keys():
            i18n_key = _TEMPLATE_I18N_KEYS.get(name)
            display_name = tr(i18n_key, default=name) if i18n_key else name
            self.template_combo.addItem(display_name, name)
        self.template_combo.currentIndexChanged.connect(self._on_template_selected)
        template_layout.addWidget(template_label)
        template_layout.addWidget(self.template_combo, 1)
        left_layout.addLayout(template_layout)

        self.tab_widget = QTabWidget()
        self._create_run_tab()
        self._create_output_tab()
        self._create_nblist_tab()
        self._create_coulomb_tab()
        self._create_vdw_tab()
        self._create_tcoupl_tab()
        self._create_pcoupl_tab()
        self._create_genvel_tab()
        self._create_annealing_tab()
        left_layout.addWidget(self.tab_widget, 1)

        button_layout = QHBoxLayout()
        self.btn_load = QPushButton(tr("mdp_ed_btn_load"))
        self.btn_save = QPushButton(tr("mdp_ed_btn_save"))
        self.btn_reset = QPushButton(tr("mdp_ed_btn_reset"))
        self.btn_ok = QPushButton(tr("mdp_ed_btn_ok"))
        self.btn_cancel = QPushButton(tr("mdp_ed_btn_cancel"))
        self.btn_load.clicked.connect(self._on_load_file)
        self.btn_save.clicked.connect(self._on_save_file)
        self.btn_reset.clicked.connect(self._on_reset)
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel.clicked.connect(self.reject)
        button_layout.addWidget(self.btn_load)
        button_layout.addWidget(self.btn_save)
        button_layout.addStretch()
        button_layout.addWidget(self.btn_reset)
        button_layout.addWidget(self.btn_ok)
        button_layout.addWidget(self.btn_cancel)
        left_layout.addLayout(button_layout)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        preview_label = QLabel(tr("mdp_ed_preview_label"))
        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setFont(QFont("Consolas", 9))
        right_layout.addWidget(preview_label)
        right_layout.addWidget(self.preview_edit, 1)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([600, 500])
        main_layout.addWidget(splitter)

    def _create_run_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.integrator_combo = QComboBox()
        self.integrator_combo.addItems(["md", "steep", "cg", "sd", "bd", "md-vv", "md-vv-avek"])
        self.integrator_combo.currentIndexChanged.connect(self._on_param_changed)

        self.dt_spin = QDoubleSpinBox()
        self.dt_spin.setRange(0.0001, 10.0)
        self.dt_spin.setSingleStep(0.001)
        self.dt_spin.setDecimals(4)
        self.dt_spin.setValue(0.002)
        self.dt_spin.valueChanged.connect(self._on_param_changed)

        self.nsteps_spin = QSpinBox()
        self.nsteps_spin.setRange(0, 1000000000)
        self.nsteps_spin.setSingleStep(1000)
        self.nsteps_spin.setValue(50000)
        self.nsteps_spin.valueChanged.connect(self._on_param_changed)

        self.tinit_spin = QDoubleSpinBox()
        self.tinit_spin.setRange(0.0, 1000000.0)
        self.tinit_spin.setSingleStep(0.1)
        self.tinit_spin.setDecimals(3)
        self.tinit_spin.setValue(0.0)
        self.tinit_spin.valueChanged.connect(self._on_param_changed)

        self.emtol_spin = QDoubleSpinBox()
        self.emtol_spin.setRange(0.0, 100000.0)
        self.emtol_spin.setSingleStep(10.0)
        self.emtol_spin.setDecimals(1)
        self.emtol_spin.setValue(1000.0)
        self.emtol_spin.valueChanged.connect(self._on_param_changed)

        self.emstep_spin = QDoubleSpinBox()
        self.emstep_spin.setRange(0.0001, 1.0)
        self.emstep_spin.setSingleStep(0.001)
        self.emstep_spin.setDecimals(4)
        self.emstep_spin.setValue(0.01)
        self.emstep_spin.valueChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_integrator"), self.integrator_combo)
        layout.addRow(tr("mdp_ed_lbl_dt"), self.dt_spin)
        layout.addRow(tr("mdp_ed_lbl_nsteps"), self.nsteps_spin)
        layout.addRow(tr("mdp_ed_lbl_tinit"), self.tinit_spin)
        layout.addRow(tr("mdp_ed_lbl_emtol"), self.emtol_spin)
        layout.addRow(tr("mdp_ed_lbl_emstep"), self.emstep_spin)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_run"))

    def _create_output_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.nstxout_spin = self._create_int_spin(0, 1000000, 0)
        self.nstvout_spin = self._create_int_spin(0, 1000000, 0)
        self.nstfout_spin = self._create_int_spin(0, 1000000, 0)
        self.nstenergy_spin = self._create_int_spin(0, 1000000, 1000)
        self.nstlog_spin = self._create_int_spin(0, 1000000, 1000)
        self.nstcheckpoint_spin = self._create_int_spin(0, 1000000, 10000)
        self.nstxtcout_spin = self._create_int_spin(0, 1000000, 5000)
        self.xtc_precision_spin = self._create_int_spin(1, 100000, 1000)

        layout.addRow(tr("mdp_ed_lbl_nstxout"), self.nstxout_spin)
        layout.addRow(tr("mdp_ed_lbl_nstvout"), self.nstvout_spin)
        layout.addRow(tr("mdp_ed_lbl_nstfout"), self.nstfout_spin)
        layout.addRow(tr("mdp_ed_lbl_nstenergy"), self.nstenergy_spin)
        layout.addRow(tr("mdp_ed_lbl_nstlog"), self.nstlog_spin)
        layout.addRow(tr("mdp_ed_lbl_nstcheckpoint"), self.nstcheckpoint_spin)
        layout.addRow(tr("mdp_ed_lbl_nstxtcout"), self.nstxtcout_spin)
        layout.addRow(tr("mdp_ed_lbl_xtc_precision"), self.xtc_precision_spin)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_output"))

    def _create_int_spin(self, min_val, max_val, default):
        spin = QSpinBox()
        spin.setRange(min_val, max_val)
        spin.setSingleStep(100)
        spin.setValue(default)
        spin.valueChanged.connect(self._on_param_changed)
        return spin

    def _create_nblist_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.cutoff_scheme_combo = QComboBox()
        self.cutoff_scheme_combo.addItems(["Verlet", "group"])
        self.cutoff_scheme_combo.currentIndexChanged.connect(self._on_param_changed)

        self.nstlist_spin = QSpinBox()
        self.nstlist_spin.setRange(0, 1000)
        self.nstlist_spin.setSingleStep(1)
        self.nstlist_spin.setValue(10)
        self.nstlist_spin.valueChanged.connect(self._on_param_changed)

        self.ns_type_combo = QComboBox()
        self.ns_type_combo.addItems(["grid", "simple"])
        self.ns_type_combo.currentIndexChanged.connect(self._on_param_changed)

        self.rlist_spin = QDoubleSpinBox()
        self.rlist_spin.setRange(0.1, 10.0)
        self.rlist_spin.setSingleStep(0.1)
        self.rlist_spin.setDecimals(3)
        self.rlist_spin.setValue(1.0)
        self.rlist_spin.valueChanged.connect(self._on_param_changed)

        self.pbc_combo = QComboBox()
        self.pbc_combo.addItems(["xyz", "xy", "no"])
        self.pbc_combo.currentIndexChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_cutoff_scheme"), self.cutoff_scheme_combo)
        layout.addRow(tr("mdp_ed_lbl_nstlist"), self.nstlist_spin)
        layout.addRow(tr("mdp_ed_lbl_ns_type"), self.ns_type_combo)
        layout.addRow(tr("mdp_ed_lbl_rlist"), self.rlist_spin)
        layout.addRow(tr("mdp_ed_lbl_pbc"), self.pbc_combo)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_nblist"))

    def _create_coulomb_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.coulombtype_combo = QComboBox()
        self.coulombtype_combo.addItems([
            "PME", "Ewald", "Cut-off", "Reaction-Field",
            "Generalized-Reaction-Field", "Shift", "User", "PME-Switch", "PME-User"
        ])
        self.coulombtype_combo.currentIndexChanged.connect(self._on_param_changed)

        self.rcoulomb_spin = QDoubleSpinBox()
        self.rcoulomb_spin.setRange(0.1, 10.0)
        self.rcoulomb_spin.setSingleStep(0.1)
        self.rcoulomb_spin.setDecimals(3)
        self.rcoulomb_spin.setValue(1.0)
        self.rcoulomb_spin.valueChanged.connect(self._on_param_changed)

        self.pme_order_spin = QSpinBox()
        self.pme_order_spin.setRange(3, 12)
        self.pme_order_spin.setSingleStep(1)
        self.pme_order_spin.setValue(4)
        self.pme_order_spin.valueChanged.connect(self._on_param_changed)

        self.fourierspacing_spin = QDoubleSpinBox()
        self.fourierspacing_spin.setRange(0.01, 2.0)
        self.fourierspacing_spin.setSingleStep(0.01)
        self.fourierspacing_spin.setDecimals(3)
        self.fourierspacing_spin.setValue(0.16)
        self.fourierspacing_spin.valueChanged.connect(self._on_param_changed)

        self.ewald_rtol_spin = QDoubleSpinBox()
        self.ewald_rtol_spin.setRange(1e-9, 1e-2)
        self.ewald_rtol_spin.setSingleStep(1e-6)
        self.ewald_rtol_spin.setDecimals(8)
        self.ewald_rtol_spin.setValue(1e-5)
        self.ewald_rtol_spin.valueChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_coulombtype"), self.coulombtype_combo)
        layout.addRow(tr("mdp_ed_lbl_rcoulomb"), self.rcoulomb_spin)
        layout.addRow(tr("mdp_ed_lbl_pme_order"), self.pme_order_spin)
        layout.addRow(tr("mdp_ed_lbl_fourierspacing"), self.fourierspacing_spin)
        layout.addRow(tr("mdp_ed_lbl_ewald_rtol"), self.ewald_rtol_spin)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_coulomb"))

    def _create_vdw_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.vdw_type_combo = QComboBox()
        self.vdw_type_combo.addItems([
            "cut-off", "PME", "Shift", "Switch", "User",
            "Tabulated", "GB", "Not-allocated"
        ])
        self.vdw_type_combo.currentIndexChanged.connect(self._on_param_changed)

        self.rvdw_spin = QDoubleSpinBox()
        self.rvdw_spin.setRange(0.1, 10.0)
        self.rvdw_spin.setSingleStep(0.1)
        self.rvdw_spin.setDecimals(3)
        self.rvdw_spin.setValue(1.0)
        self.rvdw_spin.valueChanged.connect(self._on_param_changed)

        self.dispcorr_combo = QComboBox()
        self.dispcorr_combo.addItems(["no", "EnerPres", "Ener", "AllEner", "AllEnerPres"])
        self.dispcorr_combo.currentIndexChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_vdw_type"), self.vdw_type_combo)
        layout.addRow(tr("mdp_ed_lbl_rvdw"), self.rvdw_spin)
        layout.addRow(tr("mdp_ed_lbl_dispcorr"), self.dispcorr_combo)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_vdw"))

    def _create_tcoupl_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.tcoupl_combo = QComboBox()
        self.tcoupl_combo.addItems([
            "no", "berendsen", "nose-hoover", "V-rescale", "andersen", "andersen-massive"
        ])
        self.tcoupl_combo.currentIndexChanged.connect(self._on_param_changed)

        self.tc_grps_edit = QLineEdit("System")
        self.tc_grps_edit.textChanged.connect(self._on_param_changed)

        self.tau_t_edit = QLineEdit("0.1")
        self.tau_t_edit.textChanged.connect(self._on_param_changed)

        self.ref_t_edit = QLineEdit("300")
        self.ref_t_edit.textChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_tcoupl"), self.tcoupl_combo)
        layout.addRow(tr("mdp_ed_lbl_tc_grps"), self.tc_grps_edit)
        layout.addRow(tr("mdp_ed_lbl_tau_t"), self.tau_t_edit)
        layout.addRow(tr("mdp_ed_lbl_ref_t"), self.ref_t_edit)

        hint = QLabel(tr("mdp_ed_hint_multigroup"))
        hint.setStyleSheet("color: gray; font-size: 11px;")
        layout.addRow(hint)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_tcoupl"))

    def _create_pcoupl_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.pcoupl_combo = QComboBox()
        self.pcoupl_combo.addItems([
            "no", "Berendsen", "Parrinello-Rahman", "MTTK", "C-rescale"
        ])
        self.pcoupl_combo.currentIndexChanged.connect(self._on_param_changed)

        self.pcoupltype_combo = QComboBox()
        self.pcoupltype_combo.addItems([
            "isotropic", "semiisotropic", "anisotropic", "surface-tension"
        ])
        self.pcoupltype_combo.currentIndexChanged.connect(self._on_param_changed)

        self.tau_p_edit = QLineEdit("2.0")
        self.tau_p_edit.textChanged.connect(self._on_param_changed)

        self.ref_p_edit = QLineEdit("1.0")
        self.ref_p_edit.textChanged.connect(self._on_param_changed)

        self.compressibility_edit = QLineEdit("4.5e-5")
        self.compressibility_edit.textChanged.connect(self._on_param_changed)

        self.refcoord_scaling_combo = QComboBox()
        self.refcoord_scaling_combo.addItems(["no", "com", "all"])
        self.refcoord_scaling_combo.currentIndexChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_pcoupl"), self.pcoupl_combo)
        layout.addRow(tr("mdp_ed_lbl_pcoupltype"), self.pcoupltype_combo)
        layout.addRow(tr("mdp_ed_lbl_tau_p"), self.tau_p_edit)
        layout.addRow(tr("mdp_ed_lbl_ref_p"), self.ref_p_edit)
        layout.addRow(tr("mdp_ed_lbl_compressibility"), self.compressibility_edit)
        layout.addRow(tr("mdp_ed_lbl_refcoord_scaling"), self.refcoord_scaling_combo)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_pcoupl"))

    def _create_genvel_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.gen_vel_combo = QComboBox()
        self.gen_vel_combo.addItems(["no", "yes"])
        self.gen_vel_combo.currentIndexChanged.connect(self._on_param_changed)

        self.gen_temp_spin = QDoubleSpinBox()
        self.gen_temp_spin.setRange(0.0, 10000.0)
        self.gen_temp_spin.setSingleStep(10.0)
        self.gen_temp_spin.setDecimals(2)
        self.gen_temp_spin.setValue(300.0)
        self.gen_temp_spin.valueChanged.connect(self._on_param_changed)

        self.gen_seed_spin = QSpinBox()
        self.gen_seed_spin.setRange(-1, 2147483647)
        self.gen_seed_spin.setValue(-1)
        self.gen_seed_spin.valueChanged.connect(self._on_param_changed)

        self.constraints_combo = QComboBox()
        self.constraints_combo.addItems(["none", "h-bonds", "all-bonds", "h-angles", "all-angles"])
        self.constraints_combo.setCurrentText("h-bonds")
        self.constraints_combo.currentIndexChanged.connect(self._on_param_changed)

        self.constraint_algorithm_combo = QComboBox()
        self.constraint_algorithm_combo.addItems(["LINCS", "SHAKE"])
        self.constraint_algorithm_combo.currentIndexChanged.connect(self._on_param_changed)

        self.lincs_iter_spin = QSpinBox()
        self.lincs_iter_spin.setRange(1, 100)
        self.lincs_iter_spin.setValue(1)
        self.lincs_iter_spin.valueChanged.connect(self._on_param_changed)

        self.lincs_order_spin = QSpinBox()
        self.lincs_order_spin.setRange(1, 20)
        self.lincs_order_spin.setValue(4)
        self.lincs_order_spin.valueChanged.connect(self._on_param_changed)

        self.continuation_combo = QComboBox()
        self.continuation_combo.addItems(["no", "yes"])
        self.continuation_combo.currentIndexChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_gen_vel"), self.gen_vel_combo)
        layout.addRow(tr("mdp_ed_lbl_gen_temp"), self.gen_temp_spin)
        layout.addRow(tr("mdp_ed_lbl_gen_seed"), self.gen_seed_spin)
        layout.addRow(tr("mdp_ed_lbl_constraints"), self.constraints_combo)
        layout.addRow(tr("mdp_ed_lbl_constraint_algorithm"), self.constraint_algorithm_combo)
        layout.addRow(tr("mdp_ed_lbl_lincs_iter"), self.lincs_iter_spin)
        layout.addRow(tr("mdp_ed_lbl_lincs_order"), self.lincs_order_spin)
        layout.addRow(tr("mdp_ed_lbl_continuation"), self.continuation_combo)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_genvel"))

    def _create_annealing_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.annealing_combo = QComboBox()
        self.annealing_combo.addItems(["no", "single", "periodic"])
        self.annealing_combo.currentIndexChanged.connect(self._on_param_changed)

        self.annealing_npoints_spin = QSpinBox()
        self.annealing_npoints_spin.setRange(0, 100)
        self.annealing_npoints_spin.setValue(0)
        self.annealing_npoints_spin.valueChanged.connect(self._on_param_changed)

        self.annealing_time_edit = QLineEdit()
        self.annealing_time_edit.setPlaceholderText(tr("mdp_ed_ph_annealing_time"))
        self.annealing_time_edit.textChanged.connect(self._on_param_changed)

        self.annealing_temp_edit = QLineEdit()
        self.annealing_temp_edit.setPlaceholderText(tr("mdp_ed_ph_annealing_temp"))
        self.annealing_temp_edit.textChanged.connect(self._on_param_changed)

        self.energygrps_edit = QLineEdit()
        self.energygrps_edit.setPlaceholderText(tr("mdp_ed_ph_energygrps"))
        self.energygrps_edit.textChanged.connect(self._on_param_changed)

        layout.addRow(tr("mdp_ed_lbl_annealing"), self.annealing_combo)
        layout.addRow(tr("mdp_ed_lbl_annealing_npoints"), self.annealing_npoints_spin)
        layout.addRow(tr("mdp_ed_lbl_annealing_time"), self.annealing_time_edit)
        layout.addRow(tr("mdp_ed_lbl_annealing_temp"), self.annealing_temp_edit)
        layout.addRow(tr("mdp_ed_lbl_energygrps"), self.energygrps_edit)

        self.tab_widget.addTab(tab, tr("mdp_ed_tab_annealing"))

    def _on_param_changed(self):
        if self._updating:
            return
        self._update_preview()

    def _update_preview(self):
        mdp_text = self.generate_mdp()
        self.preview_edit.setPlainText(mdp_text)


    def _on_load_file(self):
        start_dir = self._default_dir if self._default_dir else ""
        filepath, _ = QFileDialog.getOpenFileName(
            self, tr("mdp_ed_dlg_open_title"), start_dir, tr("mdp_ed_dlg_filter")
        )
        if filepath:
            self.load_from_file(filepath)

    def _on_save_file(self):
        start_dir = os.path.join(self._default_dir, "untitled.mdp") if self._default_dir else "untitled.mdp"
        filepath, _ = QFileDialog.getSaveFileName(
            self, tr("mdp_ed_dlg_save_title"), start_dir, tr("mdp_ed_dlg_filter")
        )
        if filepath:
            self.save_to_file(filepath)

    def _reset_param_widgets(self):
        """Reset all MDP parameter widgets to defaults without altering template_combo."""
        self.integrator_combo.setCurrentIndex(0)
        self.dt_spin.setValue(0.002)
        self.nsteps_spin.setValue(50000)
        self.tinit_spin.setValue(0.0)
        self.emtol_spin.setValue(1000.0)
        self.emstep_spin.setValue(0.01)
        self.nstxout_spin.setValue(0)
        self.nstvout_spin.setValue(0)
        self.nstfout_spin.setValue(0)
        self.nstenergy_spin.setValue(1000)
        self.nstlog_spin.setValue(1000)
        self.nstcheckpoint_spin.setValue(10000)
        self.nstxtcout_spin.setValue(5000)
        self.xtc_precision_spin.setValue(1000)
        self.cutoff_scheme_combo.setCurrentIndex(0)
        self.nstlist_spin.setValue(10)
        self.ns_type_combo.setCurrentIndex(0)
        self.rlist_spin.setValue(1.0)
        self.pbc_combo.setCurrentIndex(0)
        self.coulombtype_combo.setCurrentIndex(0)
        self.rcoulomb_spin.setValue(1.0)
        self.pme_order_spin.setValue(4)
        self.fourierspacing_spin.setValue(0.16)
        self.ewald_rtol_spin.setValue(1e-5)
        self.vdw_type_combo.setCurrentIndex(0)
        self.rvdw_spin.setValue(1.0)
        self.dispcorr_combo.setCurrentIndex(0)
        self.tcoupl_combo.setCurrentIndex(0)
        self.tc_grps_edit.setText("System")
        self.tau_t_edit.setText("0.1")
        self.ref_t_edit.setText("300")
        self.pcoupl_combo.setCurrentIndex(0)
        self.pcoupltype_combo.setCurrentIndex(0)
        self.tau_p_edit.setText("2.0")
        self.ref_p_edit.setText("1.0")
        self.compressibility_edit.setText("4.5e-5")
        self.refcoord_scaling_combo.setCurrentIndex(0)
        self.gen_vel_combo.setCurrentIndex(0)
        self.gen_temp_spin.setValue(300.0)
        self.gen_seed_spin.setValue(-1)
        self.constraints_combo.setCurrentText("h-bonds")
        self.constraint_algorithm_combo.setCurrentIndex(0)
        self.lincs_iter_spin.setValue(1)
        self.lincs_order_spin.setValue(4)
        self.continuation_combo.setCurrentIndex(0)
        self.annealing_combo.setCurrentIndex(0)
        self.annealing_npoints_spin.setValue(0)
        self.annealing_time_edit.clear()
        self.annealing_temp_edit.clear()
        self.energygrps_edit.clear()

    def _on_reset(self):
        self._updating = True
        self._reset_param_widgets()
        self.template_combo.setCurrentIndex(0)
        self._updating = False
        self._update_preview()

    def _on_template_selected(self, index):
        if index <= 0:
            return
        template_name = self.template_combo.itemData(index) or self.template_combo.itemText(index)
        if template_name in self.MDP_TEMPLATES:
            template = self.MDP_TEMPLATES[template_name]
            mdp_lines = []
            for key, value in template.items():
                mdp_lines.append(f"{key} = {value}")
            self._updating = True
            self._reset_param_widgets()
            self.parse_mdp("\n".join(mdp_lines))

    def get_mdp_content(self):
        return self.generate_mdp()

    def set_default_dir(self, dirpath):
        self._default_dir = dirpath
