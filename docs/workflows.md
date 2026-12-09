# 工作流与输入约定

所有相对数据路径以下文的工作目录为根。先运行：

```bash
python3 workshop.py init ../blender-workspace
```

这只创建目录与公开下载清单。没有拷贝任何原项目，也没有下载或生成模型。运行过程可能修改选中的场景并写出文件，因此把需要的输入复制到工作目录中。不要把唯一原件放进去。

## 1. 公共示例与检查器

`demo/lathe` 不需要其他输入，读取仓库内合成轮廓，生成闭合旋转曲面、相机、灯光、材质、可编辑工程和检查报告。

```bash
python3 workshop.py run demo/lathe --workspace ../blender-workspace
python3 workshop.py run demo/inspect --workspace ../blender-workspace --input ../blender-workspace/demos/lathe/lathe.blend
```

`demo/inspect` 将 `scene-report.json` 写到工作目录，报告对象、材质、网格拓扑和骨骼名称。它读取当前场景，不保存对输入工程的改动。`nonmanifold_edges` 是直接网格边计数，不是对带修改器模型的完整制造可行性认证。

## 2. 猫咪动捕、骨骼与权重

123 个历史脚本位于 `archive/mocap/`。公共路径迁移约定：

- 原始模型：`inputs/models/puff.fbx`、`inputs/models/model53.glb`。
- 某些控制姿态脚本使用基础工程：`inputs/models/model53_rigify_human_metarig.blend`。
- 主工作工程与检查 JSON：`mocap/output/blender/`。
- glTF 导出：`mocap/output/frontend/models/` 和 `mocap/cat-mocap-real-model/public/models/`。
- 主模型文件名通常为 `model53_rigify_human_metarig.blend`，骨架对象名通常为 `Model53_Rigify_Human_Metarig`。

不同入口代表不同路线：

- `create_puff_armature_plan` → `create_puff_mediapipe_33_skinned_rig` → `step2_cleanup_weights` 是 puff 路线。
- `create_model53_mediapipe_33_weighted` 与 `create_model53_rigify_human_metarig` 是 model53 的不同骨架构建步骤；Rigify 路线需要本地安装并可启用 Rigify。
- `diag_*`、`inspect_*`、`probe_*`、`check_*` 帮助定位骨骼位置、权重、异常连接或材质问题。
- `fix_*`、`rebuild_*`、`temp_*` 通常依赖历史特定网格索引或命名。必须阅读选中脚本，不能对任意模型套用。

部分诊断脚本也会临时改姿态或写报告，不应仅凭名称判断完全无副作用。需要通用只读场景概况时先使用 `demo/inspect`。

例如检查匹配主工程的形变：

```bash
python3 workshop.py show mocap/check_model53_deformation
python3 workshop.py run mocap/check_model53_deformation --workspace ../blender-workspace
```

`add_left_arm_lower_control` 从已加载场景读取骨架、从脚本参数取得输出路径。输入和输出都应为工作目录中的副本：

```bash
python3 workshop.py run mocap/add_left_arm_lower_control --workspace ../blender-workspace --input ../blender-workspace/inputs/models/model53_rigify_human_metarig.blend -- /absolute/path/to/blender-workspace/mocap/output/blender/controlled.blend
```

注意 `--` 后的参数由历史脚本自身解释。控制器不为任意脚本参数提供文件系统沙箱。

## 3. 山谷与林间场景

10 个脚本位于 `archive/landscape/scripts/`。全部场景、报告和渲染保存到 `landscape/`。此路线可能产生大型场景，完整渲染所需时间取决于硬件。

先显式下载公开素材：

```bash
python3 workshop.py run landscape/download_assets --workspace ../blender-workspace
```

清单包含 87 个素材文件；下载器检查原清单 MD5。公开清单还保留可获得的 SHA-256，方便独立复核。使用 `curl` 从 Poly Haven 下载，需要网络连接；不会随 `init` 自动下载。

原流程中的主要阶段为：

1. `landscape/build_valley` → `Morning_Valley_Master.blend`。
2. `landscape/refine_valley` → `Morning_Valley_Refined.blend`。
3. `landscape/finish_valley` → `YuanqiMa_Morning_Valley.blend`。
4. `landscape/art_pass_v2` → `YuanqiMa_Morning_Valley_v2.blend`。
5. `landscape/forest_slice` → `YuanqiMa_Forest_Slice_v3.blend`。
6. `landscape/refine_forest_slice` → `YuanqiMa_Forest_Slice_v4.blend`。
7. `landscape/deliver_forest_slice` → `YuanqiMa_Forest_Slice_v5.blend` 与两幅交付视图。

`render_delivery` 和 `deliver_v2` 是已有相应工程的渲染／审计步骤。先确保上一阶段文件存在，再单独运行下一步。早期脚本保留 Metal 优先的历史设备设置，其他平台可能需要改为 CPU 或对应 GPU 后端；本次公开版没有对全套场景做跨平台重渲染验证。

## 4. 连续侧影与照片条件轮廓

6 个脚本分为 `sculpture/prototype`、`sculpture/initial`、`sculpture/photo` 三个版本目录。它们保留历史实现差异；没有合并为一个声称能还原真实头部的工具。

- `prototype/create_sculpture`：早期程序化原型。
- `initial/create_sculpture`：手工艺术推测轮廓的场景版本，读取 `inputs/reference/front.jpg` 作为打包参考。
- `initial/verify_final_scene`：检查该版本的几何并更新工作副本。
- `photo/extract_profile`：从用户提供的侧面推测图和正面测点生成高度—半径数据。
- `photo/create_sculpture`：使用轮廓数据生成旋转曲面。
- `photo/verify_geometry`：核对网格、原参考图摘要与数据一致性。

照片路线需用户自行提供：

- `inputs/reference/front.jpg`：正面图。
- `inputs/reference/side.png`：已取得的侧面推测图；提取脚本不调用图像生成服务。
- `sculpture/photo/过程文件/原照片面部测点.json`：正面图的测点。

从仓库根目录用当前 Python 安装提取依赖：

```bash
python3 -m pip install -r requirements-photo.txt
python3 workshop.py run sculpture/photo/extract_profile --workspace ../blender-workspace
python3 workshop.py run sculpture/photo/create_sculpture --workspace ../blender-workspace -- --preview
python3 workshop.py run sculpture/photo/verify_geometry --workspace ../blender-workspace --input ../blender-workspace/sculpture/photo/preview.blend
```

历史提取器保留了原图尺寸、测点语义与取样窗口假设，不是任意照片即插即用的人脸重建器。若没有匹配测点或不希望处理照片，请使用 `demo/lathe`。个人图像、测点和推导数据均未随仓库发布。
