# -*- coding: utf-8 -*-
"""Step 1-12 card builders, box geometry, and topology reuse state machine for MdTab."""


from PyQt5.QtWidgets import (
    QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QDoubleSpinBox, QGroupBox, QCheckBox
)




class MdStepCardsMixin:
    def _create_editconf_step(self):
        title = "Step 2: 定义模拟盒子 (editconf)"
        group = QGroupBox(title)
        group.setProperty("role", "toolCard")
        layout = QGridLayout(group)
        layout.setSpacing(6)

        desc = QLabel("设置模拟盒子类型和大小")
        desc.setProperty("role", "desc")
        layout.addWidget(desc, 0, 0, 1, 4)

        row = 1
        input_gro_edit = QLineEdit("protein.gro")
        layout.addWidget(QLabel("输入GRO:"), row, 0)
        hlayout = QHBoxLayout()
        hlayout.addWidget(input_gro_edit, stretch=1)
        btn = QPushButton("浏览")
        btn.setFixedWidth(55)
        btn.setToolTip("浏览文件")
        btn.setProperty("role", "browseBtn")
        btn.clicked.connect(lambda: self._browse_file(input_gro_edit, "选择结构文件", "结构文件 (*.gro *.pdb);;所有文件 (*.*)"))
        hlayout.addWidget(btn)
        layout.addLayout(hlayout, row, 1, 1, 3)
        row += 1

        output_gro_edit = QLineEdit("protein_box.gro")
        layout.addWidget(QLabel("输出GRO:"), row, 0)
        hlayout = QHBoxLayout()
        hlayout.addWidget(output_gro_edit, stretch=1)
        btn = QPushButton("浏览")
        btn.setFixedWidth(55)
        btn.setToolTip("浏览文件")
        btn.setProperty("role", "browseBtn")
        btn.clicked.connect(lambda: self._browse_file(output_gro_edit, "保存结构文件", "结构文件 (*.gro *.pdb);;所有文件 (*.*)"))
        hlayout.addWidget(btn)
        layout.addLayout(hlayout, row, 1, 1, 3)
        row += 1

        layout.addWidget(QLabel("盒子类型:"), row, 0)
        box_type_combo = QComboBox()
        box_type_combo.addItems([
            "cubic (立方体)",
            "triclinic (三斜)",
            "dodecahedron (十二面体)",
            "octahedron (八面体)",
            "rectangular (长方体)"
        ])
        layout.addWidget(box_type_combo, row, 1, 1, 3)
        row += 1

        layout.addWidget(QLabel("设置方式:"), row, 0)
        size_mode_combo = QComboBox()
        size_mode_combo.addItem("按边距 (-d)", "margin")
        size_mode_combo.addItem("按盒子边长 (-box)", "box")
        layout.addWidget(size_mode_combo, row, 1, 1, 3)
        row += 1

        box_size_label = QLabel("盒子边距:")
        layout.addWidget(box_size_label, row, 0)
        box_size_spin = QDoubleSpinBox()
        box_size_spin.setRange(0.1, 100.0)
        box_size_spin.setValue(1.0)
        box_size_spin.setDecimals(2)
        box_size_spin.setSuffix(" nm")
        layout.addWidget(box_size_spin, row, 1, 1, 3)
        row += 1

        box_a_label = QLabel("边长a:")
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

        box_x_label = QLabel("X边长:")
        box_x_label.setVisible(False)
        layout.addWidget(box_x_label, row, 0)
        box_x_spin = QDoubleSpinBox()
        box_x_spin.setRange(0.1, 500.0)
        box_x_spin.setValue(5.0)
        box_x_spin.setDecimals(2)
        box_x_spin.setSuffix(" nm")
        box_x_spin.setVisible(False)
        layout.addWidget(box_x_spin, row, 1)
        box_y_label = QLabel("Y边长:")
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

        box_z_label = QLabel("Z边长:")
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

        angle_alpha_label = QLabel("夹角α (bc):")
        angle_alpha_label.setVisible(False)
        layout.addWidget(angle_alpha_label, row, 0)
        angle_alpha_spin = QDoubleSpinBox()
        angle_alpha_spin.setRange(1.0, 179.0)
        angle_alpha_spin.setValue(90.0)
        angle_alpha_spin.setDecimals(1)
        angle_alpha_spin.setSuffix(" °")
        angle_alpha_spin.setVisible(False)
        layout.addWidget(angle_alpha_spin, row, 1)
        angle_beta_label = QLabel("夹角β (ac):")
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

        angle_gamma_label = QLabel("夹角γ (ab):")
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

        center_check = QCheckBox("分子居中 (-c)")
        center_check.setChecked(True)
        center_check.setToolTip("将分子放在盒子中心")
        layout.addWidget(center_check, row, 0, 1, 2)
        princ_check = QCheckBox("主惯性轴对齐 (-princ)")
        princ_check.setChecked(False)
        princ_check.setToolTip("将分子对齐到主惯性轴，使盒子更紧凑")
        layout.addWidget(princ_check, row, 2, 1, 2)
        row += 1

        def _on_box_type_changed(text):
            is_rect = "rectangular" in text.lower()
            is_triclinic = "triclinic" in text.lower()
            is_box_mode = (size_mode_combo.currentData() == "box") or ("-box" in size_mode_combo.currentText().lower()) or ("边长" in size_mode_combo.currentText())
            is_single_val = is_box_mode and not is_rect and not is_triclinic
            show_xyz = is_rect and is_box_mode
            show_angles = is_triclinic and is_box_mode
            box_a_label.setText("盒子边长:" if not is_triclinic else "边长a:")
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

        run_btn = QPushButton("运行此步骤")
        run_btn.setProperty("role", "actionBtn")
        layout.addWidget(run_btn, row, 0, 1, 2)
        row += 1

        key = "Step 2"
        self.md_step_btns[key] = {
            "group": group,
            "edits": [input_gro_edit, output_gro_edit],
            "run_btn": run_btn,
            "labels": ["输入GRO:", "输出GRO:"],
            "box_type_combo": box_type_combo,
            "size_mode_combo": size_mode_combo,
            "box_size_spin": box_size_spin,
            "box_a_spin": box_a_spin,
            "box_x_spin": box_x_spin,
            "box_y_spin": box_y_spin,
            "box_z_spin": box_z_spin,
            "angle_alpha_spin": angle_alpha_spin,
            "angle_beta_spin": angle_beta_spin,
            "angle_gamma_spin": angle_gamma_spin,
            "center_check": center_check,
            "princ_check": princ_check
        }
        run_btn.clicked.connect(lambda: self.run_md_step(key))
        return group

    def _create_step_group(self, title, description, labels, defaults):
        group = QGroupBox(title)
        group.setProperty("role", "toolCard")
        layout = QGridLayout(group)
        layout.setSpacing(6)

        desc = QLabel(description)
        desc.setProperty("role", "desc")
        layout.addWidget(desc, 0, 0, 1, 4)

        def _file_filter_for_label(lbl):
            low = lbl.lower()
            if "pdb" in low:
                return "PDB文件 (*.pdb *.gro);;所有文件 (*.*)", "选择PDB/GRO文件"
            if "gro" in low:
                return "结构文件 (*.gro *.pdb);;所有文件 (*.*)", "选择结构文件"
            if "top" in low:
                return "拓扑文件 (*.top *.itp);;所有文件 (*.*)", "选择拓扑文件"
            if "mdp" in low:
                return "MDP参数文件 (*.mdp);;所有文件 (*.*)", "选择MDP文件"
            if "tpr" in low:
                return "TPR输入文件 (*.tpr);;所有文件 (*.*)", "选择TPR文件"
            if "itp" in low:
                return "ITP拓扑文件 (*.itp *.top);;所有文件 (*.*)", "选择ITP文件"
            if "edr" in low:
                return "能量文件 (*.edr);;所有文件 (*.*)", "选择EDR文件"
            if "log" in low:
                return "日志文件 (*.log);;所有文件 (*.*)", "选择日志文件"
            if "xtc" in low or "trr" in low:
                return "轨迹文件 (*.xtc *.trr);;所有文件 (*.*)", "选择轨迹文件"
            return "所有文件 (*.*)", "选择文件"

        edits = []
        row = 1
        for i, lbl in enumerate(labels):
            le = QLineEdit()
            le.setPlaceholderText(defaults[i] if i < len(defaults) else "")
            if i < len(defaults):
                le.setText(defaults[i])
            edits.append(le)
            layout.addWidget(QLabel(lbl), row, 0)
            ffilter, ftitle = _file_filter_for_label(lbl)
            hlayout = QHBoxLayout()
            hlayout.addWidget(le, stretch=1)
            btn = QPushButton("浏览")
            btn.setFixedWidth(55)
            btn.setToolTip("浏览文件")
            btn.setProperty("role", "browseBtn")
            btn.clicked.connect(lambda checked=False, edit=le, ft=ftitle, ff=ffilter: self._browse_file(edit, ft, ff))
            hlayout.addWidget(btn)
            layout.addLayout(hlayout, row, 1, 1, 3)
            row += 1

        run_btn = QPushButton("运行此步骤")
        run_btn.setProperty("role", "actionBtn")
        layout.addWidget(run_btn, row, 0, 1, 2)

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

            mdp_btn = QPushButton("生成默认MDP")
            mdp_btn.setProperty("role", "secondaryTool")
            mdp_btn.clicked.connect(lambda checked=False, t=mdp_type_key: self.generate_mdp_template(t))
            layout.addWidget(mdp_btn, row, 2)

            adv_mdp_btn = QPushButton("高级编辑器")
            adv_mdp_btn.setProperty("role", "secondaryTool")
            adv_mdp_btn.clicked.connect(lambda checked=False, t=mdp_type_key: self._open_mdp_editor(t))
            adv_mdp_btn.setToolTip("打开高级MDP参数可视化编辑器")
            layout.addWidget(adv_mdp_btn, row, 3)

        row += 1

        key = title.split(":")[0].strip()
        is_mdrun = "mdrun" in title
        custom_out_check = None
        custom_out_edit = None
        custom_out_label = None

        if is_mdrun:
            custom_out_check = QCheckBox("自定义输出前缀")
            custom_out_check.setChecked(False)
            custom_out_check.setToolTip("勾选后可自定义输出文件名前缀，不勾选则使用输入TPR文件名作为前缀")
            layout.addWidget(custom_out_check, row, 0, 1, 2)
            row += 1

            custom_out_label = QLabel("输出前缀:")
            custom_out_label.setVisible(False)
            layout.addWidget(custom_out_label, row, 0)

            custom_out_edit = QLineEdit()
            custom_out_edit.setVisible(False)
            custom_out_edit.setPlaceholderText("输入输出文件名前缀")
            layout.addWidget(custom_out_edit, row, 1, 1, 3)
            row += 1

            restart_check = QCheckBox("断点续跑 (从CPT文件恢复)")
            restart_check.setChecked(False)
            restart_check.setToolTip("勾选后自动检测工作目录下的.cpt文件并续跑，适用于中断后恢复模拟")
            layout.addWidget(restart_check, row, 0, 1, 2)
            row += 1

            def _on_custom_out_toggled(checked):
                custom_out_label.setVisible(checked)
                custom_out_edit.setVisible(checked)
                for i, lbl in enumerate(labels):
                    if "输出" in lbl and i < len(edits):
                        edits[i].setVisible(checked)
                        lbl_widget = layout.itemAtPosition(i + 1, 0)
                        if lbl_widget and lbl_widget.widget():
                            lbl_widget.widget().setVisible(checked)

            custom_out_check.toggled.connect(_on_custom_out_toggled)

            for i, lbl in enumerate(labels):
                if "输出" in lbl and i < len(edits):
                    edits[i].setVisible(False)
                    lbl_widget = layout.itemAtPosition(i + 1, 0)
                    if lbl_widget and lbl_widget.widget():
                        lbl_widget.widget().setVisible(False)

        self.md_step_btns[key] = {
            "group": group,
            "edits": edits,
            "run_btn": run_btn,
            "labels": labels,
            "custom_out_check": custom_out_check,
            "custom_out_edit": custom_out_edit,
            "restart_check": restart_check if is_mdrun else None
        }
        run_btn.clicked.connect(lambda checked=False, k=key: self.run_md_step(k))
        return group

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
            self.lbl_box_a.setText("盒子边长:")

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
            self.lbl_box_a.setText("边长a:")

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
