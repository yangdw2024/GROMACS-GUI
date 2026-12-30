# -*- coding: utf-8 -*-
"""Step 1-12 card builders, box geometry, and topology reuse state machine for MdTab.

所有卡片文案均通过 i18n 键驱动（``STEP_CARD_I18N``），构造时按当前语言渲染，
``retranslate_ui()`` 时逐卡刷新标题 / 描述 / 字段标签 / 浏览按钮 / 运行按钮；
``md_step_btns[key]["labels"]`` 始终保存中文规范标签，供配置持久化与命令拼装稳定引用。
"""

import logging

from gui.i18n import tr, fill_box_type_combo
from gui.qt_compat import (
    QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QDoubleSpinBox, QGroupBox, QCheckBox
)

_LOGGER = logging.getLogger(__name__)

# Step 卡片 i18n 注册表：键 = md_step_btns 的步骤键；labels 键序必须与卡片字段顺序严格一致
STEP_CARD_I18N = {
    "Step 1": (
        "md_step1_title", "md_step1_desc",
        ["md_lbl_pdb_in", "md_lbl_gro_out", "md_lbl_top_out", "md_lbl_itp_posre"],
    ),
    "Step 3": ("md_step3_title", "md_step3_desc", ["md_lbl_gro_in", "md_lbl_gro_out", "md_lbl_top_out"]),
    "Step 4": ("md_step4_title", "md_step4_desc", ["md_lbl_gro_in", "md_lbl_gro_out", "md_lbl_top_out", "md_lbl_mdp_out"]),
    "Step 5": ("md_step5_title", "md_step5_desc", ["md_lbl_mdp_in", "md_lbl_gro_in", "md_lbl_tpr_out"]),
    "Step 6": ("md_step6_title", "md_step6_desc", ["md_lbl_tpr_in", "md_lbl_gro_out", "md_lbl_edr_out", "md_lbl_log_out"]),
    "Step 7": ("md_step7_title", "md_step7_desc", ["md_lbl_mdp_in", "md_lbl_gro_in", "md_lbl_tpr_out"]),
    "Step 8": ("md_step8_title", "md_step8_desc", ["md_lbl_tpr_in", "md_lbl_trr_xtc", "md_lbl_edr_out", "md_lbl_log_out"]),
    "Step 9": ("md_step9_title", "md_step9_desc", ["md_lbl_mdp_in", "md_lbl_gro_cpr", "md_lbl_tpr_out"]),
    "Step 10": ("md_step10_title", "md_step10_desc", ["md_lbl_tpr_in", "md_lbl_trr_xtc", "md_lbl_edr_out", "md_lbl_log_out"]),
    "Step 11": ("md_step11_title", "md_step11_desc", ["md_lbl_mdp_in", "md_lbl_gro_cpr", "md_lbl_tpr_out"]),
    "Step 12": ("md_step12_title", "md_step12_desc", ["md_lbl_tpr_in", "md_lbl_trr_xtc", "md_lbl_edr_out", "md_lbl_log_out"]),
}

# 文件对话框：按标签关键字选择 (过滤器键, 对话框标题键)
_FILE_DIALOG_KEYS = {
    "pdb": ("fd_pdb_filter", "fd_pdb_title"),
    "gro": ("fd_gro_filter", "fd_gro_title"),
    "top": ("fd_top_filter", "fd_top_title"),
    "mdp": ("fd_mdp_filter", "fd_mdp_title"),
    "tpr": ("fd_tpr_filter", "fd_tpr_title"),
    "itp": ("fd_itp_filter", "fd_itp_title"),
    "edr": ("fd_edr_filter", "fd_edr_title"),
    "log": ("fd_log_filter", "fd_log_title"),
    "xtc": ("fd_traj_filter", "fd_traj_title"),
    "trr": ("fd_traj_filter", "fd_traj_title"),
}


def _file_dialog_keys_for_label(lbl: str):
    """根据（中文规范）字段标签关键字返回文件对话框过滤器/标题的 i18n 键。"""
    low = (lbl or "").lower()
    for token, keys in _FILE_DIALOG_KEYS.items():
        if token in low:
            return keys
    return ("fd_all_files", "fd_select_file")


def _make_browse_button(self, line_edit: QLineEdit, filter_key: str, title_key: str) -> QPushButton:
    btn = QPushButton(tr("browse_short"))
    btn.setFixedWidth(55)
    btn.setToolTip(tr("fd_browse_tip"))
    btn.setProperty("role", "browseBtn")
    btn.clicked.connect(
        lambda checked=False, edit=line_edit, fk=filter_key, tk=title_key: self._browse_file(edit, tr(tk), tr(fk))
    )
    return btn


def style_chip(widget, active: bool) -> None:
    """通过语义 role 切换“当前/非当前”视觉态（accentBtn=当前，envBadge=非当前），并重新 polish 使 QSS 在所有主题下生效。"""
    widget.setProperty("role", "accentBtn" if active else "envBadge")
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class MdStepCardsMixin:
    def _create_editconf_step(self):
        group = QGroupBox(tr("md_step2_title"))
        group.setProperty("role", "toolCard")
        layout = QGridLayout(group)
        layout.setSpacing(6)

        desc = QLabel(tr("md_step2_desc"))
        desc.setProperty("role", "desc")
        layout.addWidget(desc, 0, 0, 1, 4)

        row = 1
        input_gro_edit = QLineEdit("protein.gro")
        lbl_gro_in = QLabel(tr("md_lbl_gro_in"))
        layout.addWidget(lbl_gro_in, row, 0)
        hlayout = QHBoxLayout()
        hlayout.addWidget(input_gro_edit, stretch=1)
        hlayout.addWidget(_make_browse_button(self, input_gro_edit, "fd_gro_filter", "fd_gro_title"))
        layout.addLayout(hlayout, row, 1, 1, 3)
        row += 1

        output_gro_edit = QLineEdit("protein_box.gro")
        lbl_gro_out = QLabel(tr("md_lbl_gro_out"))
        layout.addWidget(lbl_gro_out, row, 0)
        hlayout = QHBoxLayout()
        hlayout.addWidget(output_gro_edit, stretch=1)
        hlayout.addWidget(_make_browse_button(self, output_gro_edit, "fd_gro_filter", "fd_save_struct"))
        layout.addLayout(hlayout, row, 1, 1, 3)
        row += 1

        lbl_box_type = QLabel(tr("md_box_type"))
        layout.addWidget(lbl_box_type, row, 0)
        box_type_combo = QComboBox()
        fill_box_type_combo(box_type_combo)
        layout.addWidget(box_type_combo, row, 1, 1, 3)
        row += 1

        lbl_size_mode = QLabel(tr("md_box_mode"))
        layout.addWidget(lbl_size_mode, row, 0)
        size_mode_combo = QComboBox()
        size_mode_combo.addItem(tr("md_box_opt_margin"), "margin")
        size_mode_combo.addItem(tr("md_box_opt_dims"), "box")
        layout.addWidget(size_mode_combo, row, 1, 1, 3)
        row += 1

        box_size_label = QLabel(tr("md_box_dist"))
        layout.addWidget(box_size_label, row, 0)
        box_size_spin = QDoubleSpinBox()
        box_size_spin.setRange(0.1, 100.0)
        box_size_spin.setValue(1.0)
        box_size_spin.setDecimals(2)
        box_size_spin.setSuffix(" nm")
        layout.addWidget(box_size_spin, row, 1, 1, 3)
        row += 1

        box_a_label = QLabel(tr("md_lbl_box_a"))
        box_a_label.setVisible(False)
        layout.addWidget(box_a_label, row, 0)
        box_a_spin = QDoubleSpinBox()
        box_a_spin.setRange(0.1, 500.0)
        box_a_spin.setValue(5.0)
        box_a_spin.setDecimals(2)
        box_a_spin.setSuffix(" nm")
        box_a_spin.setVisible(False)
        layout.addWidget(box_a_spin, row, 1, 1, 3)
        row += 1

        box_x_label = QLabel(tr("md_lbl_box_x"))
        box_x_label.setVisible(False)
        layout.addWidget(box_x_label, row, 0)
        box_x_spin = QDoubleSpinBox()
        box_x_spin.setRange(0.1, 500.0)
        box_x_spin.setValue(5.0)
        box_x_spin.setDecimals(2)
        box_x_spin.setSuffix(" nm")
        box_x_spin.setVisible(False)
        layout.addWidget(box_x_spin, row, 1)
        box_y_label = QLabel(tr("md_lbl_box_y"))
        box_y_label.setVisible(False)
        layout.addWidget(box_y_label, row, 2)
        box_y_spin = QDoubleSpinBox()
        box_y_spin.setRange(0.1, 500.0)
        box_y_spin.setValue(5.0)
        box_y_spin.setDecimals(2)
        box_y_spin.setSuffix(" nm")
        box_y_spin.setVisible(False)
        layout.addWidget(box_y_spin, row, 3)
        row += 1

        box_z_label = QLabel(tr("md_lbl_box_z"))
        box_z_label.setVisible(False)
        layout.addWidget(box_z_label, row, 0)
        box_z_spin = QDoubleSpinBox()
        box_z_spin.setRange(0.1, 500.0)
        box_z_spin.setValue(5.0)
        box_z_spin.setDecimals(2)
        box_z_spin.setSuffix(" nm")
        box_z_spin.setVisible(False)
        layout.addWidget(box_z_spin, row, 1)
        row += 1

        angle_alpha_label = QLabel(tr("md_lbl_angle_alpha"))
        angle_alpha_label.setVisible(False)
        layout.addWidget(angle_alpha_label, row, 0)
        angle_alpha_spin = QDoubleSpinBox()
        angle_alpha_spin.setRange(1.0, 179.0)
        angle_alpha_spin.setValue(90.0)
        angle_alpha_spin.setDecimals(1)
        angle_alpha_spin.setSuffix(" °")
        angle_alpha_spin.setVisible(False)
        layout.addWidget(angle_alpha_spin, row, 1)
        angle_beta_label = QLabel(tr("md_lbl_angle_beta"))
        angle_beta_label.setVisible(False)
        layout.addWidget(angle_beta_label, row, 2)
        angle_beta_spin = QDoubleSpinBox()
        angle_beta_spin.setRange(1.0, 179.0)
        angle_beta_spin.setValue(90.0)
        angle_beta_spin.setDecimals(1)
        angle_beta_spin.setSuffix(" °")
        angle_beta_spin.setVisible(False)
        layout.addWidget(angle_beta_spin, row, 3)
        row += 1

        angle_gamma_label = QLabel(tr("md_lbl_angle_gamma"))
        angle_gamma_label.setVisible(False)
        layout.addWidget(angle_gamma_label, row, 0)
        angle_gamma_spin = QDoubleSpinBox()
        angle_gamma_spin.setRange(1.0, 179.0)
        angle_gamma_spin.setValue(90.0)
        angle_gamma_spin.setDecimals(1)
        angle_gamma_spin.setSuffix(" °")
        angle_gamma_spin.setVisible(False)
        layout.addWidget(angle_gamma_spin, row, 1)
        row += 1

        center_check = QCheckBox(tr("md_center_check"))
        center_check.setChecked(True)
        center_check.setToolTip(tr("md_tip_center"))
        layout.addWidget(center_check, row, 0, 1, 2)
        princ_check = QCheckBox(tr("md_princ"))
        princ_check.setChecked(False)
        princ_check.setToolTip(tr("md_tip_princ_molecule"))
        layout.addWidget(princ_check, row, 2, 1, 2)
        row += 1

        def _on_box_type_changed(text):
            is_rect = "rectangular" in text.lower()
            is_triclinic = "triclinic" in text.lower()
            is_box_mode = (size_mode_combo.currentData() == "box") or ("-box" in size_mode_combo.currentText().lower()) or ("边长" in size_mode_combo.currentText())
            is_single_val = is_box_mode and not is_rect and not is_triclinic
            show_xyz = is_rect and is_box_mode
            show_angles = is_triclinic and is_box_mode
            box_a_label.setText(tr("md_lbl_box_len") if not is_triclinic else tr("md_lbl_box_a"))
            box_a_label.setVisible(is_single_val or (is_triclinic and is_box_mode))
            box_a_spin.setVisible(is_single_val or (is_triclinic and is_box_mode))
            box_x_label.setVisible(show_xyz)
            box_x_spin.setVisible(show_xyz)
            box_y_label.setVisible(show_xyz)
            box_y_spin.setVisible(show_xyz)
            box_z_label.setVisible(show_xyz)
            box_z_spin.setVisible(show_xyz)
            angle_alpha_label.setVisible(show_angles)
            angle_alpha_spin.setVisible(show_angles)
            angle_beta_label.setVisible(show_angles)
            angle_beta_spin.setVisible(show_angles)
            angle_gamma_label.setVisible(show_angles)
            angle_gamma_spin.setVisible(show_angles)
            box_size_label.setVisible(not is_box_mode)
            box_size_spin.setVisible(not is_box_mode)

        def _on_size_mode_changed(text):
            _on_box_type_changed(box_type_combo.currentText())

        box_type_combo.currentTextChanged.connect(_on_box_type_changed)
        size_mode_combo.currentTextChanged.connect(_on_size_mode_changed)

        run_btn = QPushButton(tr("run_step"))
        run_btn.setProperty("role", "actionBtn")
        layout.addWidget(run_btn, row, 0, 1, 2)
        row += 1

        key = "Step 2"
        self.md_step_btns[key] = {
            "group": group,
            "edits": [input_gro_edit, output_gro_edit],
            "run_btn": run_btn,
            "labels": ["输入GRO:", "输出GRO:"],
            "label_widgets": [lbl_gro_in, lbl_gro_out],
            "browse_btns": [],
            "desc_lbl": desc,
            "box_type_combo": box_type_combo,
            "size_mode_combo": size_mode_combo,
            "box_size_spin": box_size_spin,
            "box_size_label": box_size_label,
            "box_a_spin": box_a_spin,
            "box_a_label": box_a_label,
            "box_x_spin": box_x_spin,
            "box_y_spin": box_y_spin,
            "box_z_spin": box_z_spin,
            "angle_alpha_spin": angle_alpha_spin,
            "angle_beta_spin": angle_beta_spin,
            "angle_gamma_spin": angle_gamma_spin,
            "center_check": center_check,
            "princ_check": princ_check,
            "i18n": {
                "title": "md_step2_title",
                "desc": "md_step2_desc",
                "labels": ["md_lbl_gro_in", "md_lbl_gro_out"],
                "static_labels": [
                    (lbl_box_type, "md_box_type"),
                    (lbl_size_mode, "md_box_mode"),
                    (box_size_label, "md_box_dist"),
                    (box_x_label, "md_lbl_box_x"),
                    (box_y_label, "md_lbl_box_y"),
                    (box_z_label, "md_lbl_box_z"),
                    (angle_alpha_label, "md_lbl_angle_alpha"),
                    (angle_beta_label, "md_lbl_angle_beta"),
                    (angle_gamma_label, "md_lbl_angle_gamma"),
                ],
            },
        }
        run_btn.clicked.connect(lambda: self.run_md_step(key))
        return group

    def _create_step_group(self, title, description, labels, defaults):
        key_hint = title.split(":")[0].strip()
        i18n = STEP_CARD_I18N.get(key_hint)
        if i18n is not None and len(i18n[2]) != len(labels or []):
            _LOGGER.warning("%s i18n 标签键 %d 个与字段 %d 个不一致，该卡片将跳过动态翻译", title, len(i18n[2]), len(labels or []))
            i18n = None
        group = QGroupBox(tr(i18n[0]) if i18n else title)
        group.setProperty("role", "toolCard")
        layout = QGridLayout(group)
        layout.setSpacing(6)

        desc = QLabel(tr(i18n[1]) if i18n else description)
        desc.setProperty("role", "desc")
        layout.addWidget(desc, 0, 0, 1, 4)

        # 标签与默认值必须严格一一对应：数量不一致会导致整列默认值错位
        # （如 Step 1 曾因缺少 "protein.pdb" 而把 gro/top/itp 依次前移一位）。
        labels = list(labels or [])
        defaults = list(defaults or [])
        if len(defaults) != len(labels):
            _LOGGER.warning(
                "%s 标签 %d 个但默认值 %d 个，已按空字符串补齐/截断以保证对齐",
                title, len(labels), len(defaults),
            )
            defaults = (defaults + [""] * len(labels))[:len(labels)]

        edits = []
        label_widgets = []
        browse_btns = []
        row = 1
        for i, lbl in enumerate(labels):
            lbl_key = i18n[2][i] if i18n else None
            lbl_widget = QLabel(tr(lbl_key) if lbl_key else lbl)
            le = QLineEdit()
            le.setPlaceholderText(defaults[i] if i < len(defaults) else "")
            if i < len(defaults):
                le.setText(defaults[i])
            edits.append(le)
            label_widgets.append(lbl_widget)
            layout.addWidget(lbl_widget, row, 0)
            ffilter_key, ftitle_key = _file_dialog_keys_for_label(lbl)
            hlayout = QHBoxLayout()
            hlayout.addWidget(le, stretch=1)
            btn = _make_browse_button(self, le, ffilter_key, ftitle_key)
            browse_btns.append(btn)
            hlayout.addWidget(btn)
            layout.addLayout(hlayout, row, 1, 1, 3)
            row += 1

        run_btn = QPushButton(tr("run_step"))
        run_btn.setProperty("role", "actionBtn")
        layout.addWidget(run_btn, row, 0, 1, 2)

        mdp_btn = None
        adv_mdp_btn = None
        if any("MDP" in l for l in labels):
            mdp_type_key = "ions"
            if "EM" in title:
                mdp_type_key = "em"
            elif "NVT" in title:
                mdp_type_key = "nvt"
            elif "NPT" in title:
                mdp_type_key = "npt"
            elif "生产" in title or "MD" in title.split(":")[0]:
                mdp_type_key = "md"

            mdp_btn = QPushButton(tr("gen_default_mdp"))
            mdp_btn.setProperty("role", "secondaryTool")
            mdp_btn.clicked.connect(lambda checked=False, t=mdp_type_key: self.generate_mdp_template(t))
            layout.addWidget(mdp_btn, row, 2)

            adv_mdp_btn = QPushButton(tr("adv_editor"))
            adv_mdp_btn.setProperty("role", "secondaryTool")
            adv_mdp_btn.clicked.connect(lambda checked=False, t=mdp_type_key: self._open_mdp_editor(t))
            adv_mdp_btn.setToolTip(tr("md_tip_adv_mdp"))
            layout.addWidget(adv_mdp_btn, row, 3)

        row += 1

        key = key_hint
        is_mdrun = "mdrun" in title
        custom_out_check = None
        custom_out_edit = None
        custom_out_label = None

        # 输出字段标志在构造期按中文规范标签判定，语言切换后仍保持稳定
        output_flags = [("输出" in lbl) for lbl in labels]

        if is_mdrun:
            custom_out_check = QCheckBox(tr("md_custom_out_check"))
            custom_out_check.setChecked(False)
            custom_out_check.setToolTip(tr("md_tip_custom_out"))
            layout.addWidget(custom_out_check, row, 0, 1, 2)
            row += 1

            custom_out_label = QLabel(tr("md_lbl_out_prefix"))
            custom_out_label.setVisible(False)
            layout.addWidget(custom_out_label, row, 0)

            custom_out_edit = QLineEdit()
            custom_out_edit.setVisible(False)
            custom_out_edit.setPlaceholderText(tr("md_custom_out_ph"))
            layout.addWidget(custom_out_edit, row, 1, 1, 3)
            row += 1

            restart_check = QCheckBox(tr("md_restart_check"))
            restart_check.setChecked(False)
            restart_check.setToolTip(tr("md_tip_restart"))
            layout.addWidget(restart_check, row, 0, 1, 2)
            row += 1

            def _on_custom_out_toggled(checked):
                custom_out_label.setVisible(checked)
                custom_out_edit.setVisible(checked)
                for i, is_output in enumerate(output_flags):
                    if is_output and i < len(edits):
                        edits[i].setVisible(checked)
                        if i < len(label_widgets):
                            label_widgets[i].setVisible(checked)

            custom_out_check.toggled.connect(_on_custom_out_toggled)

            for i, is_output in enumerate(output_flags):
                if is_output and i < len(edits):
                    edits[i].setVisible(False)
                    if i < len(label_widgets):
                        label_widgets[i].setVisible(False)

        self.md_step_btns[key] = {
            "group": group,
            "edits": edits,
            "run_btn": run_btn,
            "labels": labels,
            "label_widgets": label_widgets,
            "browse_btns": browse_btns,
            "desc_lbl": desc,
            "custom_out_check": custom_out_check,
            "custom_out_edit": custom_out_edit,
            "custom_out_label": custom_out_label,
            "restart_check": restart_check if is_mdrun else None,
            "mdp_btn": mdp_btn,
            "adv_mdp_btn": adv_mdp_btn,
            "i18n": {
                "title": i18n[0] if i18n else None,
                "desc": i18n[1] if i18n else None,
                "labels": list(i18n[2]) if i18n else [],
                "static_labels": [],
            },
        }
        run_btn.clicked.connect(lambda checked=False, k=key: self.run_md_step(k))
        return group

    def _retranslate_step_cards(self, lang: str) -> None:
        """刷新 Step 1-12 全部卡片文案（标题/描述/字段标签/浏览/运行/MDP/自定义输出/断点续跑）。"""
        for info in self.md_step_btns.values():
            i18n = info.get("i18n") or {}
            title_key = i18n.get("title")
            if title_key:
                info["group"].setTitle(tr(title_key, lang=lang))
            if i18n.get("desc") and info.get("desc_lbl") is not None:
                info["desc_lbl"].setText(tr(i18n["desc"], lang=lang))
            label_keys = i18n.get("labels") or []
            for lbl_widget, lbl_key in zip(info.get("label_widgets") or [], label_keys):
                if lbl_key:
                    lbl_widget.setText(tr(lbl_key, lang=lang))
            for widget, skey in i18n.get("static_labels") or []:
                widget.setText(tr(skey, lang=lang))
            for btn in info.get("browse_btns") or []:
                btn.setText(tr("browse_short", lang=lang))
                btn.setToolTip(tr("fd_browse_tip", lang=lang))
            info["run_btn"].setText(tr("run_step", lang=lang))
            if info.get("mdp_btn") is not None:
                info["mdp_btn"].setText(tr("gen_default_mdp", lang=lang))
            if info.get("adv_mdp_btn") is not None:
                info["adv_mdp_btn"].setText(tr("adv_editor", lang=lang))
                info["adv_mdp_btn"].setToolTip(tr("md_tip_adv_mdp", lang=lang))
            if info.get("custom_out_check") is not None:
                info["custom_out_check"].setText(tr("md_custom_out_check", lang=lang))
                info["custom_out_check"].setToolTip(tr("md_tip_custom_out", lang=lang))
            if info.get("custom_out_label") is not None:
                info["custom_out_label"].setText(tr("md_lbl_out_prefix", lang=lang))
            if info.get("custom_out_edit") is not None:
                info["custom_out_edit"].setPlaceholderText(tr("md_custom_out_ph", lang=lang))
            if info.get("restart_check") is not None:
                info["restart_check"].setText(tr("md_restart_check", lang=lang))
                info["restart_check"].setToolTip(tr("md_tip_restart", lang=lang))
        # Step 2 专属：盒子类型 / 设置方式下拉项与复选框
        step2 = self.md_step_btns.get("Step 2")
        if step2:
            fill_box_type_combo(step2["box_type_combo"], lang=lang)
            step2["size_mode_combo"].setItemText(0, tr("md_box_opt_margin", lang=lang))
            step2["size_mode_combo"].setItemText(1, tr("md_box_opt_dims", lang=lang))
            if step2.get("center_check") is not None:
                step2["center_check"].setText(tr("md_center_check", lang=lang))
                step2["center_check"].setToolTip(tr("md_tip_center", lang=lang))
            if step2.get("princ_check") is not None:
                step2["princ_check"].setText(tr("md_princ", lang=lang))
                step2["princ_check"].setToolTip(tr("md_tip_princ_molecule", lang=lang))
            if step2.get("box_a_label") is not None:
                is_triclinic = "triclinic" in step2["box_type_combo"].currentText().lower()
                step2["box_a_label"].setText(tr("md_lbl_box_len" if not is_triclinic else "md_lbl_box_a", lang=lang))

    def _on_box_size_mode_changed(self, text):
        self._on_box_type_changed(self.md_box_type.currentText())

    def _on_box_type_changed(self, text):
        is_rect = "rectangular" in text.lower()
        is_triclinic = "triclinic" in text.lower()
        is_box_mode = (self.md_box_size_mode.currentData() == "box") or ("-box" in self.md_box_size_mode.currentText().lower()) or ("边长" in self.md_box_size_mode.currentText())
        is_single_val = is_box_mode and not is_rect and not is_triclinic
        show_xyz = is_rect and is_box_mode
        show_angles = is_triclinic and is_box_mode

        self.lbl_box_size.setVisible(not is_box_mode)
        self.md_box_size.setVisible(not is_box_mode)

        self.lbl_box_a.setVisible(is_single_val)
        self.md_box_a.setVisible(is_single_val)
        if is_single_val:
            self.lbl_box_a.setText(tr("md_lbl_box_len"))

        self.lbl_box_x.setVisible(show_xyz)
        self.md_box_x.setVisible(show_xyz)
        self.lbl_box_y.setVisible(show_xyz)
        self.md_box_y.setVisible(show_xyz)
        self.lbl_box_z.setVisible(show_xyz)
        self.md_box_z.setVisible(show_xyz)

        self.lbl_angle_alpha.setVisible(show_angles)
        self.md_angle_alpha.setVisible(show_angles)
        self.lbl_angle_beta.setVisible(show_angles)
        self.md_angle_beta.setVisible(show_angles)
        self.lbl_angle_gamma.setVisible(show_angles)
        self.md_angle_gamma.setVisible(show_angles)
        if is_triclinic and is_box_mode:
            self.lbl_box_a.setText(tr("md_lbl_box_a"))

    def _get_box_params(self):
        bt_full = self.md_box_type.currentText()
        if "cubic" in bt_full.lower():
            bt = "cubic"
        elif "triclinic" in bt_full.lower():
            bt = "triclinic"
        elif "dodecahedron" in bt_full.lower():
            bt = "dodecahedron"
        elif "octahedron" in bt_full.lower():
            bt = "octahedron"
        else:
            bt = "triclinic"
        is_rect = "rectangular" in bt_full.lower()
        is_triclinic = "triclinic" in bt_full.lower()
        is_box_mode = (self.md_box_size_mode.currentData() == "box") or ("-box" in self.md_box_size_mode.currentText().lower()) or ("边长" in self.md_box_size_mode.currentText())
        params = []
        if self.md_princ.isChecked():
            params.append("-princ")
        if is_box_mode:
            if is_rect:
                x = self.md_box_x.value()
                y = self.md_box_y.value()
                z = self.md_box_z.value()
                params += ["-box", str(x), str(y), str(z)]
            elif is_triclinic:
                a = self.md_box_a.value()
                alpha = self.md_angle_alpha.value()
                beta = self.md_angle_beta.value()
                gamma = self.md_angle_gamma.value()
                params += ["-box", str(a), str(a), str(a), "-angles", str(alpha), str(beta), str(gamma)]
            else:
                a = self.md_box_a.value()
                params += ["-box", str(a), "-bt", bt]
        else:
            d = self.md_box_size.value()
            params += ["-c", "-d", str(d), "-bt", bt]
        return params

    def _on_use_existing_toggled(self, checked):
        self.step1_widget.setVisible(not checked)
        self.step1_existing.setVisible(checked)

        if hasattr(self, 'lbl_ff'):
            self.lbl_ff.setVisible(not checked)
        self.md_ff.setVisible(not checked)
        if hasattr(self, 'lbl_water'):
            self.lbl_water.setVisible(not checked)
        self.md_water.setVisible(not checked)

        if hasattr(self, 'lbl_box_type'):
            self.lbl_box_type.setVisible(not checked)
        self.md_box_type.setVisible(not checked)
        self.md_box_size_mode.setVisible(not checked)

        self.lbl_box_size.setVisible(not checked and (self.md_box_size_mode.currentData() != "box"))
        self.md_box_size.setVisible(not checked and (self.md_box_size_mode.currentData() != "box"))

        self.lbl_box_a.setVisible(not checked and self.lbl_box_a.isVisible())
        self.md_box_a.setVisible(not checked and self.md_box_a.isVisible())

        self.lbl_box_x.setVisible(not checked and self.lbl_box_x.isVisible())
        self.md_box_x.setVisible(not checked and self.md_box_x.isVisible())
        self.lbl_box_y.setVisible(not checked and self.lbl_box_y.isVisible())
        self.md_box_y.setVisible(not checked and self.md_box_y.isVisible())
        self.lbl_box_z.setVisible(not checked and self.lbl_box_z.isVisible())
        self.md_box_z.setVisible(not checked and self.md_box_z.isVisible())

        self.lbl_angle_alpha.setVisible(not checked and self.lbl_angle_alpha.isVisible())
        self.md_angle_alpha.setVisible(not checked and self.md_angle_alpha.isVisible())
        self.lbl_angle_beta.setVisible(not checked and self.lbl_angle_beta.isVisible())
        self.md_angle_beta.setVisible(not checked and self.md_angle_beta.isVisible())
        self.lbl_angle_gamma.setVisible(not checked and self.lbl_angle_gamma.isVisible())
        self.md_angle_gamma.setVisible(not checked and self.md_angle_gamma.isVisible())

        self.md_princ.setVisible(not checked)

        if hasattr(self, 'lbl_ion'):
            self.lbl_ion.setVisible(not checked)
        self.md_ion_conc.setVisible(not checked)

        if hasattr(self, 'lbl_pdb'):
            self.lbl_pdb.setVisible(not checked)
        self.md_pdb.setVisible(not checked)

        if checked:
            self.skip_editconf.setChecked(True)
            self.skip_solvate.setChecked(True)
            self.skip_genion.setChecked(True)
            if "Step 2" in self.md_step_btns:
                step2_info = self.md_step_btns["Step 2"]
                edits = step2_info["edits"]
                if edits:
                    edits[0].setText(self.se_gro_edit.text().strip() or "input.gro")
            if "Step 3" in self.md_step_btns:
                step3_info = self.md_step_btns["Step 3"]
                edits = step3_info["edits"]
                if edits:
                    edits[0].setText("protein_box.gro")
        self._update_skip_steps_visibility()

    def _on_skip_toggled(self, checked):
        self._update_skip_steps_visibility()

    def _update_skip_steps_visibility(self):
        if "Step 2" in self.md_step_btns:
            self.md_step_btns["Step 2"]["group"].setVisible(not self.skip_editconf.isChecked())
        if "Step 3" in self.md_step_btns:
            self.md_step_btns["Step 3"]["group"].setVisible(not self.skip_solvate.isChecked())
        if "Step 4" in self.md_step_btns:
            self.md_step_btns["Step 4"]["group"].setVisible(not self.skip_genion.isChecked())
