# 猫咪动捕跳舞视频生成：Codex 技术开发文档

版本：v1.0
日期：2026-06-06
目标：48 小时内完成第一版 Web Demo：实时捕捉人的动作，驱动预设猫咪跳舞，并导出猫咪跳舞视频。

## 1. 第一版技术边界

第一版只做：
- 浏览器打开摄像头。
- MediaPipe 实时识别人动作。
- Three.js 程序化生成预设猫咪。
- 人的动作实时映射到猫咪。
- 录制 15 秒猫咪跳舞视频。
- 下载视频。

第一版不做：
- 不做跳舞评分。
- 不做用户上传猫咪照片生成模型。
- 不做账号、后端、排行榜。
- 不做 MoCapAnything V2。
- 不训练任何模型。

## 2. 开源技术栈

全部使用 GitHub 开源技术：

- Vite: https://github.com/vitejs/vite
- React: https://github.com/facebook/react
- TypeScript: https://github.com/microsoft/TypeScript
- Three.js: https://github.com/mrdoob/three.js
- React Three Fiber: https://github.com/pmndrs/react-three-fiber
- Drei: https://github.com/pmndrs/drei
- Zustand: https://github.com/pmndrs/zustand
- MediaPipe: https://github.com/google-ai-edge/mediapipe
- ffmpeg.wasm 可选: https://github.com/ffmpegwasm/ffmpeg.wasm
- lucide-react 可选: https://github.com/lucide-icons/lucide

## 3. 你需要提供什么

### 第一版必须提供

不必须提供猫咪照片，也不必须提供猫咪模型。第一版默认用 Three.js 程序化生成 3 只预设猫咪：
- 橘猫
- 黑猫
- 奶牛猫

你只需要确认：
- 产品名称，默认：猫咪动捕跳舞。
- 演示设备，默认：桌面 Chrome。
- 部署方式，默认：Vercel。

### 第一版可选提供

如果你有这些素材，可以提供：
- 背景音乐：`.mp3` / `.wav` / `.ogg`，建议 15-30 秒，文件小于 5 MB。
- Logo：`.png` / `.svg`。
- 舞台参考图：`.png` / `.jpg`。
- 品牌色：例如 `#ff7a1a`。

### 如果坚持提供猫咪模型

第一版不建议依赖外部模型，但如果一定要用，请提供：
- 格式：`.glb` 或 `.gltf`，优先 `.glb`。
- 大小：小于 10 MB。
- 授权：必须是自有版权、CC0、MIT，或明确允许商用。
- 结构：最好把头、身体、手、脚、尾巴分成可单独控制的节点。
- 如果是绑定模型，需要说明骨骼名称，例如 `Head`、`Spine`、`LeftArm`、`RightArm`、`Tail`。

不建议提供：
- `.fbx`，浏览器里处理成本更高。
- 未授权的商业模型。
- 只有猫咪照片。照片生成 3D 是第二版能力。

## 4. Codex 交互提示词，不超过 10 步

下面每一步都可以直接复制给 Codex。建议按顺序执行，不要跳步。

### 第 1 步：创建项目和基础架构

提示词：

```text
在当前目录创建一个 Vite + React + TypeScript 前端项目，用于 48 小时黑客松 Demo。项目目标是：浏览器实时捕捉人的动作，驱动 Three.js 程序化猫咪跳舞，并导出 15 秒视频。

技术要求：
- 使用 Vite、React、TypeScript。
- 安装 three、@react-three/fiber、@react-three/drei、zustand、@mediapipe/tasks-vision。
- 不要做后端。
- 建立清晰目录结构：src/components、src/pose、src/cat、src/recording、src/state、src/pages。
- 首页先展示产品名、开始按钮、猫咪选择按钮。
- 启动本地 dev server，并告诉我访问地址。

验收：
- npm install 成功。
- npm run dev 成功。
- 页面能打开。
```

### 第 2 步：实现摄像头和 MediaPipe Pose

提示词：

```text
实现浏览器摄像头读取和 MediaPipe Pose Landmarker。

技术要求：
- 使用 @mediapipe/tasks-vision。
- 新建 src/pose/poseService.ts，封装初始化、摄像头帧处理、pose landmarks 输出。
- 支持开始/停止摄像头。
- 页面上提供一个 debug 开关，打开后显示用户摄像头小窗和关键点状态。
- 先只需要识别 nose、shoulder、elbow、wrist、hip、knee、ankle。
- 摄像头画面不要上传到服务器。

验收：
- 用户允许摄像头后，能持续拿到 pose landmarks。
- 人离开镜头时有“请站到镜头前”的提示。
- 控制台无持续报错。
```

### 第 3 步：实现程序化 3D 猫咪

提示词：

```text
用 Three.js / React Three Fiber 实现一个程序化 low-poly 3D 猫咪，不依赖外部模型文件。

技术要求：
- 新建 src/cat/ProceduralCat.tsx。
- 猫咪由多个 group 组成：body、head、leftArm、rightArm、leftLeg、rightLeg、tail、ears、eyes。
- 支持 3 种皮肤：orange、black、cow。
- 暴露可控制的动作 props：headRotation、bodyLean、leftArmRaise、rightArmRaise、squat、tailSwing。
- 增加基础 idle 动画，让猫咪没有 pose 输入时也轻微摆动。
- 创建一个简单舞台：地面、背景、灯光。

验收：
- 页面中央显示可爱的 3D 猫咪。
- 切换皮肤生效。
- 手、头、身体、尾巴可以通过 props 动起来。
```

### 第 4 步：实现人体动作到猫咪动作映射

提示词：

```text
实现 pose-to-cat mapper，把 MediaPipe 的人体关键点映射成猫咪动作参数。

技术要求：
- 新建 src/pose/poseToCatMapper.ts。
- 输入 MediaPipe pose landmarks。
- 输出 CatMotionState：headRotation、bodyLean、leftArmRaise、rightArmRaise、squat、tailSwing。
- 加入 exponential smoothing，公式 smoothed = previous * 0.75 + current * 0.25。
- 映射规则：
  - nose 相对肩膀中心左右偏移 -> 猫咪头左右转。
  - left/right wrist 高于对应 shoulder -> 猫咪举左/右爪。
  - shoulder center 相对 hip center 左右偏移 -> 猫咪身体左右摆。
  - hip center 高度下降 -> 猫咪下蹲/弹跳。
  - 身体摆动和手臂幅度 -> 尾巴摆动。
- 如果 pose 丢失，猫咪平滑回到 idle。

验收：
- 用户举左手，猫咪举左爪。
- 用户举右手，猫咪举右爪。
- 用户左右摇摆，猫咪身体和尾巴摆动。
- 用户下蹲，猫咪做弹跳/压缩动作。
```

### 第 5 步：串联实时预览页面

提示词：

```text
把摄像头、MediaPipe、pose-to-cat mapper 和程序化猫咪串联成实时预览页面。

技术要求：
- 首页点击开始后进入 Live 页面。
- Live 页面显示全屏 3D 猫咪舞台。
- 摄像头只作为隐藏输入，debug 开启时才显示小窗。
- 使用 Zustand 管理：selectedCat、cameraStatus、poseStatus、recordingStatus。
- 增加“重新校准”按钮，重置 mapper 的平滑状态。
- 增加“开始录制”按钮，但录制功能下一步实现。

验收：
- 用户进入页面后，猫咪能实时跟随用户动作。
- 未识别到人体时有提示。
- 切换猫咪皮肤后仍可实时跟跳。
```

### 第 6 步：实现 15 秒视频录制和下载

提示词：

```text
实现猫咪跳舞视频录制和下载。

技术要求：
- 新建 src/recording/recordCanvas.ts。
- 使用 canvas.captureStream() 捕获 Three.js canvas。
- 使用 MediaRecorder 录制 WebM。
- 默认录制 15 秒。
- 录制时显示倒计时。
- 录制结束后进入 Result 页面。
- Result 页面展示视频预览、下载视频按钮、再跳一次按钮。
- 视频只包含 Three.js 猫咪舞台，不包含真人摄像头画面。

验收：
- 点击开始录制后倒计时 15 秒。
- 录制结束后能预览视频。
- 下载的视频可以播放。
```

### 第 7 步：打磨黑客松演示体验

提示词：

```text
打磨黑客松演示体验，让用户快速知道怎么玩。

技术要求：
- 首页文案极简：站到镜头前，让猫咪替你跳舞。
- Live 页面保留最少按钮：开始录制、重新校准、返回首页。
- 增加摄像头权限失败提示。
- 增加人体未识别提示。
- 增加简单舞台视觉：地面、灯光、背景色、猫咪阴影。
- 不要加入评分、combo、排行榜。
- 保持 UI 移动端可用。

验收：
- 用户 10 秒内知道如何开始。
- UI 不遮挡猫咪。
- 手机竖屏能基本操作。
```

### 第 8 步：性能和兼容性优化

提示词：

```text
优化性能和浏览器兼容性，保证现场演示稳定。

技术要求：
- 桌面 Chrome 优先。
- MediaPipe 推理频率可降到 15-24 FPS。
- Three.js 渲染保持 30 FPS 以上。
- 隐藏摄像头 video 时不要停止 pose 识别。
- 增加低性能模式：降低阴影、减少粒子、降低分辨率。
- 对 MediaRecorder MIME 类型做兼容判断，优先 video/webm;codecs=vp9，失败则回退 video/webm。
- 增加错误边界和用户可读错误提示。

验收：
- 长时间运行 3 分钟不崩溃。
- 摄像头关闭/权限拒绝时页面不白屏。
- 录制失败时提示用户重试。
```

### 第 9 步：部署和交付检查

提示词：

```text
完成部署准备和交付检查。

技术要求：
- 确认 npm run build 成功。
- 修复 TypeScript 和 lint 错误。
- 添加 README.md，说明如何运行、如何部署、浏览器要求、已知限制。
- 准备 Vercel 或 GitHub Pages 部署配置。
- 给出黑客松现场演示步骤。
- 生成一条备用 demo 视频或说明如何录制备用视频。

验收：
- 本地 build 成功。
- README 可让新机器 5 分钟内跑起来。
- 最终页面可通过 URL 访问。
```

## 5. 开发完成标准

第一版完成必须满足：
- 用户能打开网页。
- 用户能授权摄像头。
- 猫咪能实时跟随用户动作。
- 能录制 15 秒猫咪跳舞视频。
- 能下载视频。
- 没有评分、combo、排行榜等第二版功能。
- 不需要后端。

## 6. 第二版开发方向

第二版再使用新的 Codex 任务做：
- 跳舞评分。
- combo。
- 节拍命中。
- 互动音符。
- 用户上传猫咪照片生成形象。
- MP4 高清导出。
- 发布和排行榜。
- 猫猫舞蹈大赛。
