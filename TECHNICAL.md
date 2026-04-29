# retina_suite 技术文档

本文档面向开发者、维护者和后续扩展人员，描述 `retina_suite` 的架构、模块边界、核心数据结构、运行流程、错误处理策略与扩展方式。

当前版本的一个重要前提是：

- `retina_suite` 已经被改造成自包含部署工程
- 运行所需模型和关键静态资源已复制到项目内部
- 默认运行不再依赖仓库中其他旧项目目录

## 1. 设计目标

`retina_suite` 的技术目标是把多个互相独立的板端推理脚本整合为一个统一工程，同时尽量不破坏原项目中的核心推理逻辑。

设计原则如下：

- 统一入口
  所有调用都经过同一 CLI
- 统一输入
  所有病例都用同一种 manifest 描述
- 统一输出
  所有模块都返回同一种 `ModuleResult`
- 统一调度
  由同一个调度器按 profile 顺序执行
- 统一报告
  所有导出文件都从同一份结构化数据生成
- 最小侵入
  尽量复用原有 RKNN 推理逻辑，只做适配包装

## 2. 总体架构

整体分为 5 层：

```text
CLI Layer
  -> Config / Manifest Layer
    -> Scheduler Layer
      -> Adapter Layer
        -> Reporting Layer
```

对应源码目录：

```text
src/retina_suite/
├─ cli/
├─ core/
├─ adapters/
├─ reporting/
└─ templates/
```

### 2.1 CLI Layer

负责：

- 解析命令行参数
- 加载配置和 profile
- 加载 manifest
- 调用调度器
- 输出最终 JSON 到标准输出

入口文件：

- `src/retina_suite/cli/main.py`

### 2.2 Config / Manifest Layer

负责：

- 加载应用配置
- 加载 profile
- 加载病例清单
- 解析相对路径为绝对路径

核心文件：

- `src/retina_suite/core/config.py`
- `src/retina_suite/core/manifest.py`

### 2.3 Scheduler Layer

负责：

- 根据 profile 决定模块执行顺序
- 为每个病例创建输出目录
- 依次调用适配器
- 控制失败是否中断
- 统一生成各类报告

核心文件：

- `src/retina_suite/core/scheduler.py`
- `src/retina_suite/core/paths.py`

### 2.4 Adapter Layer

负责：

- 封装每个旧项目的板端推理逻辑
- 将原本脚本式推理改为统一接口调用
- 把原始结果映射为 `ModuleResult`
- 将生成的图片或其他文件写入模块工件目录

核心目录：

- `src/retina_suite/adapters/`

### 2.5 Reporting Layer

负责：

- 将 `CaseReport` 写出为 `JSON`
- 将 `CaseReport` 写出为 `CSV`
- 将 `CaseReport` 渲染为 `Markdown`
- 将 `CaseReport` 输出为 `PDF`
- 生成规则化综合结论

核心目录：

- `src/retina_suite/reporting/`

## 3. 核心数据模型

### 3.1 `CaseManifest`

定义位置：

- `src/retina_suite/core/manifest.py`

用途：

- 描述一个病例的全部输入信息
- 作为调度器和所有适配器的统一输入对象

结构要点：

- `case_id`
- `patient_id`
- `eyes.left`
- `eyes.right`
- `metadata`
- `manifest_path`

其中 `eyes.left/right` 由 `EyeInput` 表示，包含：

- `fundus`
- `cropped`
- `fov_mask`

### 3.2 `ModuleResult`

定义位置：

- `src/retina_suite/core/models.py`

用途：

- 表示单个模块的统一输出
- 屏蔽不同旧项目之间的结果差异

字段：

- `module_name`
- `status`
- `summary`
- `metrics`
- `artifacts`
- `timing_ms`
- `error`

状态语义：

- `success`
  模块成功执行并产出结果
- `failed`
  模块尝试执行但失败
- `skipped`
  模块按规则跳过，例如缺少必要输入

### 3.3 `ArtifactRef`

定义位置：

- `src/retina_suite/core/models.py`

用途：

- 统一描述图片或其他产物

字段：

- `name`
- `path`
- `kind`
- `description`

### 3.4 `CaseReport`

定义位置：

- `src/retina_suite/core/models.py`

用途：

- 汇聚单病例的全部模块结果
- 作为报告层的统一输入

字段：

- `case_info`
- `module_results`
- `overall_conclusion`
- `generated_files`

## 4. 配置系统设计

### 4.1 主配置 `AppConfig`

定义位置：

- `src/retina_suite/core/config.py`

字段：

- `runtime`
- `paths`
- `profiles`
- `modules`
- `reports`
- `logging`
- `config_path`

关键方法：

- `resolve_path`
  用于把相对路径解析成绝对路径
- `module_config`
  获取某模块的配置，并解析相关路径
- `profile_path`
  获取 profile 配置文件路径
- `report_path`
  获取报告模板路径

### 4.2 Profile 机制

Profile 用于定义模块执行组合，而不是重复一份完整主配置。

例如：

- `full_screening`
- `segmentation_only`

这种设计的好处：

- 主配置只维护模型参数和路径
- profile 只维护模块顺序和启用集合
- 切换工作流时不需要复制整份配置

## 5. 调度器设计

### 5.1 调度器职责

调度器 `RetinaScheduler` 负责：

- 初始化当前 `run_id`
- 为病例创建输出目录
- 读取 profile 中的模块顺序
- 顺序执行模块
- 收集所有 `ModuleResult`
- 调用报告层写出文件

### 5.2 为什么选择顺序调度

虽然 RK3588S 具备多核 NPU，但模块间仍然采用顺序调度，原因如下：

- 多模型并发占用会增加内存和 runtime 冲突风险
- 多个旧项目原本就没有为全局并发设计
- 某些模块内部已支持多核 NPU 绑定
- 顺序调度更容易稳定部署和排查问题

因此当前策略是：

- 模块之间顺序执行
- 模块内部保留各自的 NPU 策略

### 5.3 `continue_on_error`

当某模块失败时：

- 如果 `continue_on_error: true`
  调度器继续后续模块
- 如果 `continue_on_error: false`
  调度器在当前模块失败后终止后续执行

当前默认值为 `true`，因为综合系统更重视“尽可能多地产出有效结果”。

## 6. 适配器设计

所有适配器都继承同一个抽象基类：

- `src/retina_suite/adapters/base.py`

统一接口：

```python
def run(self, manifest, module_config, artifact_dir) -> ModuleResult:
    ...
```

统一辅助方法：

- `skipped`
- `failed`
- `ensure_file`

### 6.1 DeepSeeAdapter

文件：

- `src/retina_suite/adapters/deepsee.py`

设计说明：

- 从旧脚本中提取出 `DeepSeeNetRunner`
- 保留 3 个子模型：
  - `drusen`
  - `pigment`
  - `advanced_amd`
- 保留简化评分逻辑
- 统一输出到 `ModuleResult.metrics`

输入要求：

- 左右眼都必须提供 `fundus`

跳过条件：

- 只要缺一只眼，就 `skipped`

### 6.2 FlairAdapter

文件：

- `src/retina_suite/adapters/flair.py`

设计说明：

- 保留原先 `classify` 模式
- 不在默认综合流程里输出 `feature` 模式结果
- 默认按左眼优先、右眼回退选择单张图像

输出重点：

- `best_label`
- `best_probability`
- `top_k`
- 全类别概率

### 6.3 GardNetAdapter

文件：

- `src/retina_suite/adapters/gardnet.py`

设计说明：

- 保留 3 路集成：
  - `original`
  - `polar`
  - `cropped`
- 保留权重平均
- 保留模块内部多 NPU 核绑定能力

输入优先级：

- 主图优先取左眼 `fundus`
- 裁剪图优先取左眼 `cropped`
- 若缺少裁剪图，则退回原图

### 6.4 LWNetAdapter

文件：

- `src/retina_suite/adapters/lwnet.py`

设计说明：

- 一个适配器承担两种任务：
  - `vessel`
  - `av`
- 通过 `module_config["task"]` 区分

输出工件：

- `vessel` 任务输出概率图和二值图
- `av` 任务输出概率图和伪彩色图

辅助逻辑：

- 支持 FOV mask 裁剪
- 支持阈值控制
- 支持自动或指定 NPU core

### 6.5 VesselAdapter

文件：

- `src/retina_suite/adapters/vessel.py`

设计说明：

- 封装单模型血管分割
- 输出单张分割图和血管占比
- 结构简单，适合作为一个稳定基线分割模块

## 7. 报告系统设计

### 7.1 报告生成顺序

当前报告生成顺序是：

1. 先构造 `CaseReport`
2. 先写出 `result.json`
3. 按配置开关决定是否写出 `CSV`
4. 按配置开关决定是否写出 `Markdown`
5. 按配置开关决定是否写出 `PDF`

其中 `result.json` 是唯一的结构化真源。

### 7.2 JSON 报告

文件：

- `src/retina_suite/reporting/json_report.py`

特点：

- 结构最完整
- 最适合作为后续接口、数据库入库或二次分析输入

### 7.3 CSV 报告

文件：

- `src/retina_suite/reporting/csv_report.py`

特点：

- 面向快速浏览
- 提供单病例摘要 CSV
- 提供批量 `batch_summary.csv`

### 7.4 Markdown 报告

文件：

- `src/retina_suite/reporting/md_report.py`
- `src/retina_suite/templates/report.md.j2`

特点：

- 易读
- 易改
- 适合二次转 HTML 或人工编辑

当前模板引擎不是完整的 Jinja 执行器，而是简单的占位符替换。当前支持的占位符包括：

- `{{case_id}}`
- `{{patient_id}}`
- `{{overall_conclusion}}`
- `{{module_sections}}`

### 7.5 PDF 报告

文件：

- `src/retina_suite/reporting/pdf_report.py`

设计说明：

- 优先使用 `reportlab`
- 若环境中没有 `reportlab`，则自动降级为最小 PDF 写出

正式模式特点：

- 支持文字段落
- 支持嵌图
- 适合板端直接生成交付文件

降级模式特点：

- 不依赖额外库
- 只保证生成可打开 PDF
- 适合在依赖不完整时保持流程可用

### 7.6 综合结论生成

文件：

- `src/retina_suite/reporting/summary_rules.py`

当前不是学习式融合，而是规则汇总：

- `deepsee` -> AMD 风险评分摘要
- `flair` -> 首选类别摘要
- `gardnet` -> 青光眼参考摘要
- `lwnet_vessel` -> 血管占比摘要
- `lwnet_av` -> 动静脉占比摘要
- `vessel` -> 血管占比摘要

这样设计的理由：

- 可解释
- 稳定
- 不引入新的训练依赖
- 不掩盖原模型结论来源

## 8. 输出目录设计

输出目录由 `OutputManager` 统一创建。

定义位置：

- `src/retina_suite/core/paths.py`

目录形态：

```text
outputs/{run_id}/{case_id}/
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

设计好处：

- 单次运行隔离
- 单病例隔离
- 工件按模块隔离
- 后续便于清理和归档

## 9. 错误处理策略

### 9.1 结构化失败

适配器在失败时不会直接抛异常给最终用户，而是尽量返回：

- `status = failed`
- `summary = xxx failed`
- `error = 具体错误信息`

这样做的好处是：

- 报告仍可生成
- 批量任务不会因为一个病例完全失效
- 更适合板端长流程运行

### 9.2 跳过而不是失败

对于“输入不满足模块先决条件”的场景，优先使用 `skipped`，例如：

- 单眼病例跑 `DeepSee`

这类情况不应视为系统异常。

### 9.3 依赖缺失

当前部分适配器对 `opencv-python` 是运行时依赖，因此代码中采用：

- 尝试导入
- 失败时在运行阶段返回清晰错误

同理，PDF 层对 `reportlab` 也采用降级策略。

## 10. 测试设计

测试目录：

- `tests/`

当前测试覆盖：

- 配置和 profile 加载
- manifest 路径解析
- manifest 缺字段错误
- 适配器跳过与失败路径
- 调度器报告生成

执行方式：

```bash
python -m unittest discover -s tests -v
```

当前测试定位是：

- 验证统一框架主链路
- 不依赖真实 RKNN 板端环境
- 不依赖真实模型推理

换句话说，当前测试更多是“框架测试”，不是“实机性能测试”。

## 11. 与旧项目的关系

当前工程的策略不是删除旧项目，而是：

1. 保留旧目录作为参考资产
2. 在新工程中复制必要推理逻辑
3. 用适配器层进行统一封装

这样做的原因：

- 降低迁移风险
- 方便结果对齐
- 便于回查原始逻辑

但在部署层面，当前工程已经完成进一步收口：

- 运行所需模型和关键资源已经复制进 `retina_suite/assets/`
- 板端只需要 `retina_suite/` 目录
- 不再要求把旧项目目录一起复制到开发板

因此“旧项目仍保留”的含义只针对当前源码仓库的参考关系，不针对最终板端部署包。

## 11.1 内置运行时资产

当前内置资产位置如下：

- `assets/models/deepsee/`
- `assets/models/flair/`
- `assets/models/gardnet/`
- `assets/models/lwnet/`
- `assets/models/vessel/`
- `assets/examples/images/`

其中：

- `DeepSee` 仅内置当前适配器实际使用的 3 个模型
- `FLAIR` 内置模型、文本嵌入和推理配置
- `gardnet` 内置 3 路集成模型
- `lwnet` 内置血管分割和动静脉分割模型
- `Vessel` 内置单模型血管分割

这保证了 `configs/rk3588s.default.yaml` 只引用项目内部路径。

## 12. 扩展新模块的方法

如果要新增一个新模型模块，建议按以下步骤：

1. 在 `adapters/` 中新增一个适配器文件
2. 继承 `BaseAdapter`
3. 实现 `run(manifest, module_config, artifact_dir) -> ModuleResult`
4. 在 `scheduler.py` 的 `self.adapters` 中注册新模块名
5. 在主配置 `modules:` 中新增该模块参数
6. 在某个 profile 中把该模块加入模块列表
7. 如有需要，在 `summary_rules.py` 中补充综合结论逻辑
8. 为其补一份测试

### 12.1 新适配器必须遵守的约束

- 不直接 `print` 作为业务结果输出
- 结果必须转成 `ModuleResult`
- 图片工件必须写到 `artifact_dir`
- 失败必须尽量结构化返回
- 不得直接在适配器中写死特定病例路径

## 13. 维护建议

### 13.1 推荐优先维护项

- 配置路径正确性
- 板端模型资产位置
- 适配器与原始脚本的一致性
- 输出路径稳定性
- 报告模板与综合结论规则

### 13.2 推荐后续重构项

- 引入更严格的 schema 校验
- 引入更完整的模板渲染系统
- 把报告层改为更强的模板化系统
- 加入真正的批量进度日志和运行统计
- 加入 HTML 报告
- 加入部署包清理脚本

## 14. 已知实现边界

当前实现中，以下边界是明确的：

- 不负责训练
- 不负责 ONNX 导出
- 不负责 RKNN 转换
- 不负责数据库
- 不负责 Web 服务
- 不负责新的医学融合模型

这意味着 `retina_suite` 当前定位是：

- 板端推理统一执行框架
- 多模块结果汇总与报告框架

## 15. 实机验证建议

在 RK3588S 上建议按以下顺序验证：

1. `validate`
   验证配置和 manifest 无误
2. `segmentation_only`
   先跑较稳定的分割流程
3. `full_screening`
   再跑全量流程
4. 查看输出目录
   确认 `result.json`、`summary.csv`、`report.md`、`report.pdf`
5. 检查 NPU 负载
   确认模型确实在板端 NPU 上运行

## 16. 关键源码入口

- CLI：
  `src/retina_suite/cli/main.py`
- 配置：
  `src/retina_suite/core/config.py`
- Manifest：
  `src/retina_suite/core/manifest.py`
- 调度器：
  `src/retina_suite/core/scheduler.py`
- 数据模型：
  `src/retina_suite/core/models.py`
- 输出目录管理：
  `src/retina_suite/core/paths.py`
- 适配器基类：
  `src/retina_suite/adapters/base.py`
- 报告总结规则：
  `src/retina_suite/reporting/summary_rules.py`

## 17. 总结

`retina_suite` 当前已经具备一个完整综合工程的基本骨架：

- 统一入口
- 统一配置
- 统一输入
- 统一调度
- 统一输出
- 可测试
- 可扩展

它现在适合作为 RK3588S 板端综合推理项目的主工程基础。后续迭代重点应放在：

- 实机结果一致性
- 部署包收缩
- 报告体验增强
- 配置校验增强
- 批量运行稳定性增强
