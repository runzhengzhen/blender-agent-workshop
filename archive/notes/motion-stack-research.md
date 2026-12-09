# GitHub 技术选型建议：从人体动捕到模型猫跳舞

日期：2026-06-07

## 目标

给当前产品建立一条更成熟的技术链路：

1. 浏览器实时捕捉人的动作
2. 将动作转换为稳定、可复用的骨骼驱动数据
3. 把驱动数据映射到猫模型骨骼
4. 让猫动作更自然、更稳、更容易扩展

---

## 推荐结论

### 1. 主捕捉方案：继续用 MediaPipe，但升级为更完整的 Task 组合

推荐：

- `google-ai-edge/mediapipe`
- `google-ai-edge/mediapipe-samples-web`

理由：

- 官方维护，适合 Web 端实时运行
- 已支持 `Pose Landmarker`
- 官方 Web demo 仓库已包含 `Hand Landmarker`、`Holistic Landmarker`、`Pose Landmarker`
- 你当前项目已经在用 `@mediapipe/tasks-vision`，迁移成本最低

对本项目的意义：

- 现在只用 `Pose Landmarker`，能做“举手/下蹲/转身”这类大动作
- 如果想让猫前爪更像“真爪子”，需要把 `Hand Landmarker` 或 `Holistic Landmarker` 也接进来
- 推荐优先级：
  1. `Pose Landmarker` 作为主干
  2. `Hand Landmarker` 作为前爪/腕部补强
  3. `Holistic Landmarker` 作为高质量模式

不建议：

- 继续只靠 2D 屏幕坐标做全部动作推断

---

### 2. 低性能兜底方案：MoveNet

推荐：

- `tensorflow/tfjs-models` 的 `pose-detection`
- 其中 `MoveNet` 适合低延迟模式

理由：

- 官方 README 明确说明 MoveNet 可用于实时人体姿态检测
- 对浏览器端非常友好
- 更适合低端机或移动端降级模式

对本项目的意义：

- 桌面高质量模式：`MediaPipe Tasks`
- 移动端/低性能模式：`MoveNet`

适合做成：

- `quality = high` -> MediaPipe Pose/Hand/Holistic
- `quality = fast` -> MoveNet

不建议：

- 用 MoveNet 直接替代高质量模式，因为它只有 17 个关键点，细节不够驱动猫爪和身体细分骨骼

---

### 3. 骨骼求解层：借鉴 Kalidokit 的“解算思路”，不要整包重依赖

可参考：

- `yeemachine/kalidokit`
- `yeemachine/kalidoface-3d`

判断：

- 这个方向非常有参考价值
- 但仓库 README 已明确写了 `Kalidokit is now officially deprecated`
- 它主要面向 VRM 人形角色，不是猫

建议用法：

- 参考它的姿态解算方式
- 学它把 landmarks 转成稳定的关节旋转值
- 不要把整套 VRM 假设直接搬进猫模型

适合借鉴的能力：

- 头、肩、肘、腕、髋、膝的角度求解
- 世界坐标和图像坐标结合使用
- 简单平滑和朝向处理

不建议：

- 直接把 Kalidokit 当成猫骨骼驱动库

---

### 4. 运行时骨骼驱动：Three.js 原生优先，IK 只加在关键链路

推荐：

- `three.js` 自带 `SkeletonUtils`
- `three.js` 自带 `CCDIKSolver`

补充可参考：

- `jsantell/THREE.IK`

建议：

- 运行时主驱动仍然用你现在这种“直接写骨骼 rotation”的方式
- 但前爪和后腿要加 IK 修正

为什么：

- 猫和人骨架拓扑差异大
- 直接把人类角度塞给猫，常见问题是：
  - 前爪穿胸
  - 手抬起时肩肘扭曲
  - 蹲下时脚底不稳
- IK 更适合解决“末端目标要到哪儿”的问题，比如：
  - 前爪尽量朝目标位置伸
  - 站立时爪子尽量贴地
  - 下蹲时后腿压缩更自然

运行时建议：

- 躯干、头、尾巴：直接角度驱动
- 前爪、后腿：目标点 + IK 修正

---

### 5. 离线绑定/校准：Blender 侧用成熟 Retarget 工具做一次性准备

推荐：

- `Mwni/blender-animation-retargeting`
- `Rokoko/rokoko-studio-live-blender`

用途不是线上运行，而是：

- 对齐 rest pose / T-pose
- 验证左右骨骼映射
- 建立 source rig -> cat rig 的稳定映射
- 烘焙参考动作

对本项目最有价值的是：

- 先在 Blender 里做一层“标准驱动骨架”
- 再把这层驱动骨架绑定到猫模型骨骼
- 前端不要直接理解猫模型每一根骨头，而是驱动这层标准骨架

这样做的好处：

- 换猫模型更容易
- 同一套前端动捕逻辑可以复用到多只猫
- 线上代码不需要硬编码太多模型特例

---

## 最适合本产品的技术路线

### 路线 A：最快落地版

- 捕捉：MediaPipe `Pose Landmarker`
- 求解：项目内自定义 `pose -> driver rig`
- 驱动：Three.js 骨骼旋转
- 平滑：项目内滤波

适合：

- 继续推进现有 Demo
- 1 到 3 天内出明显效果提升

### 路线 B：推荐版

- 捕捉：
  - Pose 主干：MediaPipe `Pose Landmarker`
  - 前爪补强：`Hand Landmarker`
- 求解：
  - 建立统一 `driver rig`
  - 参考 Kalidokit 的解算模式
- 驱动：
  - 躯干直接驱动
  - 爪和腿增加 IK 修正
- 离线：
  - Blender 做 rest pose 校准和映射验证

这是我最推荐你现在走的路线。

### 路线 C：质量优先版

- 捕捉：`Holistic Landmarker`
- 求解：3D 关节解算 + 自定义约束
- 驱动：driver rig + IK + 接触修正
- 离线：Blender retarget + bake

适合：

- 后期做更像“舞蹈表演”的版本
- 更高质量录制视频输出

---

## 具体工程改造建议

### 1. 在前端加入统一驱动骨架层

不要直接：

- `pose landmarks -> cat bone rotation`

建议改成：

- `pose landmarks -> driver rig controls -> cat rig`

推荐 driver rig 控制项：

- `hips`
- `spine`
- `chest`
- `neck`
- `head`
- `leftShoulder`
- `rightShoulder`
- `leftElbow`
- `rightElbow`
- `leftWrist`
- `rightWrist`
- `leftHip`
- `rightHip`
- `leftKnee`
- `rightKnee`
- `leftAnkle`
- `rightAnkle`
- `tailBase`
- `tailMid`
- `tailTip`

### 2. 把“镜像显示”和“骨骼语义”彻底分开

当前最容易出错的是：

- 屏幕预览镜像了
- 于是骨骼左右也跟着被写反

正确做法：

- UI 可以镜像
- 语义层必须坚持 `LEFT_* -> left`
- 如果舞台表演需要镜像，只在渲染层处理

### 3. 加入两级平滑

建议：

- 关键点层平滑
- 骨骼驱动层平滑

原因：

- 只平滑最终 rotation，常常会把误识别动作也“拖尾”
- 先稳 landmark，再稳关节值，效果更自然

### 4. 给猫骨骼加约束

建议加的约束：

- 头部 yaw / pitch / roll 上限
- 前爪肩关节外展限制
- 肘膝只能单向弯折
- 尾巴摆动和身体扭转耦合

### 5. 给前爪和后腿加末端目标

例如：

- 前爪目标来自人手腕 + 手部朝向
- 后腿目标来自站立地面高度 + 蹲下量

这样猫不是“像人在摆骨头”，而是“像猫在够位置”

---

## 最终建议：采用 / 参考 / 不采用

### 建议直接采用

- `google-ai-edge/mediapipe`
- `google-ai-edge/mediapipe-samples-web`
- `tensorflow/tfjs-models` 的 `pose-detection`
- `three.js` 的 `SkeletonUtils`
- `three.js` 的 `CCDIKSolver`

### 建议作为参考实现

- `yeemachine/kalidokit`
- `yeemachine/kalidoface-3d`
- `Mwni/blender-animation-retargeting`
- `Rokoko/rokoko-studio-live-blender`

### 不建议作为当前主链路

- 直接把 VRM 人形方案整包套到猫模型
- 继续只靠 2D pose 做所有骨骼解算
- 直接把人类骨骼角度逐项硬映射到猫骨骼

---

## 下一步最值得做的 3 件事

1. 接入 `Hand Landmarker`，补强前爪方向和腕部动作
2. 引入 `driver rig` 数据层，切断“tracker 输出”和“猫骨骼名称”的强耦合
3. 在前爪和后腿增加 IK 修正，而不是继续只写欧拉角
