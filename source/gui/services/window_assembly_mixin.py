# -*- coding: utf-8 -*-
"""Tab instantiation, attribute alias wiring, and service delegation mixin for GromacsGUI."""

from pathlib import Path

from gui.qt_compat import QColor
from gui.qt_compat import QApplication, QGroupBox, QLabel, QPushButton
from gui.i18n import set_language as i18n_set_language, tr
from gui.themes import build_palette, build_shell_stylesheet, get_theme_tokens, list_themes

from gui.tabs.advanced_tab import AdvancedTab
from gui.tabs.analysis_tab import AnalysisTab
from gui.tabs.md_tab import MdTab
from gui.tabs.mmpbsa_tab import MmpbsaTab
from gui.tabs.script_tab import ScriptTab
from gui.tabs.structure_tab import StructureTab
from gui.tabs.trajectory_tab import TrajectoryTab


class WindowAssemblyMixin:
    def create_md_tab(self):
        tab = MdTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            get_mdrun_extra=lambda is_em=False: self._get_mdrun_extra(is_em=is_em),
            get_sys_cpu_cores=lambda: self.sys_cpu_cores,
            get_sys_gpu_info=lambda: self.sys_gpu_info,
            open_mdp_editor=self.open_mdp_editor,
            get_last_grompp_warnings=lambda: getattr(self, "_last_grompp_warnings", []),
            get_engine_backend=lambda: self.get_engine_backend() if hasattr(self, "get_engine_backend") else "gromacs",
            get_dynamol_path=lambda: self.get_dynamol_path() if hasattr(self, "get_dynamol_path") else "",
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "md_ff", "md_water", "md_box_type", "md_box_size_mode",
            "md_box_size", "md_box_a", "md_box_x", "md_box_y", "md_box_z",
            "md_angle_alpha", "md_angle_beta", "md_angle_gamma", "md_princ",
            "md_ion_conc", "md_temp", "md_pressure", "md_dt", "md_nsteps",
            "md_engine", "md_nt", "md_maxwarn", "md_pdb",
            "lbl_ff", "lbl_water", "lbl_box_type", "lbl_box_size", "lbl_box_a",
            "lbl_box_x", "lbl_box_y", "lbl_box_z",
            "lbl_angle_alpha", "lbl_angle_beta", "lbl_angle_gamma",
            "lbl_ion", "lbl_pdb",
            "use_existing_top", "skip_solvate", "skip_genion", "skip_editconf",
            "md_step_btns", "step1_widget", "step1_existing",
            "se_gro_edit", "se_top_edit", "se_run_btn",
            "evap_mode", "evap_gro_edit", "evap_top_edit", "evap_mdp_edit",
            "evap_resname", "evap_atoms_per_mol", "evap_source",
            "evap_label_delete", "evap_delete_num", "evap_label_loops",
            "evap_loops", "evap_prefix", "evap_restart_check",
            "evap_start_loop_label", "evap_start_loop", "evap_run_btn",
            "load_demo02_btn", "demo02_status_lbl", "sa_status_lbl",
            "anneal_gro_edit", "anneal_top_edit", "anneal_prefix",
            "anneal_mode", "anneal_table", "anneal_run_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_advanced_tab(self):
        tab = AdvancedTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            get_mdrun_extra=lambda: self._get_mdrun_extra(),
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "umb_tpr", "umb_xtc", "umb_pull_coord", "umb_pull_group1",
            "umb_pull_group2", "umb_pull_force", "umb_pull_start",
            "umb_pull_end", "umb_pull_nwindows", "umb_run_btn",
            "wham_files", "wham_temp", "wham_out", "wham_run_btn",
            "meta_tpr", "meta_plumed", "meta_biasfactor", "meta_height",
            "meta_sigma", "meta_gen_btn", "meta_run_btn",
            "abf_tpr", "abf_plumed", "abf_min", "abf_max", "abf_nbins",
            "abf_gen_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_analysis_tab(self):
        tab = AnalysisTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "ana_input_xtc", "ana_input_tpr", "ana_input_gro",
            "ana_input_edr", "ana_index", "ana_b", "ana_e", "ana_dt",
            "analysis_widgets", "file_check_btn", "file_status_btn",
            "ndx_gen_type", "ndx_gen_nmol", "ndx_gen_natom", "ndx_gen_offset",
            "ndx_gen_table", "ndx_gen_output",
            "ndx_add_row_btn", "ndx_del_row_btn", "ndx_clear_btn",
            "ndx_load_def_btn", "ndx_gen_btn",
            "rdf_frag_ndx_input", "rdf_frag_ref", "rdf_frag_sel",
            "rdf_frag_seltype", "rdf_frag_bin", "rdf_frag_b", "rdf_frag_e",
            "rdf_frag_outdir", "rdf_frag_run_btn",
            "pairdist_ref", "pairdist_sel", "pairdist_type", "pairdist_out",
            "pairdist_run_btn",
            "plot_input", "plot_type", "plot_xlabel", "plot_ylabel",
            "plot_title", "plot_output", "plot_dpi", "plot_run_btn",
            "ed_terms", "ed_output", "ed_range", "ed_run_btn",
            "batch_table", "batch_flow", "batch_add_btn", "batch_del_btn",
            "batch_clear_btn", "batch_load_dir_btn", "batch_run_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_trajectory_tab(self):
        tab = TrajectoryTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "traj_input", "traj_tpr", "traj_index", "prep_pbc", "prep_center",
            "prep_fit", "prep_fit_ref", "prep_b", "prep_e", "prep_dt",
            "prep_output", "prep_run_btn", "traj_widgets",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_structure_tab(self):
        tab = StructureTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            get_md_ff=lambda: self.md_ff.currentText() if hasattr(self, "md_ff") else "",
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        self.struc_input = tab.struc_input
        self.struc_index = tab.struc_index
        self.struc_widgets = tab.struc_widgets
        return tab

    def create_mmpbsa_tab(self):
        tab = MmpbsaTab(get_work_dir=self._get_work_dir, parent=self)
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "mmpbsa_tpr", "mmpbsa_xtc", "mmpbsa_index", "mmpbsa_top",
            "mmpbsa_start", "mmpbsa_end", "mmpbsa_interval", "mmpbsa_nt",
            "mmpbsa_fmt", "mmpbsa_width", "mmpbsa_height",
            "mmpbsa_rec_group", "mmpbsa_lig_group", "mmpbsa_traj_dt",
            "mmpbsa_scan_ndx_btn", "mmpbsa_run_btn",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab

    def create_script_tab(self):
        tab = ScriptTab(
            get_work_dir=self._get_work_dir,
            get_gmx_path=lambda: self.gmx_path,
            parent=self,
        )
        tab.run_requested.connect(self.run_command)
        tab.log_requested.connect(self.add_log)

        for attr in (
            "script_type", "script_edit", "script_save_btn",
            "script_load_btn", "script_clear_btn", "script_run_btn",
            "custom_tmpl_btns",
        ):
            setattr(self, attr, getattr(tab, attr))
        return tab


    # 系统诊断、清理与版本管理委托
    # -------------------------------------------------------------------------
    def _log_system_info(self):
        self._maintenance_service.log_system_info()

    def _on_open_log_dir(self):
        self._maintenance_service.on_open_log_dir()

    def _on_open_update_packages(self):
        self._maintenance_service.on_open_update_packages()

    def _on_version_management(self):
        self._maintenance_service.on_version_management()

    def _refresh_version_list(self):
        self._maintenance_service.refresh_version_list()

    def _on_show_all_versions_changed(self, state):
        self._maintenance_service.on_show_all_versions_changed(state)

    def _on_version_changed(self, index):
        self._maintenance_service.on_version_changed(index)

    def _browse_gmx_exe(self):
        self._maintenance_service.browse_gmx_exe()

    def _on_gpu_diagnose(self):
        self._maintenance_service.on_gpu_diagnose()

    def _on_system_cleanup(self):
        self._maintenance_service.on_system_cleanup()

    def show_version(self):
        self._maintenance_service.show_version()

    # -------------------------------------------------------------------------
    # 配置与弹窗管理委托
    # -------------------------------------------------------------------------
    def _load_persistent_config(self):
        self._config_service.load_persistent_config()

    def _save_persistent_config(self):
        self._config_service.save_persistent_config()

    def open_monitor(self):
        self._config_service.open_monitor()

    def open_mdp_editor(self, mdp_type="md"):
        self._config_service.open_mdp_editor(mdp_type)

    def save_config(self):
        self._config_service.save_config()

    def load_config(self):
        self._config_service.load_config()

    # -------------------------------------------------------------------------
    # 任务调度与安全预检委托
    # -------------------------------------------------------------------------
    def global_pre_check(self, check_type: str = "run") -> bool:
        return self._task_coordinator.global_pre_check(check_type)

    def _get_mdrun_extra(self, is_em=False):
        return self._task_coordinator.get_mdrun_extra(is_em=is_em)

    def _set_running_state(self, running):
        self._task_coordinator.set_running_state(running)

    def run_command(self, cmd, work_dir, step_name="", stdin_input=None):
        self._task_coordinator.run_command(cmd, work_dir, step_name=step_name, stdin_input=stdin_input)

    def on_step_finished(self, step_name, success):
        self._task_coordinator.on_step_finished(step_name, success)

    def on_finished(self, success):
        self._task_coordinator.on_finished(success)

    def _run_error_diagnosis(self):
        self._task_coordinator.run_error_diagnosis()

    def _show_diagnosis_dialog(self):
        self._task_coordinator.show_diagnosis_dialog()

    def show_error_diagnosis(self):
        self._task_coordinator.show_error_diagnosis()

    def stop_run(self):
        self._task_coordinator.stop_run()

    # -------------------------------------------------------------------------
    # 七大功能页面方法兼容转发
    # -------------------------------------------------------------------------
    def _on_box_size_mode_changed(self, text):
        if hasattr(self, "md_tab"):
            self.md_tab._on_box_size_mode_changed(text)

    def _on_box_type_changed(self, text):
        if hasattr(self, "md_tab"):
            self.md_tab._on_box_type_changed(text)

    def _get_box_params(self):
        return self.md_tab._get_box_params() if hasattr(self, "md_tab") else []

    def _on_use_existing_toggled(self, checked):
        if hasattr(self, "md_tab"):
            self.md_tab._on_use_existing_toggled(checked)

    def _on_skip_toggled(self, checked):
        if hasattr(self, "md_tab"):
            self.md_tab._on_skip_toggled(checked)

    def _update_skip_steps_visibility(self):
        if hasattr(self, "md_tab"):
            self.md_tab._update_skip_steps_visibility()

    def run_md_step(self, step_key):
        if hasattr(self, "md_tab"):
            self.md_tab.run_md_step(step_key)

    def run_evap_step(self):
        if hasattr(self, "md_tab"):
            self.md_tab.run_evap_step()

    def _reset_anneal_curve(self):
        if hasattr(self, "md_tab"):
            self.md_tab._reset_anneal_curve()

    def run_anneal_step(self):
        if hasattr(self, "md_tab"):
            self.md_tab.run_anneal_step()

    def run_all_md(self):
        if hasattr(self, "md_tab"):
            self.md_tab.run_all_md()

    def _get_full_mdp_template(self, mdp_type):
        return self.md_tab._get_full_mdp_template(mdp_type) if hasattr(self, "md_tab") else ""

    def generate_mdp_template(self, mdp_type):
        if hasattr(self, "md_tab"):
            self.md_tab.generate_mdp_template(mdp_type)

    def generate_umbrella_mdp(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.generate_umbrella_mdp()

    def run_wham(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.run_wham()

    def generate_plumed_meta(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.generate_plumed_meta()

    def run_metadynamics(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.run_metadynamics()

    def generate_plumed_abf(self):
        if hasattr(self, "advanced_tab"):
            self.advanced_tab.generate_plumed_abf()


    def run_trajectory_tool(self, key):
        if hasattr(self, "traj_tab"):
            self.traj_tab.run_trajectory_tool(key)

    def run_structure_tool(self, key):
        if hasattr(self, "struc_tab"):
            self.struc_tab.run_structure_tool(key)

    def run_mmpbsa(self):
        if hasattr(self, "mmpbsa_tab"):
            self.mmpbsa_tab.run_mmpbsa()

    def _apply_custom_template(self, template):
        if hasattr(self, "script_tab"):
            self.script_tab.apply_custom_template(template)

    def _on_manage_templates(self):
        if hasattr(self, "script_tab"):
            self.script_tab.manage_templates()

    def _load_script_template(self, key):
        if hasattr(self, "script_tab"):
            self.script_tab.load_script_template(key)

    def _save_script(self):
        if hasattr(self, "script_tab"):
            self.script_tab.save_script()

    def _load_script(self):
        if hasattr(self, "script_tab"):
            self.script_tab.load_script()

    def run_script(self):
        if hasattr(self, "script_tab"):
            self.script_tab.run_script()

    def _setup_log_colors(self, is_dark: bool = True):
        if is_dark:
            self._color_info = QColor("#7DD3FC")
            self._color_success = QColor("#6EE7B7")
            self._color_warning = QColor("#FCD34D")
            self._color_error = QColor("#FDA4AF")
            self._color_cmd = QColor("#C4B5FD")
            self._color_default = QColor("#CBD5E1")
        else:
            self._color_info = QColor("#0369A1")
            self._color_success = QColor("#047857")
            self._color_warning = QColor("#B45309")
            self._color_error = QColor("#BE123C")
            self._color_cmd = QColor("#6D28D9")
            self._color_default = QColor("#334155")

    def toggle_language(self):
        from gui.i18n import get_language as i18n_get_language
        new_lang = "en" if i18n_get_language() == "zh" else "zh"
        self.set_language(new_lang)

    def set_language(self, lang: str):
        active_lang = i18n_set_language(lang)
        self.current_lang = active_lang
        self.retranslate_ui(active_lang)

    def retranslate_ui(self, lang: str):
        self.brand_sub_label.setText(tr("brand_subtitle", lang=lang))
        self.run_all_btn.setText(tr("run_all", lang=lang))
        self.stop_btn.setText(tr("stop", lang=lang))
        self.mdp_editor_btn.setText(tr("mdp_editor", lang=lang))
        self.monitor_btn.setText(tr("monitor", lang=lang))
        self.save_config_btn.setText(tr("save", lang=lang))
        self.load_config_btn.setText(tr("load", lang=lang))
        self.more_tools_btn.setText(tr("more", lang=lang))
        active_tokens = get_theme_tokens(getattr(self, "current_theme", "dark"))
        if active_tokens.get("is_dark", True):
            self.theme_btn.setText(tr("theme_to_light", lang=lang))
        else:
            self.theme_btn.setText(tr("theme_to_dark", lang=lang))
        if hasattr(self, "theme_menu"):
            self.theme_menu.setTitle(tr("theme_menu_title", lang=lang))
            for t_key, t_tokens in list_themes():
                act = getattr(self, "theme_actions", {}).get(t_key)
                if act:
                    act.setText(t_tokens["label_en"] if lang == "en" else t_tokens["label_zh"])
        if getattr(self, "ui_layout_mode", "modern") == "modern":
            self.layout_mode_btn.setText(tr("layout_to_classic", lang=lang))
        else:
            self.layout_mode_btn.setText(tr("layout_to_modern", lang=lang))
        self.lang_btn.setText(tr("lang_switch_btn", lang=lang))
        self.lang_btn.setToolTip(tr("lang_tooltip", lang=lang))

        # 顶栏提示 / 更多菜单项 / 系统抽屉标签（Sprint 2: 消灭英文模式下的半中半英）
        for btn, key in (
            (self.run_all_btn, "tip_run_all"), (self.stop_btn, "tip_stop"),
            (self.mdp_editor_btn, "tip_mdp_editor"), (self.monitor_btn, "tip_monitor"),
            (self.save_config_btn, "tip_save"), (self.load_config_btn, "tip_load"),
            (self.theme_btn, "tip_theme"), (self.more_tools_btn, "tip_more"),
            (self.layout_mode_btn, "tip_layout_mode"),
        ):
            btn.setToolTip(tr(key, lang=lang))
        for key, action in getattr(self, "more_menu_actions", {}).items():
            action.setText(tr(key, lang=lang))
        self.engine_backend_combo.setToolTip(tr("tip_engine_combo", lang=lang))
        self.gmx_browse_btn.setToolTip(tr("tip_gmx_browse", lang=lang))
        self.ver_badge_btn.setToolTip(tr("tip_ver_badge", lang=lang))
        self.gpu_badge_btn.setToolTip(tr("tip_gpu_badge", lang=lang))
        self.lbl_engine_row.setText(tr("lbl_engine", lang=lang))
        self.lbl_kernel_row.setText(tr("kernel_version", lang=lang))
        if hasattr(self, "ver_combo"):
            zh_nd = tr("gmx_not_detected_full", lang="zh")
            en_nd = tr("gmx_not_detected_full", lang="en")
            target_nd = tr("gmx_not_detected_full", lang=lang)
            for idx in range(self.ver_combo.count()):
                if self.ver_combo.itemText(idx) in (zh_nd, en_nd):
                    self.ver_combo.setItemText(idx, target_nd)
            if getattr(self, "gmx_version_label", "") in (zh_nd, en_nd):
                self.gmx_version_label = target_nd
        self.lbl_nt_row.setText(tr("threads_label", lang=lang))
        self.cfg_nt.setSuffix(" " + tr("unit_cores", lang=lang))
        self.cfg_mem_label.setText(tr("lbl_total_mem", lang=lang).format(gb=self.sys_memory_gb))
        self.lbl_gpu_id.setText(tr("lbl_gpu_id", lang=lang))

        self.lbl_workdir_title.setText(tr("workdir_label", lang=lang))
        self.path_edit.setPlaceholderText(tr("workdir_placeholder", lang=lang))
        self.browse_btn.setText(tr("browse", lang=lang))

        self.gmx_browse_btn.setText(tr("browse", lang=lang))
        self.show_all_versions_cb.setText(tr("show_all_versions", lang=lang))
        self.version_mgmt_btn.setText(tr("version_mgmt", lang=lang))
        self.open_update_pkg_btn.setText(tr("update_pkg", lang=lang))
        self.cfg_mem_limit.setText(tr("mem_limit", lang=lang))
        self.cfg_gpu.setText(tr("enable_gpu", lang=lang))
        self.cfg_gpu_auto.setText(tr("auto_mode", lang=lang))
        self.gpu_diagnose_btn.setText(tr("gpu_diag", lang=lang))

        for group_key, sec_lbl in getattr(self, "nav_section_labels", []):
            sec_lbl.setText(tr(group_key, lang=lang))
        for tab_idx, btn in getattr(self, "nav_buttons", []):
            key = btn.property("i18n_key")
            if key:
                btn.setText(tr(key, lang=lang))
            tip_key = btn.property("i18n_tip_key")
            if tip_key:
                btn.setToolTip(tr(tip_key, lang=lang))
            if hasattr(self, "tab_widget") and 0 <= tab_idx < self.tab_widget.count():
                self.tab_widget.setTabText(tab_idx, tr(key, lang=lang).replace(" · ", ": "))

        if hasattr(self, "sys_sec_lbl"):
            self.sys_sec_lbl.setText(tr("nav_group_sys", lang=lang))
        self.cleanup_btn.setText(tr("sys_cleanup", lang=lang))
        self.cleanup_btn.setToolTip(tr("nav_tip_cleanup", lang=lang))
        self.log_btn.setText(tr("log_dir", lang=lang))
        self.log_btn.setToolTip(tr("nav_tip_log", lang=lang))
        self.version_btn.setText(tr("about_ver", lang=lang))
        self.version_btn.setToolTip(tr("nav_tip_version", lang=lang))
        if hasattr(self, "viewport_nav_btn"):
            self.viewport_nav_btn.setText(tr("nav_viewport_btn", lang=lang))
            self.viewport_nav_btn.setToolTip(tr("nav_tip_viewport", lang=lang))

        if hasattr(self, "console_title_lbl"):
            self.console_title_lbl.setText(tr("terminal_title", lang=lang))
        self.diagnosis_btn.setText(tr("diag_btn", lang=lang))
        self.diagnosis_btn.setToolTip(tr("tip_diagnosis", lang=lang))
        self.clear_log_btn.setText(tr("clear_btn", lang=lang))
        self.export_log_btn.setText(tr("export_btn", lang=lang))
        if hasattr(self, "toggle_console_btn"):
            self.toggle_console_btn.setText(
                tr("collapse_btn", lang=lang) if getattr(self, "console_expanded", True) else tr("expand_btn", lang=lang)
            )
            self.toggle_console_btn.setToolTip(tr("tip_toggle_console", lang=lang))
        if getattr(self, "ui_layout_mode", "modern") == "modern":
            self.statusBar().showMessage(tr("status_ready_modern", lang=lang))
        else:
            self.statusBar().showMessage(tr("status_ready_classic", lang=lang))

        for tab_attr in ["md_tab", "struc_tab", "advanced_tab", "traj_tab", "analysis_tab", "mmpbsa_tab", "script_tab"]:
            tab_obj = getattr(self, tab_attr, None)
            if tab_obj and hasattr(tab_obj, "retranslate_ui"):
                tab_obj.retranslate_ui(lang)

        # 级联刷新外挂式 3D 视口插件（标题 / 下拉项 / 按钮 / 帧标签 / IPC 状态栏）
        if getattr(self, "viewport_dock", None) is not None and hasattr(self.viewport_dock, "retranslate_ui"):
            self.viewport_dock.retranslate_ui(lang)

        self._adapt_responsive_topbar(self.width())

    def apply_theme(self, theme_name: str):
        tokens = get_theme_tokens(theme_name)
        resolved = tokens["name"]
        self.current_theme = resolved
        if tokens.get("is_dark", True):
            self._last_dark_theme = resolved
            if hasattr(self, "theme_btn"):
                self.theme_btn.setText(tr("theme_to_light"))
        else:
            self._last_light_theme = resolved
            if hasattr(self, "theme_btn"):
                self.theme_btn.setText(tr("theme_to_dark"))
        app = QApplication.instance()
        if app is not None:
            app.setPalette(build_palette(tokens))
            app.setStyleSheet(build_shell_stylesheet(tokens))
        self._setup_log_colors(is_dark=bool(tokens.get("is_dark", True)))
        for t_key, act in getattr(self, "theme_actions", {}).items():
            act.setChecked(t_key == resolved)
        self._repolish_all()

    def toggle_theme(self):
        current_tokens = get_theme_tokens(getattr(self, "current_theme", "dark"))
        if current_tokens.get("is_dark", True):
            self.apply_theme(getattr(self, "_last_light_theme", "light"))
        else:
            self.apply_theme(getattr(self, "_last_dark_theme", "dark"))

    def _apply_dark_theme(self):
        self.apply_theme("dark")

    def _apply_light_theme(self):
        self.apply_theme("light")

    def _update_groupbox_styles_dark(self):
        self._repolish_all()

    def _update_groupbox_styles_light(self):
        self._repolish_all()

    def _repolish_all(self):
        app = QApplication.instance()
        if app:
            style = app.style()
            for w in self.findChildren(QGroupBox) + self.findChildren(QLabel) + self.findChildren(QPushButton):
                style.unpolish(w)
                style.polish(w)

    # -------------------------------------------------------------------------
    # 日志操作与通用文件选择
    # -------------------------------------------------------------------------

    # -------------------------------------------------------------------------
    # 外挂式实时同步 3D 视口插件联动 (v4.4.4)
    # -------------------------------------------------------------------------
    def _wire_viewport_sa_bindings(self):
        if not hasattr(self, "md_tab"):
            return
        self.md_tab.evap_delete_num.valueChanged.connect(lambda _v: self._sync_sa_to_viewport())
        self.md_tab.evap_atoms_per_mol.valueChanged.connect(lambda _v: self._sync_sa_to_viewport())
        self.md_tab.evap_resname.textChanged.connect(lambda _s: self._sync_sa_to_viewport())
        self.md_tab.evap_source.currentIndexChanged.connect(lambda _i: self._sync_sa_to_viewport())
        self.md_tab.evap_mode.currentIndexChanged.connect(lambda _i: self._sync_sa_to_viewport())

    def _resolve_sa_mode_token(self) -> str:
        if not hasattr(self, "md_tab"):
            return "z_top"
        data = self.md_tab.evap_source.currentData()
        if isinstance(data, str) and data in {"z_top", "z_bottom", "top", "bottom"}:
            return data
        return "z_top"

    def _sync_sa_to_viewport(self):
        if not hasattr(self, "viewport_dock") or not hasattr(self, "md_tab"):
            return
        self.viewport_dock.sync_sa_parameters(
            resname=self.md_tab.evap_resname.text(),
            atoms_per_mol=self.md_tab.evap_atoms_per_mol.value(),
            delete_num=self.md_tab.evap_delete_num.value(),
            mode=self._resolve_sa_mode_token(),
        )

    def _on_viewport_sa_delete_synced(self, new_count: int):
        if hasattr(self, "md_tab"):
            try:
                parsed = int(new_count)
            except (TypeError, ValueError):
                return
            spin = self.md_tab.evap_delete_num
            spin.blockSignals(True)
            try:
                spin.setValue(max(spin.minimum(), min(spin.maximum(), parsed)))
            finally:
                spin.blockSignals(False)

    def _on_workdir_text_changed(self, text: str):
        if hasattr(self, "viewport_dock") and (not self.viewport_dock.isHidden()) and (text or "").strip():
            self.viewport_dock.refresh_from_workdir()

    def toggle_viewport_dock(self, force_visible=None):
        if not hasattr(self, "viewport_dock"):
            return
        target = self.viewport_dock.isHidden() if force_visible is None else bool(force_visible)
        self.viewport_dock.setVisible(target)
        if hasattr(self, "viewport_toggle_action"):
            self.viewport_toggle_action.setChecked(target)
        if target:
            self.viewport_dock.ensure_ipc_started()
            self._sync_sa_to_viewport()
            self.viewport_dock.refresh_from_workdir()
            total_w = max(700, self.work_viewport_splitter.width())
            self.work_viewport_splitter.setSizes([int(total_w * 0.58), int(total_w * 0.42)])

    def export_hpc_bundle(self):
        from gui.qt_compat import QFileDialog, QMessageBox
        from simulation.hpc_bundle import HpcJobConfig, compile_reproducible_hpc_bundle
        wd = self._get_work_dir()
        if not wd:
            return
        default_zip = str(Path(wd) / "gmx_opv_hpc_bundle.zip")
        out_zip, _ = QFileDialog.getSaveFileName(
            self, tr("hpc_bundle_save_title"), default_zip, "ZIP Archive (*.zip)"
        )
        if not out_zip:
            return
        nt = self.cfg_nt.value() if hasattr(self, "cfg_nt") else 8
        gpus = 1 if (hasattr(self, "cfg_gpu") and self.cfg_gpu.isChecked()) else 0
        cfg = HpcJobConfig(cpus_per_task=nt, gpus_per_node=gpus)
        try:
            res = compile_reproducible_hpc_bundle(work_dir=wd, output_zip=out_zip, job_config=cfg)
        except Exception as exc:
            err = str(exc)
            self.add_log(tr("hpc_bundle_blocked_log").format(err=err), "error")
            QMessageBox.warning(self, tr("hpc_bundle_blocked_title"), err)
            return
        if res.get("status") == "OK":
            bundle_zip = res["bundle_zip"]
            self.add_log(
                tr("hpc_bundle_ok_log").format(count=len(res.get("files", [])), path=bundle_zip),
                "success",
            )
            QMessageBox.information(
                self,
                tr("hpc_bundle_ok_title"),
                tr("hpc_bundle_ok_msg").format(path=bundle_zip),
            )
        else:
            err = str(res.get("error"))
            self.add_log(tr("hpc_bundle_blocked_log").format(err=err), "error")
            QMessageBox.warning(self, tr("hpc_bundle_blocked_title"), err)
