# Runtime Assets

`retina_suite/assets/` 现在是综合项目的内置运行时资产目录。

这意味着只要将整个 `retina_suite/` 文件夹拷贝到 RK3588S 开发板，就可以直接运行，不再依赖仓库中的 `DeepSee/`、`FLAIR/`、`gardnet/`、`lwnet/`、`Vessel/` 目录。

## 目录结构

```text
assets/
├─ examples/
│  └─ images/
│     ├─ example_cls01.jpg
│     ├─ example_cls02.jpg
│     └─ example_cls03.jpg
└─ models/
   ├─ deepsee/
   │  ├─ advanced_amd_model.rknn
   │  ├─ drusen_model.rknn
   │  └─ pigment_model.rknn
   ├─ flair/
   │  ├─ flair_vision_fp16.rknn
   │  ├─ text_embeddings.npy
   │  ├─ inference_config.json
   │  └─ categories.json
   ├─ gardnet/
   │  ├─ model_original.rknn
   │  ├─ model_polar.rknn
   │  └─ model_cropped.rknn
   ├─ lwnet/
   │  ├─ wnet_drive_fp16.rknn
   │  └─ big_wnet_drive_av_fp16.rknn
   └─ vessel/
      └─ model.rknn
```

## 当前内置内容

### DeepSee

已内置实际运行所需的 3 个模型：

- `drusen_model.rknn`
- `pigment_model.rknn`
- `advanced_amd_model.rknn`

未内置未被当前适配器使用的 `ga_model.rknn` 和 `cga_model.rknn`。

### FLAIR

已内置：

- RKNN 模型
- 文本嵌入文件
- 推理配置
- 类别文件

### gardnet

已内置 3 路集成模型：

- 原图模型
- 极坐标模型
- 裁剪图模型

### lwnet

已内置：

- 血管分割模型
- 动静脉分割模型

### Vessel

已内置血管分割 RKNN 模型。

### 示例图片

已内置 3 张示例图片，用于：

- 快速自检
- 示例 manifest
- 初步验证配置路径

## 部署说明

最终部署时只需要拷贝：

- 整个 `retina_suite/` 目录

不需要再拷贝外部项目目录。

## 体积说明

当前内置模型和资源总体积约为 `223 MB`，属于可直接随工程分发的范围。
