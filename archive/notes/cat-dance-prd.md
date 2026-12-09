# 抖音黑客松 48 小时 PRD：猫咪动捕跳舞视频生成

版本：v1.1-hackathon
日期：2026-06-06
目标：48 小时内做出“打开网页 - 捕捉人的动作 - 预设猫咪跟跳 - 生成跳舞视频”的最小可演示产品

## 1. 一句话产品

用户打开网页，允许摄像头后，屏幕中的预设 3D 猫咪实时模仿用户动作。用户录制 15 秒动作后，系统生成一条只有猫咪出镜的跳舞视频，可下载并发布到抖音。

## 2. 第一版范围

### 必须做

- 浏览器实时打开摄像头。
- 实时捕捉用户人体动作。
- 展示预设 3D 猫咪形象。
- 猫咪实时模仿用户动作跳舞。
- 录制 15 秒猫咪跳舞画面。
- 生成视频预览。
- 下载视频文件。
- 桌面 Chrome 可稳定演示。
- 移动端浏览器可试玩，允许体验降级。

### 第一版不做

- 不做跳舞评分。
- 不做 combo。
- 不做节拍命中。
- 不做互动音符/碰撞玩法。
- 不做排行榜。
- 不做猫猫舞蹈大赛。
- 不做用户上传猫咪照片生成 3D 模型。
- 不做复杂装备商城。
- 不做多人联机。
- 不做账号系统。
- 不接入 MoCapAnything V2 作为第一版主链路。

## 3. 第一版用户流程

1. 用户打开网页。
2. 选择一只预设猫咪：橘猫、黑猫、奶牛猫。
3. 点击“开始捕捉”。
4. 浏览器请求摄像头权限。
5. 页面进入实时预览。
6. 用户站在镜头前跳舞。
7. 猫咪实时跟随用户动作。
8. 用户点击“开始录制”。
9. 系统录制 15 秒猫咪舞蹈画面。
10. 录制结束后展示视频预览。
11. 用户点击“下载视频”。

## 4. 第一版核心体验

### 4.1 实时人体动作捕捉

输入：
- 用户摄像头画面。

技术：
- 使用 MediaPipe Pose Landmarker。
- 浏览器端运行，不上传用户视频。

第一版只使用这些关键点：
- nose
- left/right shoulder
- left/right elbow
- left/right wrist
- left/right hip
- left/right knee
- left/right ankle

识别动作：
- 举左手。
- 举右手。
- 双手举高。
- 左右挥手。
- 身体左右摆动。
- 下蹲。
- 轻微跳起。

### 4.2 预设猫咪实时跟跳

第一版不依赖外部 3D 猫咪资产，避免版权、绑定和模型加载风险。

实现方式：
- 用 Three.js 程序化生成 low-poly 3D 猫咪。
- 猫咪由多个可控 group 组成：
  - body
  - head
  - leftArm
  - rightArm
  - leftLeg
  - rightLeg
  - tail
  - ears
  - eyes
- 人体 pose 数据直接驱动这些 group 的 rotation/position。

预设猫咪：
- 橘猫。
- 黑猫。
- 奶牛猫。

第一版视觉要求：
- 猫咪必须可爱。
- 动作幅度必须明显。
- 用户一举手，猫咪马上举爪。
- 用户左右摇摆，猫咪身体和尾巴一起摆动。
- 用户下蹲，猫咪做弹跳动作。

### 4.3 视频生成

录制内容：
- 只录 3D 猫咪舞台。
- 不录用户真人摄像头画面。

录制方式：
- 使用 `canvas.captureStream()` 捕获 Three.js canvas。
- 使用 `MediaRecorder` 生成 WebM。

第一版输出：
- WebM 视频。
- 15 秒默认长度。
- 用户可下载。

可选增强：
- 时间允许时使用 `ffmpeg.wasm` 转 MP4。
- 如果转码性能不稳定，第一版保留 WebM。

## 5. 页面设计

### 5.1 首页

目标：
- 用户 5 秒内知道怎么玩。

元素：
- 产品名：猫咪动捕跳舞。
- 副标题：站到镜头前，让猫咪替你跳舞。
- 猫咪选择：橘猫、黑猫、奶牛猫。
- 开始捕捉按钮。

### 5.2 实时预览页

元素：
- 全屏 3D 舞台。
- 中央预设猫咪。
- 顶部状态：摄像头已开启 / 正在识别动作。
- 小型 pose debug 开关，默认隐藏。
- 开始录制按钮。
- 重新校准按钮。

交互：
- 用户动作实时驱动猫咪。
- 如果人体未识别，提示“请站到镜头前”。
- 如果光线太暗，提示“请提高环境亮度”。

### 5.3 录制页

元素：
- 15 秒倒计时。
- 猫咪实时跳舞。
- 停止录制按钮。

规则：
- 录制中不显示复杂 UI。
- 画面保持干净，方便生成视频。

### 5.4 结果页

元素：
- 视频预览。
- 下载视频按钮。
- 再跳一次按钮。

第一版不显示：
- 分数。
- 排名。
- combo。
- 复杂分享卡片。

## 6. 技术架构

```text
Browser
  Camera
    -> MediaPipe Pose Landmarker
      -> Pose landmarks
        -> Smoothing
          -> Pose-to-cat mapper
            -> Three.js procedural cat
              -> Canvas capture
                -> MediaRecorder
                  -> WebM video
```

第一版无后端：
- 无登录。
- 无数据库。
- 无服务端视频处理。
- 无上传。
- 无 AI 生成模型。

## 7. GitHub 开源技术清单

第一版必用：
- Vite: https://github.com/vitejs/vite
- React: https://github.com/facebook/react
- TypeScript: https://github.com/microsoft/TypeScript
- Three.js: https://github.com/mrdoob/three.js
- React Three Fiber: https://github.com/pmndrs/react-three-fiber
- Drei: https://github.com/pmndrs/drei
- Zustand: https://github.com/pmndrs/zustand
- MediaPipe: https://github.com/google-ai-edge/mediapipe

第一版可选：
- ffmpeg.wasm: https://github.com/ffmpegwasm/ffmpeg.wasm
- lucide-react: https://github.com/lucide-icons/lucide
- canvas-confetti: https://github.com/catdad/canvas-confetti

第二版候选：
- SAM2: https://github.com/facebookresearch/sam2
- rembg: https://github.com/danielgatis/rembg
- Stable Fast 3D: https://github.com/Stability-AI/stable-fast-3d
- TripoSR: https://github.com/VAST-AI-Research/TripoSR
- MoCapAnything V2: https://github.com/phongdaot/MocapAnything

## 8. 动作映射规则

### 8.1 平滑

每个关键点保存上一帧位置。

```text
smoothed = previous * 0.75 + current * 0.25
```

如果关键点置信度低：
- 使用上一帧。
- 连续丢失时回到 idle pose。

### 8.2 头部

输入：
- nose
- shoulder center

输出：
- nose 左右偏移 -> 猫咪头部左右转。
- nose 上下偏移 -> 猫咪点头/抬头。

### 8.3 身体

输入：
- shoulder center
- hip center

输出：
- shoulder center 相对 hip center 左右偏移 -> 猫咪身体左右摇摆。
- hip center 高度下降 -> 猫咪下蹲。
- hip center 快速上升 -> 猫咪弹跳。

### 8.4 手臂

输入：
- left/right wrist
- left/right shoulder

输出：
- wrist 高于 shoulder -> 猫咪举爪。
- wrist 横向摆动 -> 猫咪挥爪。
- 双手同时高于肩膀 -> 猫咪双爪欢呼。

### 8.5 腿和尾巴

第一版腿部不做精确 IK。

输出：
- 下蹲时猫咪腿部压缩。
- 身体左右摆动时尾巴反向摆动。
- 举手幅度越大，尾巴摆动越明显。

## 9. 48 小时排期

### H0-H4：项目搭建

- 创建 Vite + React + TypeScript 项目。
- 接入 Three.js / React Three Fiber。
- 建立基础页面路由和状态。
- 打开摄像头。

验收：
- 页面能访问。
- 摄像头权限流程正常。
- 3D canvas 可显示。

### H4-H10：MediaPipe 动捕

- 集成 @mediapipe/tasks-vision。
- 获取 pose landmarks。
- 做关键点平滑。
- 做人体未识别提示。

验收：
- 用户站在镜头前时能稳定获得关键点。
- 举手、下蹲、左右摆动能被识别。

### H10-H18：程序化猫咪

- 用 Three.js group 生成猫咪。
- 做 3 个毛色预设。
- 做 idle dance。
- 做基础舞台背景。

验收：
- 猫咪看起来可爱。
- 猫咪部件可独立控制。
- 无外部模型资产依赖。

### H18-H28：人体动作驱动猫咪

- 实现 pose-to-cat mapper。
- 头部、身体、手臂、下蹲、尾巴映射。
- 增加动作平滑和幅度限制。

验收：
- 用户举手，猫咪举爪。
- 用户摇摆，猫咪摇摆。
- 用户下蹲，猫咪弹跳。
- 延迟低于 300 ms。

### H28-H36：视频录制

- 实现 canvas.captureStream。
- 实现 MediaRecorder。
- 录制 15 秒。
- 生成视频预览。
- 下载 WebM。

验收：
- 可生成 15 秒猫咪跳舞视频。
- 视频不包含用户真人画面。
- 下载文件可播放。

### H36-H44：打磨和移动端适配

- 优化 UI。
- 加载状态。
- 摄像头失败提示。
- 光线/人体未识别提示。
- 移动端竖屏适配。
- 性能优化。

验收：
- 用户 10 秒内知道怎么玩。
- 桌面 Chrome 稳定运行。
- 手机浏览器能打开并尝试。

### H44-H48：部署和演示

- 部署到 Vercel 或 GitHub Pages。
- 准备备用录屏。
- 准备 30 秒演示脚本。
- 准备 1 条已生成视频作为兜底。

验收：
- 现场 URL 可访问。
- 摄像头可用。
- 可生成视频。

## 10. 黑客松演示脚本

1. 打开网页。
2. 选择橘猫。
3. 点击开始捕捉。
4. 站在摄像头前举手、左右摇摆、下蹲。
5. 猫咪实时跟随动作跳舞。
6. 点击开始录制。
7. 录制 15 秒。
8. 展示视频预览。
9. 下载视频。

核心表达：
- 用真人动作驱动虚拟猫咪。
- 不展示真人，只生成猫咪跳舞视频。
- 用户很快能玩到并得到一个可传播结果。

## 11. 第一版成功标准

产品成功：
- 用户无需解释也能理解“人跳，猫咪跟着跳”。
- 30 秒内完成一次录制。
- 生成的视频看起来有趣。

技术成功：
- 桌面 Chrome 动捕和 3D 渲染稳定。
- 动作延迟低于 300 ms。
- 视频导出成功。
- 不依赖后端。

黑客松成功：
- 评委现场能互动。
- 演示失败时有备用视频。
- 后续商业化路径清楚。

## 12. 第二版功能

第二版再做：
- 跳舞评分。
- combo。
- 节拍命中。
- 互动音符和碰撞玩法。
- 猫猫舞蹈大赛。
- 站内发布和排行榜。
- 装备商城。
- 用户上传猫咪照片生成形象。
- MP4 高清导出。
- AI 舞台主题。
- 动作片段库。
- MoCapAnything V2 离线动物动作库。

## 13. 最小开发任务列表

P0：
- 初始化项目。
- 摄像头权限。
- MediaPipe pose。
- 程序化 3D 猫咪。
- pose-to-cat mapper。
- 15 秒录制。
- 视频预览和下载。

P1：
- 3 种猫咪皮肤。
- 基础舞台背景。
- 录制倒计时。
- 人体未识别提示。
- 移动端适配。

P2：
- ffmpeg.wasm 转 MP4。
- 更多猫咪装饰。
- 分享封面。
