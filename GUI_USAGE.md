# retina_suite 桌面窗口使用文档

本文档说明 `retina_suite` Tkinter 桌面界面的安装、启动、页面功能、操作流程、输出文件和常见问题。

适用对象：

- 在 Linux 图形桌面环境中操作开发板的使用者
- 需要通过窗口界面完成单例推理、批量推理和结果查看的开发者
- 不希望每次都手写命令行参数的维护人员

## 1. 功能概览

桌面窗口是 `retina_suite` 的图形入口，覆盖三个核心场景：

- `单例运行`
  直接选择左右眼图像和可选的 cropped / mask 输入，界面自动构造病例对象并执行推理
- `批量运行`
  选择一个 manifest 目录，批量执行目录中的 `*.yaml`
- `结果中心`
  浏览历史 `run_id`、查看模块结果、预览 artifact 图片、查看日志和打开输出文件

界面不会修改原有推理和报告链路。它直接复用项目已有的：

- `config`
- `profile`
- `manifest`
- `scheduler`
- `reporting`

因此，GUI 生成的结果目录与 CLI 完全一致。

## 2. 运行环境

### 2.1 推荐环境

- Linux 图形桌面环境
- Python `3.8+`
- 已安装项目依赖
- 已安装 `tkinter`
- 如果希望 PDF 更完整，建议安装 `reportlab`

### 2.2 依赖安装

在项目根目录执行：

```bash
pip install -r requirements.txt
```

如果你是源码方式运行，还需要保证：

```bash
export PYTHONPATH=src
```

或在 PowerShell 中：

```powershell
$env:PYTHONPATH='src'
```

### 2.3 GUI 额外说明

桌面窗口本身不新增重型依赖，使用：

- `Tkinter/ttk`
- 项目现有的 `opencv-python`

如果系统没有 `tkinter`，GUI 将无法启动。

## 3. 启动方式

### 3.1 通过安装后的命令启动

如果项目已经执行过：

```bash
pip install -e . --no-build-isolation
```

可以直接启动：

```bash
retina-suite-gui
```

### 3.2 通过源码直接启动

在项目根目录执行：

```bash
PYTHONPATH=src python -m retina_suite.gui.app
```

如果你使用 Windows PowerShell：

```powershell
$env:PYTHONPATH='src'
python -m retina_suite.gui.app
```

## 4. 启动后的默认行为

GUI 启动后会自动完成以下动作：

- 默认填入 `configs/rk3588s.default.yaml`
- 自动读取可用的 `profile`
- 批量页默认指向 `cases/examples/`
- 单例页默认载入单眼示例
- 自动扫描 `outputs/` 历史结果

如果默认配置文件不存在，界面仍会打开，但需要你手动选择配置文件。

## 5. 界面结构

主窗口包含 3 个页面标签：

- `单例运行`
- `批量运行`
- `结果中心`

窗口底部有状态栏，用于显示：

- 当前是否空闲
- 是否正在运行
- 任务是否完成
- 是否运行失败

## 6. 单例运行页面

### 6.1 页面用途

适用于只运行一个病例，且希望直接选图而不是手写 YAML manifest 的情况。

### 6.2 输入项说明

基础配置：

- `配置文件`
  选择主配置 YAML，例如 `configs/rk3588s.default.yaml`
- `Profile`
  从当前配置中读取的 profile，例如 `full_screening`
- `case_id`
  当前病例编号
- `patient_id`
  当前患者或样本编号

左眼输入：

- `Fundus`
  左眼原始图像，必填或右眼 Fundus 至少一侧必填
- `Cropped`
  左眼裁剪图，可选
- `FOV Mask`
  左眼视野 mask，可选

右眼输入：

- `Fundus`
  右眼原始图像，可选
- `Cropped`
  右眼裁剪图，可选
- `FOV Mask`
  右眼视野 mask，可选

Metadata：

- `Metadata JSON`
  附加信息，格式必须是 JSON 对象
  空白时按 `{}` 处理

示例：

```json
{
  "note": "manual test",
  "operator": "orangepi",
  "age": 63
}
```

### 6.3 按钮说明

- `校验输入`
  只检查输入是否合法，不执行推理
- `开始运行`
  在后台线程中执行推理，主窗口不会卡死
- `加载示例单眼`
  自动填入单眼示例图
- `加载示例双眼`
  自动填入双眼示例图
- `清空`
  清空当前表单和反馈区域

### 6.4 校验规则

单例页会检查：

- `case_id` 是否为空
- `patient_id` 是否为空
- 左右眼是否至少提供一张 `fundus`
- 所有非空文件路径是否存在
- `metadata` 是否为合法 JSON 对象

### 6.5 运行结果

运行完成后会：

- 在状态栏显示完成信息
- 自动切换到 `结果中心`
- 自动选中本次 `run_id`
- 自动选中本次 `case_id`

## 7. 批量运行页面

### 7.1 页面用途

适用于目录内已有多个 YAML manifest，需要一次性批量推理的情况。

### 7.2 输入项说明

- `配置文件`
- `Profile`
- `Manifest 目录`

`Manifest 目录` 下只有 `*.yaml` 会被识别和执行。

### 7.3 按钮说明

- `检查目录`
  扫描当前目录中的 `*.yaml` 并显示预览
- `开始批量`
  后台线程执行批量推理
- `打开输出目录`
  打开最近一次任务的输出目录

### 7.4 页面反馈内容

批量页会显示：

- 当前任务状态
- manifest 预览
- `run_id`
- 病例数量
- 成功 / 跳过 / 失败模块总数
- 最近 100 行 `run.log`

### 7.5 批量执行完成后

界面会自动：

- 更新结果中心
- 选中最新 `run_id`
- 切换到 `结果中心`

## 8. 结果中心页面

结果中心用于查看历史输出，不重新推理。

### 8.1 整体布局

结果中心分为三列：

- 左侧：`run_id` 历史列表
- 中间：当前 `run_id` 下的 case 列表
- 右侧：详情标签页

### 8.2 左侧 `run_id` 列表

按时间倒序显示历史运行目录。

每一项包含：

- `run_id`
- case 数量

选择一个 `run_id` 后，中间 case 列表会刷新。

### 8.3 中间 case 列表

每个 case 显示：

- `case_id`
- 成功模块数
- 跳过模块数
- 失败模块数

选择一个 case 后，右侧详情自动更新。

### 8.4 右侧详情标签页

#### `总览`

显示：

- `case_id`
- `patient_id`
- `profile`
- `generated_at`
- `overall_conclusion`
- 输入信息
- 所有模块的执行摘要

#### `模块结果`

每个模块单独一张卡片，显示：

- `module_name`
- `status`
- `timing_ms`
- `summary`
- `error`（如果存在）
- `metrics` 树形结构

这里不会对每个模型做硬编码的专属布局，而是统一展示结构化指标。

#### `Artifacts`

只显示 `kind == image` 的 artifact。

布局包含：

- 模块列表
- 图片列表
- 图片预览区

点击某张图片后，会显示：

- 图片内容
- artifact 名称
- 描述
- 文件路径

#### `日志`

显示当前 `run_id` 的 `run.log` 文本内容。

适合排查：

- 模块运行顺序
- 报告生成异常
- PDF rich render / fallback 情况

#### `文件`

列出当前 case 已生成的文件，例如：

- `result.json`
- `summary.csv`
- `report.md`
- `report.pdf`

支持：

- `打开文件`
- `打开所在目录`

### 8.5 刷新历史

点击结果中心顶部的 `刷新历史` 可重新扫描 `outputs/`。

适用于：

- 其他终端刚执行完任务
- 手动复制了新的输出目录
- 希望重新载入最新结果

## 9. 输出目录说明

GUI 与 CLI 使用同一套输出目录结构。

典型结构如下：

```text
outputs/
└─ {run_id}/
   ├─ run.log
   ├─ batch_summary.csv
   └─ {case_id}/
      ├─ result.json
      ├─ summary.csv
      ├─ report.md
      ├─ report.pdf
      └─ artifacts/
```

### 9.1 `run.log`

记录：

- 模块执行过程
- rich PDF 开始 / 成功 / 失败
- fallback PDF 情况
- 其他异常堆栈

### 9.2 `result.json`

最完整的结构化输出，GUI 的结果中心主要基于它来渲染。

### 9.3 `summary.csv`

按模块汇总当前 case 的结果。

### 9.4 `report.md`

中间文本报告，适合继续编辑或检查输出文字内容。

### 9.5 `report.pdf`

最终报告文件。是否带图取决于 rich PDF 是否成功。

### 9.6 `artifacts/`

模块生成的中间图像或结果图像，例如：

- 血管概率图
- 二值图
- 动静脉彩色图
- vessel segmentation

## 10. 常见工作流程

### 10.1 快速验证单眼示例

1. 启动 GUI
2. 保持默认配置
3. 点击 `加载示例单眼`
4. 点击 `校验输入`
5. 点击 `开始运行`
6. 等待自动跳转到 `结果中心`
7. 查看 `run.log`、`result.json` 和 artifact 图片

### 10.2 快速验证双眼示例

1. 启动 GUI
2. 点击 `加载示例双眼`
3. 选择 `full_screening`
4. 点击 `开始运行`
5. 在 `结果中心` 查看 `deepsee`、`flair`、`gardnet`、`lwnet`、`vessel`

### 10.3 批量执行示例目录

1. 进入 `批量运行`
2. 保持 `Manifest 目录 = cases/examples/`
3. 点击 `检查目录`
4. 点击 `开始批量`
5. 运行完成后在 `结果中心` 浏览各个 case

## 11. PDF 与图片相关说明

### 11.1 为什么有时 PDF 里没有图片

PDF 带图的前提是 rich PDF render 成功。

如果 `run.log` 中出现：

```text
Rich PDF render failed ...
```

则系统会回退到 fallback PDF。fallback PDF 的设计目标只是“保证可打开”，默认不嵌图。

### 11.2 需要检查的条件

确保以下条件成立：

- 已安装 `reportlab`
- `reports.pdf: true`
- `reports.embed_images: true`
- 对应 artifact 图片文件已生成
- `run.log` 中出现 `Rich PDF render succeeded ...`

## 12. 常见问题

### 12.1 GUI 启动失败

检查：

- 是否在图形桌面环境中运行
- Python 是否带 `tkinter`
- `PYTHONPATH` 是否正确设置

### 12.2 Profile 下拉框为空

检查：

- 配置文件是否存在
- 配置文件中的 `profiles.available` 是否正确
- 配置文件是否是合法 YAML

### 12.3 单例页提示文件不存在

说明当前输入路径无效。请检查：

- 文件是否真的存在
- 是否选择了正确的盘符或目录
- 是否误选了被移动或删除的图像

### 12.4 批量页找不到 manifest

检查：

- 目录中是否存在 `*.yaml`
- 是否误选成了上一级目录
- manifest 文件内容是否完整

### 12.5 结果中心没有显示新的运行记录

检查：

- 当前任务是否真的执行完成
- 输出目录是否在 `outputs/`
- 点击一次 `刷新历史`

### 12.6 图片预览为空

检查：

- artifact 是否真的是图片
- artifact 文件是否存在
- OpenCV 是否安装正常

## 13. 当前限制

- 不在 GUI 内嵌 PDF 预览
- 不做 Markdown 富文本渲染
- 不提供完整 config 编辑器
- 单例模式不落地临时 YAML manifest
- 结果中心主要面向本机 `outputs/` 目录，不负责跨机器同步结果

## 14. 推荐使用建议

- 调试新模型时，先用 `单例运行`
- 验证整套流程时，用 `批量运行`
- 查看 rich PDF 是否成功时，优先看 `日志`
- 需要继续分析数据时，以 `result.json` 为准
- 需要交付报告时，优先打开 `report.pdf`

## 15. 相关入口

GUI 入口：

- `retina-suite-gui`
- `python -m retina_suite.gui.app`

核心实现位置：

- `src/retina_suite/gui/app.py`
- `src/retina_suite/gui/controller.py`
- `src/retina_suite/gui/services.py`

如果你后续还要扩展桌面窗口，例如增加配置编辑器、模块开关或更细的图像对比功能，建议从这三个文件开始阅读。
