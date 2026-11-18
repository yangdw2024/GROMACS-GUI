# 正式版本发布检查清单与准出准则
## Release Checklist & Production Quality Gates

---

## 一、v4.4.0-rc.1 发布前全项门禁检验结果

| 门禁条目 | 检验内容 | 判定状态 | 真实证据 |
|:---|:---|:---:|:---|
| **Gate 1** | 代码与依赖审查 (L1) | **PASS** | 全部 `.py` 文件通过 `py_compile`；依赖清晰声明于 `requirements.txt` 与 `pyproject.toml` |
| **Gate 2** | 自动化测试全绿 (L2) | **PASS** | 本地 **198 passed, 6 skipped**；GitHub Actions 4 路矩阵 (`ubuntu` & `windows` × `3.11 / 3.12`) 全绿 |
| **Gate 3** | GUI 功能与生命周期 (L3) | **PASS** | 七大页面独立测试通过；`GromacsWorker` 严格区分成功/停止/失败/未知状态 |
| **Gate 4** | 科研可靠性闭环 (L4) | **PASS** | SA 逐轮结构继承、CPT 隔离、`-maxwarn` 安全上限、后置物理自检与 Z 轴排序完备 |
| **Gate 5** | 视觉体验与 DPI (L5) | **PASS** | 880×620 ~ 1920×1080、深浅主题、现代/经典布局实拍与零重叠测试通过 |
| **Gate 6** | 文档与国际化 (L6) | **PASS** | 中英文界面切换、旧 JSON 兼容加载、`README.md`/`README_EN.md`/`CHANGELOG.md` 齐全 |
| **Gate 7** | 生产包构建与干净启动 (L7) | **PASS (便携包)** | `GROMACS-GUI-v4.4.0-rc.1-win64-portable.zip` 构建完成，干净解压执行 `--smoke-test` 通过 |
| **Gate 8** | 安全、隐私与许可证 (L8) | **PASS** | 不含任何科研轨迹/密钥/GROMACS 第三方二进制；**已按著作权人决策统一为非商业授权协议 Non-Commercial 1.0**（`LICENSE`、`version.config`、`pyproject.toml` 与 `source/gui/app.py` 完全一致） |

---

## 二、门禁决策结论

Gate 1 ~ Gate 8 已全部通过（Gate 8 许可证冲突已统一为 **GROMACS-GUI 非商业科研与个人使用许可协议 v1.0**）。因本机缺少 `iscc.exe` 编译 Inno 安装向导及真实外部 `gmx_MMPBSA` 包在线验证，当前继续以独立免安装便携版 `.zip` 作为交付载体；完成真实模拟验收后即可从 `dev` 合入 `master` 发布 `v4.4.0` 正式稳定版。
