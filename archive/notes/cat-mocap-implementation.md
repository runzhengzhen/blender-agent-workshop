# 真人动作捕捉驱动猫模型实时跳舞技术实施文档

## 1. 目标

用开源技术实现“真人在摄像头前跳舞，猫模型实时跟随动作跳舞”的套壳系统。

## 0. 当前实现核查结论（2026-06-07）

核查对象：

- Blender: `workspace/mocap/output/blender/model53_rigify_human_metarig.blend`
- GLB: `workspace/mocap/output/frontend/models/model53_rigify_human_metarig.glb`
- 映射表: `workspace/mocap/output/frontend/models/model53_rigify_human_metarig_map.json`
- 变形检查: `workspace/mocap/output/blender/model53_deformation_check.json`

结论：

- 第一步“导入清理模型并规划拟人骨架”：已实现。当前 GLB/Blender 中存在 `Model53_Rigify_Human_Metarig`，主骨架、尾巴、耳朵、MediaPipe 驱动点和映射表都已生成，骨架能在 Blender 和前端加载。
- 第二步“蒙皮绑定并修正权重”：已进入可验收状态。`Model53_Mesh` 已正式 parent 到 `Model53_Rigify_Human_Metarig`，Armature modifier 指向同一骨架；`upper_arm.*`、`forearm.*`、`hand.*`、`thigh.*`、`shin.*`、`foot.*`、`tail.*`、`ear.*` 均有有效权重并能带动 Mesh。
- 当前“模型可动”的准确说法：躯干、脖子、头部、前爪、后腿、脚、尾巴、耳朵都能产生变形。肩膀、胯部、尾巴根部、脖子过渡已做自动渐变权重修正，并加入标准验收动作。
- GLB 导出状态：`Armature must be the parent of skinned mesh` 已解决；超过 4 个骨骼影响的顶点已限制为 0；材质贴图节点 warning 已解决。当前导出文件为 `workspace/mocap/output/frontend/models/model53_rigify_human_metarig.glb`。
- 前端 demo 能加载模型和映射表，但实时 MediaPipe 驱动仍属于第三步之后的工作。前端测试姿态需要继续使用实际 Rigify 骨骼名，例如 `upper_arm.R/forearm.R/hand.R/spine.004`，不要再使用旧的 `RightUpperArm/RightLowerArm/RightHand/Head` 命名。

第二步已完成的验收记录：

1. 权重修正报告：`workspace/mocap/output/blender/model53_weight_assignment_report.json`
2. 权重精修报告：`workspace/mocap/output/blender/model53_weight_paint_refine_report.json`
3. 变形检查报告：`workspace/mocap/output/blender/model53_deformation_check.json`
4. 验收动作报告：`workspace/mocap/output/blender/model53_rig_acceptance_finalize_report.json`
5. 材质导出修正报告：`workspace/mocap/output/blender/model53_material_gltf_fix_report.json`

下一步进入第三步前建议完成：

1. 在 Blender 中播放 `Model53_Acceptance_Poses`，逐帧目视检查肩膀、胯部、尾巴根部、脖子是否还有局部拉扯。
2. 修改前端测试姿态，使用 `frontend_bone_map` 或实际 Rigify 骨骼名，而不是旧的 `RightUpperArm` 命名。
3. 第三步开始后，接入稳定 GLB、骨骼映射表和实时 MediaPipe 驱动。

当前素材：

- 猫模型 GLB: `workspace/inputs/models/泡芙.glb`
- 猫模型 FBX: `workspace/inputs/models/泡芙.fbx`
- 猫参考图: `workspace/inputs/models/泡芙.png`

推荐 MVP 形态：

- 浏览器打开网页
- 摄像头实时捕捉人体动作
- 页面中加载猫 3D 模型
- 人的手、腿、头、身体转动实时映射到猫骨骼
- 尾巴、耳朵、身体弹性用程序动画增强

## 2. 总体技术栈

| 模块 | 技术 | 作用 |
| --- | --- | --- |
| 摄像头采集 | Browser `getUserMedia()` | 获取实时视频流 |
| 人体姿态识别 | MediaPipe Pose Landmarker | 从视频中输出人体 33 个关键点 |
| 姿态解算 | Kalidokit | 把人体关键点转换成骨骼旋转 |
| 3D 渲染 | Three.js | 渲染猫模型、灯光、相机、动画循环 |
| 模型加载 | Three.js `GLTFLoader` | 加载 `/素材/泡芙.glb` |
| 骨骼重定向 | 自定义 bone map + Three.js `Object3D.quaternion.slerp()` | 把人体骨骼旋转写到猫骨骼 |
| 模型修整/绑定 | Blender + Rigify | 检查或创建猫模型骨架 |
| GLB 检查优化 | glTF-Transform | 检查 GLB 结构、压缩纹理/网格 |
| 调试面板 | lil-gui | 调整骨骼映射、角度倍率、平滑参数 |

开源项目链接：

- MediaPipe: https://github.com/google-ai-edge/mediapipe
- MediaPipe Pose Landmarker Web: https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker/web_js
- Kalidokit: https://github.com/yeemachine/kalidokit
- Three.js: https://github.com/mrdoob/three.js
- Blender: https://github.com/blender/blender
- VRM Add-on for Blender: https://github.com/saturday06/VRM-Addon-for-Blender
- three-vrm: https://github.com/pixiv/three-vrm
- glTF-Transform: https://github.com/donmccurdy/glTF-Transform

## 3. 系统数据流

```text
摄像头视频
  -> MediaPipe Pose Landmarker
  -> 人体 landmarks
  -> Kalidokit Pose.solve()
  -> 人体骨骼旋转
  -> boneMap 映射到猫骨骼
  -> Three.js 更新 SkinnedMesh bones
  -> 浏览器实时渲染猫跳舞
```

## 4. 七步实施路径

### 第一步：导入清理模型并规划拟人骨架

目标：当前模型已经确认没有骨骼，因此先把静态猫模型整理干净，并在 Blender 中规划一套能接收真人动作的拟人骨架。

实现技术：

- Blender 导入 FBX/GLB
- Blender Armature
- Rigify Human Meta-Rig
- Blender Edit Mode 调整骨骼位置

操作：

1. 打开 Blender。
2. 导入 `workspace/inputs/models/泡芙.fbx`。
3. 清理场景，只保留猫 Mesh 和材质。
4. 启用 Rigify 插件：`Edit > Preferences > Add-ons > Rigify`。
5. 添加人体 Meta-Rig：`Add > Armature > Human (Meta-Rig)`。
6. 进入 Armature Edit Mode，把骨架缩放和移动到猫身体上。
7. 因为猫要跳舞，按“拟人猫”处理：
   - `hips` 放在猫盆骨/身体中心。
   - `spine/chest` 沿猫躯干向上。
   - `neck/head` 对准猫脖子和头。
   - 人类双臂骨骼对准猫前爪。
   - 人类双腿骨骼对准猫后腿。
   - 手指可以删除或简化，爪子只保留 `Hand` 控制。

推荐骨架结构：

```text
Hips
Spine
Chest
Neck
Head
LeftUpperArm
LeftLowerArm
LeftHand
RightUpperArm
RightLowerArm
RightHand
LeftUpperLeg
LeftLowerLeg
LeftFoot
RightUpperLeg
RightLowerLeg
RightFoot
Tail_01
Tail_02
Tail_03
LeftEar
RightEar
```

尾巴和耳朵处理：

- 如果要快速 MVP：尾巴、耳朵先不绑定到人体动作，只做程序动画。
- 如果要表现更自然：在 Blender 中额外加 `Tail_01/02/03` 和 `LeftEar/RightEar` 骨骼。
- 尾巴不要映射人的身体关键点，否则会显得怪；用身体摆动幅度和音乐节奏驱动更自然。

产物：

```text
Blender 场景中存在一个对齐猫身体的 Armature
主要骨骼位置已经对齐头、躯干、前爪、后腿
```

验收标准：

- 骨架在正视图、侧视图都贴合猫身体。
- `Hips` 位于猫身体重心附近。
- `Head` 位于猫头中心，旋转轴合理。
- 左右前爪和后腿骨骼没有交叉。
- 骨骼命名使用英文，后续可以被 `bone-map.json` 引用。

### 第二步：蒙皮绑定并修正权重

目标：把第一步创建的 Armature 绑定到猫 Mesh 上，让每根骨骼能正确驱动对应身体部位。

实现技术：

- Blender Parent With Automatic Weights
- Blender Pose Mode
- Blender Weight Paint
- Vertex Groups

操作：

1. 在 Object Mode 中先选中猫 Mesh。
2. 按住 Shift 再选中 Armature。
3. 执行 `Ctrl+P > With Automatic Weights`。
4. 进入 Pose Mode，逐个旋转主要骨骼检查变形。
5. 如果前爪旋转时拉扯胸口，进入 Weight Paint 修正前爪和胸口权重。
6. 如果后腿旋转时拉扯肚子，修正后腿、盆骨、腹部权重。
7. 如果头部旋转时脖子断裂，调整 `Head`、`Neck`、`Chest` 权重过渡。
8. 保留一个绑定后的 Armature 和猫 Mesh，删除测试骨架或重复对象。

重点权重区域：

| 区域 | 常见问题 | 修正方式 |
| --- | --- | --- |
| 前爪 | 抬爪时胸口被拉起 | 降低胸口顶点的前爪权重 |
| 后腿 | 抬腿时肚子塌陷 | 增强 Hips/UpperLeg 过渡权重 |
| 脖子 | 转头时头身断开 | 给 Neck 和 Head 做平滑过渡 |
| 尾巴根部 | 摆尾时臀部破面 | Tail_01 和 Hips 权重渐变 |
| 耳朵 | 耳朵骨骼影响头顶 | 限制 Ear 权重只作用耳朵 Mesh |

验收标准：

- 在 Blender 中旋转 `upper_arm.L`，猫左前爪自然抬起。
- 旋转 `upper_arm.R`，猫右前爪自然抬起。
- 旋转 `thigh.L` / `thigh.R`，猫后腿自然移动。
- 旋转 `spine.003` / `spine.004`，猫脖子和头部自然转动。
- 旋转 `tail.001` 到 `tail.004`，尾巴能从根部连续摆动。
- 身体没有大面积异常拉扯。

当前 Model53 第二步状态：

- `Model53_Mesh` 已绑定到 `Model53_Rigify_Human_Metarig`。
- 关键骨骼变形检查全部存在有效顶点位移。
- `Model53_Acceptance_Poses` 已写入 Blender，用于标准动作验收。
- 每个顶点最多 4 个骨骼影响，GLB 导出兼容性已处理。
- 材质节点已清理，GLB 导出没有材质贴图节点 warning。

### 第三步：导出可实时驱动的 GLB 和骨骼映射表

目标：把已经绑定骨骼的猫模型导出成浏览器可加载、可驱动的 `puff_rigged.glb`，同时生成 `bone-map.json`。

当前 Model53 第三步状态：

- 稳定 GLB 已导出：`workspace/mocap/output/frontend/models/model53_rigify_human_metarig.glb`
- 完整映射表已导出：`workspace/mocap/output/frontend/models/model53_rigify_human_metarig_map.json`
- 前端简化骨骼映射已生成：`workspace/mocap/output/frontend/models/model53_bone_map.json`
- GLB 检查结果：Three.js 可加载，骨骼数 `47/47`，SkinnedMesh 数量 `1`，材质包含 `baseColorTexture` 和 `normalTexture`。
- 前端代码已兼容 Blender/Three.js 骨骼命名差异，例如 `spine.001` 在运行时可能变成 `spine001`，`upper_arm.R` 可能变成 `upper_armR`。
- 前端测试姿态已通过：
  - `pose=wave`：右前爪驱动 `4/4`
  - `pose=tail`：尾巴驱动 `4/4`
  - `Bone Map` 状态 `23/23`

实现技术：

- Blender GLB Exporter
- glTF-Transform
- Three.js `SkeletonHelper`
- 自定义 `bone-map.json`

人的动作到猫身体的解释：

| 人体部位 | 猫部位 |
| --- | --- |
| Hips | 猫盆骨/身体重心 |
| Spine/Chest | 猫躯干 |
| Neck/Head | 猫脖子和头 |
| Left/Right Arm | 猫前爪 |
| Left/Right Leg | 猫后腿 |
| Hands | 猫爪尖 |
| Tail | 不从人体直接映射，用程序动画 |
| Ears | 不从人体直接映射，用程序动画或表情状态 |

Blender 导出设置：

- 格式：`puff_rigged.glb`
- 勾选 `Include > Selected Objects`
- 勾选 `Data > Skinning`
- 勾选 `Data > Animation`，即使 MVP 不导出动画，也保留骨架兼容性
- 不要 Apply 会破坏骨骼绑定的错误变换；先在 Blender 中确认 scale/rotation 已处理干净
- 姿态：T-pose 或 A-pose
- 单位：米或 Blender 默认单位，但导出后在 Three.js 中统一 scale
- 骨骼命名稳定，不要中文骨骼名
- 尽量只保留一个 Armature
- 纹理路径打包进 GLB

产物：

```text
output/frontend/models/model53_rigify_human_metarig.glb
output/frontend/models/model53_rigify_human_metarig_map.json
output/frontend/models/model53_bone_map.json
```

命令行检查和优化：

```bash
npm install -g @gltf-transform/cli
gltf-transform inspect assets/models/puff_rigged.glb
gltf-transform optimize assets/models/puff_rigged.glb assets/models/puff_rigged.optimized.glb
```

示例 `bone-map.json`：

```json
{
  "hips": "Hips",
  "spine": "Spine",
  "chest": "Chest",
  "neck": "Neck",
  "head": "Head",
  "leftUpperArm": "LeftUpperArm",
  "leftLowerArm": "LeftLowerArm",
  "leftHand": "LeftHand",
  "rightUpperArm": "RightUpperArm",
  "rightLowerArm": "RightLowerArm",
  "rightHand": "RightHand",
  "leftUpperLeg": "LeftUpperLeg",
  "leftLowerLeg": "LeftLowerLeg",
  "leftFoot": "LeftFoot",
  "rightUpperLeg": "RightUpperLeg",
  "rightLowerLeg": "RightLowerLeg",
  "rightFoot": "RightFoot",
  "tail": ["Tail_01", "Tail_02", "Tail_03"],
  "ears": ["LeftEar", "RightEar"]
}
```

验收标准：

- 导出 GLB 后在 Three.js 中仍保留骨骼和蒙皮：已通过，`47/47` bones、`SkinnedMesh=1`。
- Three.js 中能看到骨架：已通过，页面显示骨骼调试线和 MediaPipe 驱动点。
- 在 Three.js 中通过代码旋转前爪骨骼，猫前爪会动：已通过，`pose=wave` 状态 `4/4`。
- `bone-map.json` 中的每个骨骼名都能找到：已通过，前端骨骼索引兼容 `.` 被导出器去掉的运行时名称，`Bone Map=23/23`。

### 第四步：搭建实时 Web 工程

目标：创建一个可以访问摄像头、加载模型、运行动画循环的浏览器应用。

实现技术：

- Vite
- TypeScript
- Three.js
- MediaPipe Tasks Vision
- Kalidokit
- lil-gui

创建工程：

```bash
npm create vite@latest cat-mocap -- --template vanilla-ts
cd cat-mocap
npm install three @mediapipe/tasks-vision kalidokit lil-gui stats.js
npm install -D vite typescript
```

推荐目录：

```text
cat-mocap/
  public/
    models/
      puff_rigged.glb
      bone-map.json
  src/
    main.ts
    camera/
      webcam.ts
    mocap/
      pose-landmarker.ts
      kalidokit-solver.ts
      smoothing.ts
    avatar/
      cat-avatar.ts
      retarget.ts
      procedural-tail.ts
    debug/
      gui.ts
```

`webcam.ts` 负责摄像头：

```ts
export async function createWebcamVideo(): Promise<HTMLVideoElement> {
  const video = document.createElement("video");
  video.autoplay = true;
  video.muted = true;
  video.playsInline = true;

  video.srcObject = await navigator.mediaDevices.getUserMedia({
    video: {
      width: 1280,
      height: 720,
      facingMode: "user"
    },
    audio: false
  });

  await video.play();
  return video;
}
```

Three.js 初始化：

```ts
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

export async function loadCatModel(scene: THREE.Scene) {
  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync("/models/puff_rigged.glb");
  const root = gltf.scene;
  scene.add(root);
  return root;
}
```

验收标准：

- 浏览器能请求摄像头权限
- 页面能显示猫模型
- 控制台无模型加载错误

### 第五步：实时人体姿态捕捉

目标：从摄像头画面中实时输出人体关键点。

实现技术：

- `@mediapipe/tasks-vision`
- `PoseLandmarker`
- `requestAnimationFrame`

`pose-landmarker.ts` 示例：

```ts
import {
  FilesetResolver,
  PoseLandmarker,
  type PoseLandmarkerResult
} from "@mediapipe/tasks-vision";

export async function createPoseLandmarker(): Promise<PoseLandmarker> {
  const vision = await FilesetResolver.forVisionTasks(
    "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision/wasm"
  );

  return PoseLandmarker.createFromOptions(vision, {
    baseOptions: {
      modelAssetPath:
        "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
      delegate: "GPU"
    },
    runningMode: "VIDEO",
    numPoses: 1,
    minPoseDetectionConfidence: 0.5,
    minPosePresenceConfidence: 0.5,
    minTrackingConfidence: 0.5
  });
}

export function detectPose(
  landmarker: PoseLandmarker,
  video: HTMLVideoElement
): PoseLandmarkerResult {
  return landmarker.detectForVideo(video, performance.now());
}
```

注意：

- MVP 用 `pose_landmarker_lite`，延迟低
- 质量更高可换 `full` 或 `heavy`
- `delegate: "GPU"` 在部分浏览器可能不可用，需要 fallback 到 CPU

验收标准：

- 控制台能看到 `result.landmarks[0]`
- 人移动时 landmark 坐标实时变化
- 目标帧率 25-30fps 以上

### 第六步：姿态解算并重定向到猫骨骼

目标：把 MediaPipe landmarks 转成猫骨骼旋转。

实现技术：

- Kalidokit `Pose.solve()`
- Three.js `Quaternion`
- `Object3D.getObjectByName()`
- `Quaternion.slerp()`

`kalidokit-solver.ts` 示例：

```ts
import * as Kalidokit from "kalidokit";
import type { PoseLandmarkerResult } from "@mediapipe/tasks-vision";

export function solveHumanPose(result: PoseLandmarkerResult) {
  const landmarks = result.landmarks[0];
  const worldLandmarks = result.worldLandmarks[0];

  if (!landmarks || !worldLandmarks) return null;

  return Kalidokit.Pose.solve(worldLandmarks, landmarks, {
    runtime: "mediapipe",
    video: undefined,
    enableLegs: true
  });
}
```

`retarget.ts` 核心逻辑：

```ts
import * as THREE from "three";

type BoneMap = Record<string, string | string[]>;

function eulerToQuaternion(
  rotation: { x: number; y: number; z: number },
  scale = 1
) {
  const euler = new THREE.Euler(
    rotation.x * scale,
    rotation.y * scale,
    rotation.z * scale,
    "XYZ"
  );
  return new THREE.Quaternion().setFromEuler(euler);
}

function applyBoneRotation(
  root: THREE.Object3D,
  boneName: string,
  rotation: { x: number; y: number; z: number },
  intensity = 1,
  smoothing = 0.45
) {
  const bone = root.getObjectByName(boneName);
  if (!bone) return;

  const target = eulerToQuaternion(rotation, intensity);
  bone.quaternion.slerp(target, smoothing);
}

export function retargetPoseToCat(
  catRoot: THREE.Object3D,
  pose: any,
  boneMap: BoneMap
) {
  if (!pose) return;

  applyBoneRotation(catRoot, boneMap.hips as string, pose.Hips.rotation, 0.7);
  applyBoneRotation(catRoot, boneMap.spine as string, pose.Spine, 0.6);
  applyBoneRotation(catRoot, boneMap.chest as string, pose.Spine, 0.35);
  applyBoneRotation(catRoot, boneMap.head as string, pose.Head, 0.8);

  applyBoneRotation(catRoot, boneMap.leftUpperArm as string, pose.LeftUpperArm, 1.0);
  applyBoneRotation(catRoot, boneMap.leftLowerArm as string, pose.LeftLowerArm, 1.0);
  applyBoneRotation(catRoot, boneMap.rightUpperArm as string, pose.RightUpperArm, 1.0);
  applyBoneRotation(catRoot, boneMap.rightLowerArm as string, pose.RightLowerArm, 1.0);

  applyBoneRotation(catRoot, boneMap.leftUpperLeg as string, pose.LeftUpperLeg, 0.8);
  applyBoneRotation(catRoot, boneMap.leftLowerLeg as string, pose.LeftLowerLeg, 0.8);
  applyBoneRotation(catRoot, boneMap.rightUpperLeg as string, pose.RightUpperLeg, 0.8);
  applyBoneRotation(catRoot, boneMap.rightLowerLeg as string, pose.RightLowerLeg, 0.8);
}
```

`main.ts` 动画循环：

```ts
const video = await createWebcamVideo();
const landmarker = await createPoseLandmarker();
const catRoot = await loadCatModel(scene);
const boneMap = await fetch("/models/bone-map.json").then((res) => res.json());

function tick() {
  const result = detectPose(landmarker, video);
  const pose = solveHumanPose(result);
  retargetPoseToCat(catRoot, pose, boneMap);

  renderer.render(scene, camera);
  requestAnimationFrame(tick);
}

tick();
```

验收标准：

- 人抬左手，猫左前爪抬起
- 人抬右手，猫右前爪抬起
- 人转头，猫头转动
- 人左右摆动，猫身体跟随摆动

### 第七步：校准、平滑和舞蹈表现增强

目标：让动作稳定、可看、像跳舞，而不是机械抽动。

实现技术：

- T-pose/A-pose 校准
- Quaternion smoothing
- 角度 clamp
- One Euro Filter 或指数平滑
- 程序化尾巴/耳朵动画
- lil-gui 调参

校准逻辑：

1. 用户站到画面中央。
2. 点击 `Calibrate`。
3. 记录当前人体姿态为 neutral pose。
4. 后续所有动作都减去 neutral offset。
5. 每次重进页面都可以重新校准。

角度限制示例：

```ts
function clampRotation(
  rotation: { x: number; y: number; z: number },
  limit: number
) {
  return {
    x: THREE.MathUtils.clamp(rotation.x, -limit, limit),
    y: THREE.MathUtils.clamp(rotation.y, -limit, limit),
    z: THREE.MathUtils.clamp(rotation.z, -limit, limit)
  };
}
```

尾巴程序动画：

```ts
export function animateTail(
  root: THREE.Object3D,
  tailBones: string[],
  elapsed: number,
  danceEnergy: number
) {
  tailBones.forEach((name, index) => {
    const bone = root.getObjectByName(name);
    if (!bone) return;

    const phase = elapsed * 4 + index * 0.7;
    bone.rotation.y = Math.sin(phase) * 0.18 * danceEnergy;
    bone.rotation.z = Math.cos(phase) * 0.1 * danceEnergy;
  });
}
```

舞蹈能量估算：

```ts
function estimateDanceEnergy(pose: any) {
  if (!pose) return 0.2;
  const armEnergy =
    Math.abs(pose.LeftUpperArm.x) +
    Math.abs(pose.RightUpperArm.x) +
    Math.abs(pose.LeftUpperArm.z) +
    Math.abs(pose.RightUpperArm.z);

  return THREE.MathUtils.clamp(armEnergy, 0.2, 1.4);
}
```

验收标准：

- 静止站立时猫不会明显抖动
- 快速挥手时猫动作不会断裂
- 躯干、头、前爪、后腿动作方向正确
- 尾巴和耳朵有辅助表现，但不会抢主体动作

## 5. MVP 开发里程碑

### Milestone 1：模型可加载

完成内容：

- Vite + Three.js 页面
- 加载 `puff_rigged.glb`
- 显示灯光、相机、地面
- 显示 `SkeletonHelper`

验收：

- 浏览器能看到猫
- 能看到骨架

### Milestone 2：人体捕捉可用

完成内容：

- 接入 MediaPipe Pose Landmarker
- 摄像头实时识别人体
- 在调试 canvas 上绘制关键点

验收：

- 人移动，关键点跟随移动

### Milestone 3：基础套壳

完成内容：

- 接入 Kalidokit
- 完成手臂、腿、头、躯干映射
- boneMap 可配置

验收：

- 人做 5 个动作，猫能同步做出对应动作：
  - 抬左手
  - 抬右手
  - 双手举高
  - 左右摆身体
  - 抬腿

### Milestone 4：动作质量优化

完成内容：

- 校准按钮
- 平滑
- 角度限制
- 尾巴/耳朵程序动画

验收：

- 站立 10 秒不明显抖动
- 跳舞 30 秒动作不断裂

## 6. 关键风险和处理方式

| 风险 | 原因 | 处理 |
| --- | --- | --- |
| 当前猫模型没有骨骼 | 静态扫描/建模素材常见，已确认存在 | 第一阶段必须先用 Blender/Rigify 绑定拟人骨架 |
| 自动权重效果差 | 猫毛发、肢体贴近身体，Automatic Weights 容易串权重 | 先自动权重，再手工 Weight Paint 修前爪、后腿、头、肚子 |
| 猫是四足结构，人体是双足结构 | 骨骼拓扑不同 | 做拟人猫骨架，前爪对应手臂，后腿对应腿 |
| 动作方向反了 | Blender 坐标和 Three.js 坐标差异 | 在 `bone-map.json` 加 axis correction |
| 抖动明显 | 姿态识别噪声 | Quaternion slerp + One Euro Filter |
| 腿部识别不稳定 | 摄像头看不到全身 | 要求全身入镜，或只做上半身舞蹈 MVP |
| 延迟高 | 模型太重或 Pose 模型太重 | 使用 lite 模型，压缩 GLB，减少阴影和后处理 |
| GLB 太大 | 当前模型 80MB+ | glTF-Transform 压缩贴图/网格 |

## 7. 性能优化建议

模型优化：

```bash
gltf-transform optimize puff_rigged.glb puff_rigged.optimized.glb
```

运行优化：

- Pose Landmarker 使用 `lite` 模型
- 渲染分辨率使用 `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))`
- 只保留一个主光源和一个环境光
- 调试阶段显示 SkeletonHelper，发布时关闭
- 不做实时物理模拟，尾巴用轻量三角函数动画

目标指标：

| 指标 | MVP 目标 |
| --- | --- |
| 姿态识别 | 25-30fps |
| 画面渲染 | 45-60fps |
| 端到端延迟 | 小于 150ms |
| 首屏模型加载 | 小于 5 秒，需压缩模型 |

## 8. 推荐最终项目结构

```text
cat-mocap/
  public/
    models/
      puff_rigged.optimized.glb
      bone-map.json
  src/
    main.ts
    camera/
      webcam.ts
    scene/
      create-scene.ts
      lights.ts
      resize.ts
    mocap/
      pose-landmarker.ts
      kalidokit-solver.ts
      calibration.ts
      smoothing.ts
    avatar/
      cat-avatar.ts
      retarget.ts
      procedural-tail.ts
      procedural-ears.ts
    debug/
      skeleton-helper.ts
      pose-overlay.ts
      gui.ts
```

## 9. 最小可运行实现顺序

按这个顺序做，能最快跑通：

1. 建 Vite + Three.js 页面。
2. 加载 `泡芙.glb`，确认模型能显示。
3. 在 Blender 中给猫创建拟人骨架。
4. 用 Automatic Weights 绑定，再手工修权重。
5. 导出 `puff_rigged.glb`。
6. 用 Three.js `SkeletonHelper` 验证骨架能显示。
7. 接入 MediaPipe，控制台打印人体 landmarks。
8. 接入 Kalidokit，控制台打印人体骨骼旋转。
9. 写 `bone-map.json`，把手臂、头、身体先映射到猫。
10. 加平滑和校准。
11. 加尾巴/耳朵程序动画。
12. 压缩 GLB。
13. 录制测试视频，逐个修正骨骼方向。

## 10. 最终验收清单

- 页面能打开摄像头
- 猫模型能正常显示
- 猫模型有可驱动骨架
- 人体 landmarks 实时输出
- Kalidokit 能解算骨骼旋转
- 猫前爪跟随人的手臂
- 猫后腿跟随人的腿
- 猫头跟随人的头
- 猫身体跟随人的重心摆动
- 静止时不明显抖动
- 跳舞时动作不断裂
- 模型加载速度可接受
- 代码中骨骼映射可配置

## 11. 技术选型结论

优先实现路线：

```text
Blender/Rigify 绑定猫骨架
  + MediaPipe Pose Landmarker 捕捉人
  + Kalidokit 解算人体骨骼
  + Three.js 加载 GLB 并驱动骨骼
  + 自定义 boneMap 完成真人到猫的重定向
```

这条路线的优势：

- 全部关键技术有开源实现
- 不依赖商业动捕设备
- 能直接使用浏览器摄像头
- 能接入现有 `泡芙.glb/.fbx` 素材
- 后续可以继续升级到 VRM、Godot、Unity 或多人动捕
