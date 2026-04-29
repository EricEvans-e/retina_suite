# retina_suite

`retina_suite` 是一个面向 `RK3588S` 开发板的眼底多模型综合推理工程。它将仓库中的 5 个已有项目统一到一个新的运行框架中，通过同一套配置、同一套病例清单、同一套调度逻辑和同一套报告输出机制，完成多模型推理与综合结果汇总。

当前项目已经调整为自包含部署形态：

- 运行所需的模型与关键静态资源已经复制到 `retina_suite/assets/`
- 示例图片也已经复制到 `retina_suite/assets/examples/images/`
- 默认配置只引用 `retina_suite` 内部路径
- 将 `retina_suite/` 整个目录拷贝到 RK3588S 开发板即可运行
- 不再需要把 `DeepSee/`、`FLAIR/`、`gardnet/`、`lwnet/`、`Vessel/` 目录一起部署到板端

当前已接入的模型能力如下：

- `DeepSee`
  用于 AMD 风险相关的双眼综合评分
- `FLAIR`
  用于眼底疾病零样本分类
- `gardnet`
  用于青光眼参考二分类
- `lwnet`
  用于血管分割与动静脉分割
- `Vessel`
  用于血管分割

## 1. 项目目标

本项目的目标不是重新训练模型，而是把已有的 RKNN 板端推理能力整合为一个实际可部署的综合工程：

- 用统一 CLI 管理单病例和批量病例执行
- 用统一 YAML 配置控制模型、路径、阈值和输出格式
- 用统一病例清单 `manifest` 描述左右眼输入
- 用统一结果结构收集各模块输出
- 用统一报告层生成 `JSON`、`CSV`、`Markdown`、`PDF`
- 面向 `RK3588S + rknn_toolkit_lite2` 的实际板端运行

## 2. 目录结构

```text
retina_suite/
├─ assets/
│  ├─ examples/
│  │  └─ images/
│  ├─ models/
│  │  ├─ deepsee/
│  │  ├─ flair/
│  │  ├─ gardnet/
│  │  ├─ lwnet/
│  │  └─ vessel/
│  └─ README.md
├─ cases/
│  └─ examples/
│     ├─ dual_eye.yaml
│     └─ single_eye.yaml
├─ configs/
│  ├─ rk3588s.default.yaml
│  └─ profiles/
│     ├─ full_screening.yaml
│     └─ segmentation_only.yaml
├─ src/
│  └─ retina_suite/
│     ├─ adapters/
│     ├─ cli/
│     ├─ core/
│     ├─ reporting/
│     └─ templates/
├─ tests/
├─ pyproject.toml
├─ requirements.txt
└─ README.md
```

各目录作用：

- `configs/`
  应用主配置和 profile 配置
- `cases/examples/`
  示例病例清单
- `src/retina_suite/adapters/`
  对 5 个模型项目的统一适配层
- `src/retina_suite/core/`
  配置、manifest、数据模型、路径管理、调度器
- `src/retina_suite/reporting/`
  JSON、CSV、Markdown、PDF 报告写出逻辑
- `src/retina_suite/templates/`
  Markdown 报告模板
- `tests/`
  配置、适配器、调度、报告基础测试

## 3. 运行环境

### 3.1 板端环境

目标环境为：

- `RK3588S`
- Python `3.8+`
- 已安装 `rknn_toolkit_lite2`
- 已安装 `numpy`
- 已安装 `opencv-python`

如果要生成正式 PDF，推荐安装：

- `reportlab`

如果未安装 `reportlab`，当前代码会降级生成一个最小可打开的 PDF 文件，确保流程不断。

### 3.2 Python 依赖

`retina_suite/requirements.txt` 中当前列出的依赖为：

```txt
numpy
opencv-python
PyYAML
reportlab
```

推荐在板端或目标 Python 环境中执行：

```bash
cd retina_suite
pip install -r requirements.txt
```

## 4. 安装与启动

### 4.0 最终部署形态

最终部署时，板端只需要这一份目录：

```text
retina_suite/
```

你不需要再把以下旧项目一起拷贝到开发板：

- `DeepSee/`
- `FLAIR/`
- `gardnet/`
- `lwnet/`
- `Vessel/`

因为当前默认配置已经改为只读取：

- `assets/models/...`
- `assets/examples/...`
- `src/retina_suite/templates/...`

### 4.1 从源码运行

在仓库根目录执行：

```bash
cd retina_suite
```

Windows PowerShell 下，先设置环境变量：

```bash
$env:PYTHONPATH='src'
```

然后执行命令。

校验配置与 manifest：

```bash
python -m retina_suite.cli.main validate \
  --config configs/rk3588s.default.yaml \
  --manifest cases/examples/dual_eye.yaml
```

单病例运行：

```bash
python -m retina_suite.cli.main run \
  --config configs/rk3588s.default.yaml \
  --manifest cases/examples/dual_eye.yaml \
  --profile full_screening
```

批量运行：

```bash
python -m retina_suite.cli.main batch \
  --config configs/rk3588s.default.yaml \
  --manifest-dir cases/examples \
  --profile full_screening
```

如果你是在 Linux 或 Bash 环境下运行，等价写法是：

```bash
PYTHONPATH=src python -m retina_suite.cli.main validate --config configs/rk3588s.default.yaml --manifest cases/examples/dual_eye.yaml
```

也可以直接使用包入口：

```bash
PYTHONPATH=src python -m retina_suite validate --config configs/rk3588s.default.yaml --manifest cases/examples/dual_eye.yaml
```

### 4.2 作为命令行脚本安装

如果希望使用 `retina-suite` 命令：

```bash
cd retina_suite
pip install -e . --no-build-isolation
```

安装后可直接运行：

```bash
retina-suite run --config configs/rk3588s.default.yaml --manifest cases/examples/dual_eye.yaml --profile full_screening
```

## 5. CLI 命令说明

### 5.1 `validate`

用途：

- 校验主配置文件可否正常加载
- 校验病例清单格式是否正确
- 检查相对路径是否会被正确解析

示例：

```bash
python -m retina_suite.cli.main validate \
  --config configs/rk3588s.default.yaml \
  --manifest cases/examples/dual_eye.yaml
```

### 5.2 `run`

用途：

- 执行单个病例
- 调用 profile 中配置的所有模块
- 生成该病例的结构化结果和报告

示例：

```bash
python -m retina_suite.cli.main run \
  --config configs/rk3588s.default.yaml \
  --manifest cases/examples/dual_eye.yaml \
  --profile full_screening
```

### 5.3 `batch`

用途：

- 批量执行某个目录下的所有 `*.yaml` 病例清单
- 为每个病例分别生成输出
- 额外生成批量汇总 `batch_summary.csv`

示例：

```bash
python -m retina_suite.cli.main batch \
  --config configs/rk3588s.default.yaml \
  --manifest-dir cases/examples \
  --profile segmentation_only
```

## 6. 配置文件说明

主配置文件位于：

- `configs/rk3588s.default.yaml`

其结构如下：

```yaml
runtime:
  continue_on_error: true
  language: zh-CN

paths:
  output_root: ../outputs

profiles:
  default: full_screening
  available:
    full_screening: profiles/full_screening.yaml
    segmentation_only: profiles/segmentation_only.yaml

modules:
  deepsee:
    ...
  flair:
    ...
  gardnet:
    ...
  lwnet_vessel:
    ...
  lwnet_av:
    ...
  vessel:
    ...

reports:
  csv: true
  markdown: true
  pdf: true
  embed_images: true
  template: ../src/retina_suite/templates/report.md.j2

logging:
  level: INFO
```

### 6.1 `runtime`

- `continue_on_error`
  某模块失败时是否继续执行后续模块
- `language`
  报告语言标记，当前首版以中文为主

### 6.2 `paths`

- `output_root`
  输出根目录

### 6.3 `profiles`

用于定义不同调度方案。

当前内置两个 profile：

- `full_screening`
  全量综合流程
- `segmentation_only`
  只跑分割相关模块

### 6.4 `modules`

每个模块都在这里配置自己的模型路径与推理参数。

例如：

- `deepsee.model_dir`
  DeepSee 的 RKNN 模型目录
- `flair.model`
  FLAIR 的 RKNN 模型文件
- `flair.text_embeddings`
  FLAIR 文本嵌入文件
- `gardnet.weights`
  gardnet 集成权重
- `lwnet_vessel.bin_thresh`
  lwnet 血管分割阈值
- `vessel.threshold`
  Vessel 分割阈值

### 6.5 `reports`

- `csv`
  是否生成 CSV
- `markdown`
  是否生成 Markdown
- `pdf`
  是否生成 PDF
- `embed_images`
  PDF 中是否嵌入图片
- `template`
  Markdown 模板路径

## 7. Profile 说明

### 7.1 `full_screening`

模块顺序：

1. `deepsee`
2. `flair`
3. `gardnet`
4. `lwnet_vessel`
5. `lwnet_av`
6. `vessel`

适用场景：

- 双眼输入较完整
- 需要全量综合结果
- 需要综合结论和多格式报告

### 7.2 `segmentation_only`

模块顺序：

1. `lwnet_vessel`
2. `lwnet_av`
3. `vessel`

适用场景：

- 只关心血管和动静脉分割
- 单眼病例
- 板端快速处理分割任务

## 8. 病例清单 manifest 说明

病例输入统一采用 YAML manifest，不再依赖目录名猜测。

标准结构如下：

```yaml
case_id: case-001
patient_id: patient-001
eyes:
  left:
    fundus: /path/to/left.jpg
    cropped: /path/to/left_crop.jpg
    fov_mask: /path/to/left_mask.png
  right:
    fundus: /path/to/right.jpg
    cropped: /path/to/right_crop.jpg
    fov_mask: /path/to/right_mask.png
metadata:
  age: 63
  sex: male
```

字段说明：

- `case_id`
  病例唯一编号
- `patient_id`
  患者或样本编号
- `eyes.left.fundus`
  左眼原始眼底图
- `eyes.left.cropped`
  左眼裁剪图，可选
- `eyes.left.fov_mask`
  左眼 FOV mask，可选
- `eyes.right.*`
  右眼对应输入
- `metadata`
  任意附加信息，原样写入报告

### 8.1 路径规则

- 支持绝对路径
- 支持相对路径
- 相对路径会相对于 manifest 文件所在目录解析

### 8.2 双眼与单眼规则

- `DeepSee` 需要左右眼都提供 `fundus`
- `FLAIR`、`gardnet`、`lwnet`、`Vessel` 可在只有一只眼时运行
- 如果只提供单眼，`DeepSee` 会标记为 `skipped`

## 9. 输出结果说明

默认输出目录结构：

```text
outputs/
└─ {run_id}/
   ├─ batch_summary.csv
   └─ {case_id}/
      ├─ result.json
      ├─ summary.csv
      ├─ report.md
      ├─ report.pdf
      └─ artifacts/
         ├─ deepsee/
         ├─ flair/
         ├─ gardnet/
         ├─ lwnet_vessel/
         ├─ lwnet_av/
         └─ vessel/
```

### 9.1 `result.json`

最完整的结构化输出，包含：

- 病例信息
- 各模块结果
- 综合结论
- 已生成的报告路径

这是所有其他报告格式的基础来源。

### 9.2 `summary.csv`

单病例汇总 CSV，每行对应一个模块，方便快速查看：

- 模块名
- 状态
- 摘要
- 耗时
- 错误信息

### 9.3 `report.md`

Markdown 报告，适合：

- 存档
- 转换
- 二次编辑
- 在 IDE 或 Git 平台浏览

### 9.4 `report.pdf`

PDF 报告，适合：

- 板端直接交付
- 归档打印
- 非技术人员查看

### 9.5 `artifacts/`

保存各模块产生的图像工件，例如：

- `lwnet_vessel_prob.png`
- `lwnet_vessel_bin.png`
- `lwnet_av_prob.png`
- `lwnet_av_color.png`
- `vessel_segmentation.png`

## 9.6 终端输出与文件输出

运行 `validate` 时：

- 主要输出是终端中的 JSON

运行 `run` 时：

- 会在终端打印该病例的 JSON 结果
- 同时会在 `outputs/{run_id}/{case_id}/` 下生成文件

运行 `batch` 时：

- 会在终端打印所有病例的 JSON 列表
- 同时会在 `outputs/{run_id}/` 下生成批量结果

如果你感觉“终端没有明显输出”，优先检查：

- 当前是否是在 PowerShell 中错误使用了 `PYTHONPATH=src ...` 写法
- 是否已经正确执行过 `$env:PYTHONPATH='src'`
- `outputs/` 目录下是否已经生成结果文件

## 10. 各模块输出含义

### 10.1 DeepSee

输出内容：

- `simplified_score`
- `risk_factors`
- 每个子模型的左右眼结果与概率

说明：

- 当前实现采用简化评分逻辑
- 缺少任一眼底图时会跳过

### 10.2 FLAIR

输出内容：

- `best_label`
- `best_probability`
- `top_k`
- 全类别概率

说明：

- 当前默认使用左眼，若左眼缺失则回退右眼
- 主要用于疾病类别参考，不替代临床诊断

### 10.3 gardnet

输出内容：

- `prediction`
- `label`
- `confidence`
- 三个子模型的集成概率

说明：

- 使用原图、极坐标图和裁剪图三路集成
- 如果没有裁剪图，当前实现会退回使用原图

### 10.4 lwnet

分为两个逻辑模块：

- `lwnet_vessel`
- `lwnet_av`

`lwnet_vessel` 输出：

- 血管概率图
- 血管二值图
- 血管占比

`lwnet_av` 输出：

- 动静脉概率图
- 动静脉彩色图
- 动脉占比
- 静脉占比

### 10.5 Vessel

输出内容：

- 单通道血管分割图
- 血管占比
- 分割阈值

## 11. 报告综合结论说明

系统会根据模块结果自动生成一段规则化的综合摘要。

当前规则为：

- `DeepSee` 提供 AMD 风险摘要
- `FLAIR` 提供首选疾病类别参考
- `gardnet` 提供青光眼参考结果
- `lwnet` 和 `Vessel` 提供血管结构与占比信息

注意：

- 当前综合结论是规则汇总，不是新的融合模型
- 文本结论固定会标注“仅供参考，非最终医学诊断”

## 12. 运行时模型资产

当前综合工程已经将运行必需资产直接内置到项目内部，路径如下：

- `assets/models/deepsee/`
- `assets/models/flair/`
- `assets/models/gardnet/`
- `assets/models/lwnet/`
- `assets/models/vessel/`
- `assets/examples/images/`
- `src/retina_suite/templates/`

也就是说，最终部署时只需要拷贝整个 `retina_suite/`。

无需打包的内容：

- 训练代码
- ONNX 导出脚本
- 校准脚本
- 研究复现实验文件

## 13. 测试

当前已包含基础自动化测试，覆盖：

- 配置加载
- manifest 解析
- 适配器错误路径
- 调度器报告生成

执行方式：

```bash
python -m unittest discover -s tests -v
```

语法检查：

```bash
python -m compileall src tests
```

## 14. 常见问题

### 14.1 提示模型文件不存在

检查：

- `configs/rk3588s.default.yaml` 中的路径是否正确
- 当前工作目录是否为 `retina_suite/`
- 模型文件是否真的在仓库中存在

### 14.2 提示 `opencv-python is required`

说明当前 Python 环境未安装 OpenCV。执行：

```bash
pip install opencv-python
```

### 14.3 提示 `rknnlite` 或 `rknn_toolkit_lite2` 导入失败

说明当前环境不是板端运行环境，或者未安装板端 RKNN Lite 包。

### 14.4 PDF 无法正常嵌图

检查：

- 是否安装 `reportlab`
- 对应 artifact 图片是否生成成功
- `reports.embed_images` 是否为 `true`

### 14.5 单眼病例为什么没有 DeepSee 结果

因为 `DeepSee` 依赖双眼输入，当前设计下会返回 `skipped`，这是预期行为。

## 15. 已知限制

- 当前批量模式只扫描 `manifest-dir` 下的 `*.yaml`
- 当前综合结论为规则化文本，不是学习式融合
- 当前 FLAIR 默认只取一只眼图像进行分类
- 当前 Markdown 报告模板是简单模板，未做复杂排版
- 当前 PDF 在无 `reportlab` 时会退化为最小 PDF
- 当前适配器主要关注板端推理，不包含训练与模型转换流程

## 16. 后续建议

如果后续继续扩展，优先建议：

1. 增加更严格的配置校验
2. 增加实机结果一致性测试
3. 增加 HTML 报告或 Web UI
4. 将综合结论规则抽成独立可配置模板
5. 增加部署打包脚本与最终板端目录清理脚本

## 17. 相关文件

- 主入口：`src/retina_suite/cli/main.py`
- 调度器：`src/retina_suite/core/scheduler.py`
- 默认配置：`configs/rk3588s.default.yaml`
- 内置资产说明：`assets/README.md`
- Markdown 模板：`src/retina_suite/templates/report.md.j2`
- 技术文档：`TECHNICAL.md`

如果你要维护或二次开发这个工程，建议继续阅读同目录下的 `TECHNICAL.md`。
