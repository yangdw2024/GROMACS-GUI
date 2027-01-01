# -*- coding: utf-8 -*-
"""
单行默认折叠能力/警告提示条 (CapabilityNotice)
对齐 WaveCraft ECOSYSTEM_DESIGN_AND_ENGINEERING_PLAYBOOK：
- 默认折叠为单行纤细状态条，不打乱首屏黄金比例；
- 点击后展开完整诊断/兼容性详情与可执行修复命令。
"""

from __future__ import annotations

from gui.i18n import tr
from gui.qt_compat import Qt
from gui.qt_compat import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class CapabilityNotice(QFrame):
    """默认单行折叠的可展开提示条。"""

    def __init__(self, summary: str, detail: str = "", level: str = "warning", parent=None):
        super().__init__(parent)
        self._expanded = False
        self._summary = summary
        self._detail = detail
        self.setObjectName("capabilityNotice")
        self.setProperty("noticeLevel", level)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 4, 8, 4)
        outer.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        self._summary_label = QLabel(summary)
        self._summary_label.setWordWrap(False)
        self._summary_label.setProperty("role", "warningBanner" if level == "warning" else "hint")
        header.addWidget(self._summary_label, stretch=1)

        self._toggle_btn = QPushButton(tr("notice_btn_details"))
        self._toggle_btn.setProperty("role", "secondaryTool")
        self._toggle_btn.setCursor(Qt.PointingHandCursor)
        self._toggle_btn.clicked.connect(self.toggle)
        self._toggle_btn.setVisible(bool(detail))
        header.addWidget(self._toggle_btn)

        outer.addLayout(header)

        self._detail_label = QLabel(detail)
        self._detail_label.setWordWrap(True)
        self._detail_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._detail_label.setProperty("role", "desc")
        self._detail_label.setVisible(False)
        outer.addWidget(self._detail_label)

    def _sync_toggle_label(self) -> None:
        key = "notice_btn_collapse" if self._expanded else "notice_btn_details"
        self._toggle_btn.setText(tr(key))

    def retranslate_ui(self) -> None:
        """动态切换语言时刷新展开/收起按钮文本。"""
        self._sync_toggle_label()

    def is_expanded(self) -> bool:
        return self._expanded

    def toggle(self) -> None:
        self._expanded = not self._expanded
        self._detail_label.setVisible(self._expanded)
        self._sync_toggle_label()

    def set_content(self, summary: str, detail: str = "") -> None:
        self._summary = summary
        self._detail = detail
        self._summary_label.setText(summary)
        self._detail_label.setText(detail)
        has_detail = bool(detail)
        self._toggle_btn.setVisible(has_detail)
        if not has_detail:
            self._expanded = False
            self._detail_label.setVisible(False)
        self._sync_toggle_label()
