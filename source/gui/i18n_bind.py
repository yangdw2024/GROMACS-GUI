# -*- coding: utf-8 -*-
"""
声明式控件国际化绑定 (Declarative widget i18n binding)

把文案键登记为 Qt 动态属性（保存在 C++ QObject 中，不依赖 Python 包装对象的生命周期），
再由 retranslate_tree() 一次性按目标语言刷新 root 及其全部子孙控件，避免在每个 Tab 的
retranslate_ui() 里手写数百行 setText / setTitle / setItemText。

支持刷新的控件属性：
    i18n_text         QGroupBox → title；QLabel / QPushButton / QCheckBox / QRadioButton / QToolButton → text
    i18n_tooltip      任意 QWidget → toolTip
    i18n_placeholder  QLineEdit / QPlainTextEdit → placeholderText
    i18n_suffix       QSpinBox / QDoubleSpinBox → suffix
    i18n_items        QComboBox → 各下拉项文本（保持 itemData 与当前索引不变）
    i18n_headers      QTableWidget → 水平表头

用法::

    from gui.i18n_bind import bind_text, bind_tooltip, bind_placeholder, bind_suffix, bind_items, bind_headers
    from gui.i18n_bind import retranslate_tree

    grp  = bind_text(QGroupBox(), "struc_common_group")   # 立即按当前语言显示，并登记键
    lbl  = bind_text(QLabel(), "lbl_output_file")
    btn  = bind_text(QPushButton(), "run_tool")
    edit = bind_placeholder(QLineEdit(), "ph_index_optional")
    bind_tooltip(edit, "some_tip_key")
    bind_suffix(spin, "suffix_ps_to_end")
    bind_items(combo, ["traj_pbc_mol", "traj_pbc_res", ...])
    bind_headers(table, ["ana_hdr_frag_name", "ana_hdr_frag_ranges"])

    def retranslate_ui(self, lang: str):
        retranslate_tree(self, lang)

设计约束：只改显示文案，绝不触碰 scientific command flags / 文件名 / 残基名 / 力场 ID；
下拉项以 itemData 或首 token（如 "mol (whole molecules)"）参与命令拼装，翻译不会改变命令。
"""

from typing import Iterable, Optional, Sequence

from gui.i18n import tr
from gui.qt_compat import QComboBox, QGroupBox, QTableWidget, QWidget

PROP_TEXT = "i18n_text"
PROP_TOOLTIP = "i18n_tooltip"
PROP_PLACEHOLDER = "i18n_placeholder"
PROP_SUFFIX = "i18n_suffix"
PROP_ITEMS = "i18n_items"
PROP_HEADERS = "i18n_headers"


def _as_key_list(value) -> list:
    """把动态属性读回的 str / list / tuple 统一为键列表。"""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(k) for k in value]


def _set_text(widget: QWidget, text: str) -> None:
    """QGroupBox 用 title 显示主文案，其余文本控件用 text。"""
    if isinstance(widget, QGroupBox):
        widget.setTitle(text)
    elif hasattr(widget, "setText"):
        widget.setText(text)


# ---------------------------------------------------------------------------
# 绑定入口：设置当前语言文案 + 登记键
# ---------------------------------------------------------------------------
def bind_text(widget: QWidget, key: str) -> QWidget:
    """绑定主文案（QGroupBox 刷新 title，其余刷新 text）。返回 widget 以便链式使用。"""
    widget.setProperty(PROP_TEXT, key)
    _set_text(widget, tr(key))
    return widget


def bind_tooltip(widget: QWidget, key: str) -> QWidget:
    widget.setProperty(PROP_TOOLTIP, key)
    widget.setToolTip(tr(key))
    return widget


def bind_placeholder(widget: QWidget, key: str) -> QWidget:
    widget.setProperty(PROP_PLACEHOLDER, key)
    widget.setPlaceholderText(tr(key))
    return widget


def bind_suffix(widget, key: str):
    """QSpinBox / QDoubleSpinBox 的单位后缀（如 " ps (0=to end)"）。"""
    widget.setProperty(PROP_SUFFIX, key)
    widget.setSuffix(tr(key))
    return widget


def bind_items(combo: QComboBox, keys: Sequence[str]) -> QComboBox:
    """登记下拉项文案键；已有项仅改文案（保留 itemData / 当前索引），缺项则追加。"""
    combo.setProperty(PROP_ITEMS, list(keys))
    for idx, key in enumerate(keys):
        if idx < combo.count():
            combo.setItemText(idx, tr(key))
        else:
            combo.addItem(tr(key))
    return combo


def bind_headers(table: QTableWidget, keys: Sequence[str]) -> QTableWidget:
    table.setProperty(PROP_HEADERS, list(keys))
    table.setHorizontalHeaderLabels([tr(k) for k in keys])
    return table


# ---------------------------------------------------------------------------
# 刷新：按登记的键重新应用目标语言
# ---------------------------------------------------------------------------
def retranslate_widget(widget: QWidget, lang: str) -> None:
    """刷新单个控件上通过 bind_* 登记的全部文案。"""
    key = widget.property(PROP_TEXT)
    if key:
        _set_text(widget, tr(str(key), lang=lang))

    key = widget.property(PROP_TOOLTIP)
    if key:
        widget.setToolTip(tr(str(key), lang=lang))

    key = widget.property(PROP_PLACEHOLDER)
    if key and hasattr(widget, "setPlaceholderText"):
        widget.setPlaceholderText(tr(str(key), lang=lang))

    key = widget.property(PROP_SUFFIX)
    if key and hasattr(widget, "setSuffix"):
        widget.setSuffix(tr(str(key), lang=lang))

    keys = _as_key_list(widget.property(PROP_ITEMS))
    if keys and isinstance(widget, QComboBox):
        for idx, item_key in enumerate(keys):
            if idx < widget.count():
                widget.setItemText(idx, tr(item_key, lang=lang))
            else:
                widget.addItem(tr(item_key, lang=lang))

    keys = _as_key_list(widget.property(PROP_HEADERS))
    if keys and isinstance(widget, QTableWidget):
        widget.setHorizontalHeaderLabels([tr(k, lang=lang) for k in keys])


def retranslate_tree(root: QWidget, lang: str, skip: Optional[Iterable[QWidget]] = None) -> None:
    """刷新 root 自身及其全部子孙控件上通过 bind_* 登记的文案。

    Args:
        root: 任意 QWidget（通常是某个 Tab）
        lang: "zh" / "en"
        skip: 需要跳过的控件集合（如用户自定义模板按钮等用户内容）
    """
    if root is None:
        return
    skipped = set(skip) if skip else set()
    if root not in skipped:
        retranslate_widget(root, lang)
    for widget in root.findChildren(QWidget):
        if widget not in skipped and not widget.property("i18n_user_content"):
            retranslate_widget(widget, lang)
