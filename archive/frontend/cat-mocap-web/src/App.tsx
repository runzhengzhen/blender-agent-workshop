import { useEffect, useMemo, useRef, useState } from 'react';
import type { NormalizedLandmark } from '@mediapipe/tasks-vision';
import { CatStage } from './cat/RealModelCat';
import { model53NodeCoverage, model53SemanticRoutes } from './cat/model53RigMap';
import type { CatMotionProps } from './cat/ProceduralCat';
import {
  BrowserPoseService,
  type CameraPermissionState,
  type TrackedPoseKeypoint,
  trackedPoseKeypoints,
  type PoseFrame,
  type PoseServiceStatus,
  readCameraPermissionState,
} from './pose/poseService';
import { idleCatMotion, PoseToCatMapper } from './pose/poseToCatMapper';
import { cloneDriverRigState, idleDriverRigState, type DriverRigState } from './rig/driverRig';
import { useAppStore, type CatSkin } from './state/useAppStore';
import './App.css';

const puffImageUrl = new URL('../素材/泡芙.png', import.meta.url).href;

const catOptions: Array<{ id: CatSkin; label: string; description: string; imageUrl?: string }> = [
  { id: 'ragdoll', label: '泡芙', description: '蓝眼、奶油白、参考素材图片', imageUrl: puffImageUrl },
  { id: 'orange', label: '橘猫', description: '活泼、适合搞笑舞步' },
  { id: 'black', label: '黑猫', description: '酷感、适合炫酷舞步' },
  { id: 'cow', label: '奶牛猫', description: '反差、适合可爱舞步' },
];

const statusLabels: Record<PoseServiceStatus, string> = {
  idle: '等待启动',
  'loading-model': '正在加载 Pose 模型',
  'starting-camera': '正在打开摄像头',
  detecting: '正在识别动作',
  'no-pose': '请站到镜头前',
  stopped: '摄像头已停止',
};

const cameraStatusLabels = {
  idle: '摄像头未启动',
  'starting-camera': '正在请求摄像头',
  active: '摄像头已开启',
  error: '摄像头异常',
  stopped: '摄像头已停止',
} as const;

type CameraPermissionViewState = 'unknown' | CameraPermissionState;

const cameraPermissionLabels: Record<CameraPermissionViewState, string> = {
  unknown: '权限状态：待检测',
  prompt: '权限状态：等待授权。请点“开启摄像头”，浏览器会在这次点击里申请权限。',
  granted: '权限状态：已允许。如果仍失败，通常是浏览器没有把这次请求绑定到明确点击，请再点一次“开启摄像头”。',
  denied: '权限状态：已被浏览器拦截。请把当前站点的 Camera 改成 Allow，然后点“重新申请权限”。',
  unsupported: '当前浏览器不支持读取摄像头权限状态，但仍然可以尝试点“开启摄像头”。',
  'query-failed': '当前浏览器无法读取权限状态。请直接点“开启摄像头”重试。',
};

const skeletonConnections: Array<[TrackedPoseKeypoint, TrackedPoseKeypoint]> = [
  ['leftShoulder', 'rightShoulder'],
  ['leftShoulder', 'leftElbow'],
  ['leftElbow', 'leftWrist'],
  ['rightShoulder', 'rightElbow'],
  ['rightElbow', 'rightWrist'],
  ['leftShoulder', 'leftHip'],
  ['rightShoulder', 'rightHip'],
  ['leftHip', 'rightHip'],
  ['leftHip', 'leftKnee'],
  ['leftKnee', 'leftAnkle'],
  ['leftAnkle', 'leftFootIndex'],
  ['rightHip', 'rightKnee'],
  ['rightKnee', 'rightAnkle'],
  ['rightAnkle', 'rightFootIndex'],
  ['nose', 'leftShoulder'],
  ['nose', 'rightShoulder'],
];

function confidenceLabel(landmark?: NormalizedLandmark) {
  if (!landmark) {
    return 'missing';
  }

  return `${Math.round((landmark.visibility ?? 1) * 100)}%`;
}

function signedPercent(value: number) {
  const rounded = Math.round(value * 100);
  return `${rounded > 0 ? '+' : ''}${rounded}%`;
}

function cameraTroubleshootingTips(
  permission: CameraPermissionViewState,
  diagnostics: { secureContext: boolean; mediaDevices: boolean },
) {
  const tips: string[] = [];

  if (!diagnostics.secureContext) {
    tips.push('请使用 localhost 或 HTTPS 打开页面；普通 HTTP 页面拿不到摄像头权限。');
  }

  if (!diagnostics.mediaDevices) {
    tips.push('当前浏览器没有可用的摄像头 API，请改用桌面 Chrome、Edge 或 Safari。');
  }

  if (permission === 'denied') {
    tips.push('Chrome / Edge：点地址栏左侧图标 -> Site settings -> Camera -> Allow，然后刷新页面。');
    tips.push('Safari：Safari -> 此网站的设置 -> Camera -> Allow，然后刷新页面。');
  } else {
    tips.push('再次点击“开启摄像头”时不要先切换窗口，让浏览器直接弹出授权框。');
  }

  tips.push('如果仍失败，请关闭 Zoom、微信、OBS 等正在占用摄像头的应用后再试。');
  return tips;
}

function drawPoseSkeleton(canvas: HTMLCanvasElement | null, frame: PoseFrame | null) {
  if (!canvas) {
    return;
  }

  const rect = canvas.getBoundingClientRect();
  const width = Math.max(1, rect.width);
  const height = Math.max(1, rect.height);
  const dpr = window.devicePixelRatio || 1;

  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);

  const context = canvas.getContext('2d');
  if (!context) {
    return;
  }

  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, height);

  if (!frame?.tracked) {
    return;
  }

  const point = (key: TrackedPoseKeypoint) => {
    const landmark = frame.tracked[key];
    if (!landmark) {
      return null;
    }

    return { x: landmark.x * width, y: landmark.y * height, confidence: landmark.visibility ?? 1 };
  };

  context.lineWidth = 4;
  context.lineCap = 'round';
  context.strokeStyle = 'rgba(126, 224, 176, 0.92)';

  for (const [fromKey, toKey] of skeletonConnections) {
    const from = point(fromKey);
    const to = point(toKey);
    if (!from || !to) {
      continue;
    }

    context.beginPath();
    context.moveTo(from.x, from.y);
    context.lineTo(to.x, to.y);
    context.stroke();
  }

  for (const keypoint of trackedPoseKeypoints) {
    const current = point(keypoint.key);
    if (!current) {
      continue;
    }

    const radius = keypoint.key === 'nose' ? 6 : 5;
    context.beginPath();
    context.fillStyle = keypoint.key.includes('Wrist')
      ? '#ffda6b'
      : keypoint.key.includes('Foot')
        ? '#ff9a90'
        : '#70c4ff';
    context.arc(current.x, current.y, radius, 0, Math.PI * 2);
    context.fill();
    context.lineWidth = 2;
    context.strokeStyle = 'rgba(16, 17, 18, 0.8)';
    context.stroke();
  }
}

function LiveStage({ onBack }: { onBack: () => void }) {
  const selectedCat = useAppStore((state) => state.selectedCat);
  const setSelectedCat = useAppStore((state) => state.setSelectedCat);
  const cameraStatus = useAppStore((state) => state.cameraStatus);
  const poseStatus = useAppStore((state) => state.poseStatus);
  const recordingStatus = useAppStore((state) => state.recordingStatus);
  const setCameraStatus = useAppStore((state) => state.setCameraStatus);
  const setPoseStatus = useAppStore((state) => state.setPoseStatus);
  const setRecordingStatus = useAppStore((state) => state.setRecordingStatus);
  const videoRef = useRef<HTMLVideoElement>(null);
  const skeletonCanvasRef = useRef<HTMLCanvasElement>(null);
  const service = useMemo(() => new BrowserPoseService(), []);
  const mapper = useMemo(() => new PoseToCatMapper(), []);
  const [debugVisible, setDebugVisible] = useState(() => new URLSearchParams(window.location.search).get('debug') === '1');
  const [poseFrame, setPoseFrame] = useState<PoseFrame | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [catMotion, setCatMotion] = useState<CatMotionProps>(idleCatMotion);
  const [driverRig, setDriverRig] = useState<DriverRigState>(() => cloneDriverRigState(idleDriverRigState));
  const [cameraPermission, setCameraPermission] = useState<CameraPermissionViewState>('unknown');
  const [isStartingCapture, setIsStartingCapture] = useState(false);
  const sessionIdRef = useRef(0);
  const disposedRef = useRef(false);
  const cameraDiagnostics = useMemo(
    () => ({
      secureContext: window.isSecureContext,
      mediaDevices: Boolean(navigator.mediaDevices?.getUserMedia),
    }),
    [],
  );

  useEffect(() => {
    if (!debugVisible) {
      drawPoseSkeleton(skeletonCanvasRef.current, null);
      return;
    }

    drawPoseSkeleton(skeletonCanvasRef.current, poseFrame);
  }, [debugVisible, poseFrame]);

  useEffect(() => {
    disposedRef.current = false;
    setError(null);
    setCameraStatus('idle');
    setPoseStatus('idle');
    setRecordingStatus('idle');
    mapper.reset();
    setCatMotion(idleCatMotion);
    setDriverRig(cloneDriverRigState(idleDriverRigState));
    setPoseFrame(null);
    setCameraPermission('unknown');
    setIsStartingCapture(false);

    const refreshPermission = async () => {
      const nextPermission = await readCameraPermissionState();
      if (!disposedRef.current) {
        setCameraPermission(nextPermission);
      }
    };

    void refreshPermission();
    window.addEventListener('focus', refreshPermission);
    document.addEventListener('visibilitychange', refreshPermission);

    return () => {
      disposedRef.current = true;
      sessionIdRef.current += 1;
      mapper.reset();
      service.stop(videoRef.current);
      setPoseStatus('stopped');
      setCameraStatus('stopped');
      window.removeEventListener('focus', refreshPermission);
      document.removeEventListener('visibilitychange', refreshPermission);
    };
  }, [mapper, service, setCameraStatus, setPoseStatus, setRecordingStatus]);

  const startCapture = async () => {
    const video = videoRef.current;
    if (!video || isStartingCapture) {
      return;
    }

    const sessionId = sessionIdRef.current + 1;
    sessionIdRef.current = sessionId;
    setIsStartingCapture(true);
    setError(null);
    setPoseFrame(null);
    setCameraStatus('starting-camera');
    setPoseStatus('starting-camera');
    mapper.reset();
    setCatMotion(idleCatMotion);
    setDriverRig(cloneDriverRigState(idleDriverRigState));

    await service.start(video, {
      onFrame: (frame) => {
        if (disposedRef.current || sessionId !== sessionIdRef.current) {
          return;
        }
        setPoseFrame(frame);
        setCatMotion(mapper.update(frame));
        setDriverRig(mapper.getDriverRig());
      },
      onStatus: (nextStatus) => {
        if (disposedRef.current || sessionId !== sessionIdRef.current) {
          return;
        }
        setPoseStatus(nextStatus);
        if (nextStatus === 'starting-camera') {
          setCameraStatus('starting-camera');
        }
        if (nextStatus === 'loading-model' || nextStatus === 'detecting' || nextStatus === 'no-pose') {
          setCameraStatus('active');
        }
        if (nextStatus === 'stopped') {
          setCameraStatus('stopped');
        }
      },
      onError: async (nextError) => {
        if (disposedRef.current || sessionId !== sessionIdRef.current) {
          return;
        }
        setPoseStatus('stopped');
        setCameraStatus('error');
        setError(nextError.message);
        setCameraPermission(await readCameraPermissionState());
        setIsStartingCapture(false);
      },
    });

    if (!disposedRef.current && sessionId === sessionIdRef.current) {
      setCameraPermission(await readCameraPermissionState());
      setIsStartingCapture(false);
    }
  };

  const recalibrate = () => {
    mapper.reset();
    setCatMotion(idleCatMotion);
    setDriverRig(cloneDriverRigState(idleDriverRigState));
  };
  const isRecordingMode = recordingStatus === 'pending' || recordingStatus === 'recording';
  const showHumanPreview = debugVisible || isRecordingMode;

  useEffect(() => {
    if (recordingStatus !== 'pending') {
      return;
    }

    if (error || cameraStatus === 'error') {
      setRecordingStatus('idle');
      return;
    }

    if (cameraStatus === 'active' || poseStatus === 'detecting' || poseStatus === 'no-pose') {
      setRecordingStatus('recording');
    }
  }, [cameraStatus, error, poseStatus, recordingStatus, setRecordingStatus]);

  const beginRecording = async () => {
    if (isStartingCapture) {
      return;
    }

    setError(null);

    if (cameraStatus === 'active') {
      setRecordingStatus('recording');
      return;
    }

    setRecordingStatus('pending');
    await startCapture();
  };

  const troubleshootingTips = cameraTroubleshootingTips(cameraPermission, cameraDiagnostics);

  return (
    <main className="app live-shell">
      <section className={`stage-placeholder ${isRecordingMode ? 'stage-recording' : ''}`} aria-label="实时动捕舞台">
        <div className={`human-stage ${showHumanPreview ? 'human-stage-visible' : ''} ${isRecordingMode ? 'human-stage-recording' : ''}`}>
          {isRecordingMode ? (
            <div className="stage-card-header">
              <strong>真人动捕画面</strong>
              <span>摄像头 + 实时骨架叠加</span>
            </div>
          ) : null}
          <div className={`human-stage-shell ${isRecordingMode ? 'human-stage-shell-recording' : ''}`}>
            <video
              ref={videoRef}
              className={isRecordingMode ? 'live-feed-video' : `debug-video ${showHumanPreview ? 'debug-video-visible' : ''}`}
              autoPlay
              muted
              playsInline
            />
            <canvas
              ref={skeletonCanvasRef}
              className={isRecordingMode ? 'live-feed-skeleton' : `debug-skeleton ${showHumanPreview ? 'debug-video-visible' : ''}`}
              aria-hidden="true"
            />
            {isRecordingMode && poseStatus === 'no-pose' ? (
              <div className="panel-empty">请站到镜头前，并让上半身进入画面。</div>
            ) : null}
          </div>
        </div>

        <div className={`cat-stage-wrap ${isRecordingMode ? 'cat-stage-wrap-recording' : 'cat-stage-wrap-full'}`}>
          {isRecordingMode ? (
            <div className="stage-card-header">
              <strong>模型猫同步预览</strong>
              <span>Model53 真实骨骼模型</span>
            </div>
          ) : null}
          <div className={`cat-stage-shell ${isRecordingMode ? 'cat-stage-shell-recording' : 'cat-stage-shell-full'}`}>
            <CatStage skin={selectedCat} motion={catMotion} showIkDebug={debugVisible} />
          </div>
        </div>

        <div className="pose-status" data-state={poseStatus}>
          <span className="status-dot" />
          {statusLabels[poseStatus]} · {cameraStatusLabels[cameraStatus]}
        </div>

        {isRecordingMode ? (
          <div className="recording-badge" data-state={recordingStatus}>
            {recordingStatus === 'pending' ? '正在进入录制画面' : '实时动捕录制画面'}
          </div>
        ) : null}

        {error ? (
          <div className="pose-error">
            <strong>摄像头或 Pose 初始化失败</strong>
            <span>{error}</span>
            <small>
              安全上下文：{cameraDiagnostics.secureContext ? '是' : '否'} / 摄像头 API：
              {cameraDiagnostics.mediaDevices ? '可用' : '不可用'}
            </small>
            <small>{cameraPermissionLabels[cameraPermission]}</small>
            <ul className="pose-help-list">
              {troubleshootingTips.map((tip) => (
                <li key={tip}>{tip}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {!isRecordingMode && poseStatus === 'no-pose' ? <div className="pose-empty">请站到镜头前，并让上半身进入画面。</div> : null}

        {debugVisible ? (
          <aside className="debug-panel" aria-label="Pose keypoint status">
            <div className="debug-panel-header">
              <strong>Pose Debug</strong>
              <span>{poseFrame?.hasPose ? 'tracking' : 'no pose'}</span>
            </div>
            <div className="debug-section">
              <div className="debug-section-title">Driver Rig</div>
              <div className="driver-grid">
                <div className="driver-card">
                  <span>躯干偏转</span>
                  <strong>{signedPercent(driverRig.torso.turn)}</strong>
                </div>
                <div className="driver-card">
                  <span>躯干侧倾</span>
                  <strong>{signedPercent(driverRig.torso.lean)}</strong>
                </div>
                <div className="driver-card">
                  <span>下蹲</span>
                  <strong>{signedPercent(driverRig.torso.squat)}</strong>
                </div>
                <div className="driver-card">
                  <span>左臂抬起</span>
                  <strong>{signedPercent(driverRig.leftArm.raise)}</strong>
                </div>
                <div className="driver-card">
                  <span>右臂抬起</span>
                  <strong>{signedPercent(driverRig.rightArm.raise)}</strong>
                </div>
                <div className="driver-card">
                  <span>尾巴摆动</span>
                  <strong>{signedPercent(driverRig.tail.swing)}</strong>
                </div>
                <div className="driver-card">
                  <span>左前爪俯仰</span>
                  <strong>{signedPercent(driverRig.leftArm.pawPitch)}</strong>
                </div>
                <div className="driver-card">
                  <span>右前爪俯仰</span>
                  <strong>{signedPercent(driverRig.rightArm.pawPitch)}</strong>
                </div>
                <div className="driver-card">
                  <span>左前爪翻转</span>
                  <strong>{signedPercent(driverRig.leftArm.pawRoll)}</strong>
                </div>
                <div className="driver-card">
                  <span>右前爪翻转</span>
                  <strong>{signedPercent(driverRig.rightArm.pawRoll)}</strong>
                </div>
                <div className="driver-card">
                  <span>左前肢伸展</span>
                  <strong>{signedPercent(driverRig.leftArm.extension)}</strong>
                </div>
                <div className="driver-card">
                  <span>右前肢伸展</span>
                  <strong>{signedPercent(driverRig.rightArm.extension)}</strong>
                </div>
                <div className="driver-card">
                  <span>左后腿伸展</span>
                  <strong>{signedPercent(driverRig.leftLeg.extension)}</strong>
                </div>
                <div className="driver-card">
                  <span>右后腿伸展</span>
                  <strong>{signedPercent(driverRig.rightLeg.extension)}</strong>
                </div>
                <div className="driver-card">
                  <span>左后脚弯折</span>
                  <strong>{signedPercent(driverRig.leftLeg.footFlex)}</strong>
                </div>
                <div className="driver-card">
                  <span>右后脚弯折</span>
                  <strong>{signedPercent(driverRig.rightLeg.footFlex)}</strong>
                </div>
                <div className="driver-card">
                  <span>左手跟踪</span>
                  <strong>{poseFrame?.hands.left ? 'active' : 'missing'}</strong>
                </div>
                <div className="driver-card">
                  <span>右手跟踪</span>
                  <strong>{poseFrame?.hands.right ? 'active' : 'missing'}</strong>
                </div>
                <div className="driver-card">
                  <span>左脚尖跟踪</span>
                  <strong>{poseFrame?.tracked.leftFootIndex ? 'active' : 'missing'}</strong>
                </div>
                <div className="driver-card">
                  <span>右脚尖跟踪</span>
                  <strong>{poseFrame?.tracked.rightFootIndex ? 'active' : 'missing'}</strong>
                </div>
              </div>
            </div>
            <div className="debug-section">
              <div className="debug-section-title">Semantic To Bone</div>
              <div className="mapping-list">
                {model53SemanticRoutes.map((route) => (
                  <div className="mapping-item" key={route.source}>
                    <span className="mapping-source">{route.source}</span>
                    <strong className="mapping-target">{route.target}</strong>
                  </div>
                ))}
              </div>
            </div>
            <div className="debug-section">
              <div className="debug-section-title">Node Coverage</div>
              <div className="mapping-list">
                {model53NodeCoverage.map((route) => (
                  <div className="mapping-item" key={`${route.mode}:${route.target}`}>
                    <span className="mapping-source">
                      <span className={`mapping-mode mapping-mode-${route.mode}`}>{route.mode}</span>
                      {route.source}
                    </span>
                    <strong className="mapping-target">{route.target}</strong>
                  </div>
                ))}
              </div>
            </div>
            <div className="keypoint-grid">
              {trackedPoseKeypoints.map((keypoint) => {
                const landmark = poseFrame?.tracked[keypoint.key];
                return (
                  <div className={`keypoint ${landmark ? 'keypoint-active' : ''}`} key={keypoint.key}>
                    <span>{keypoint.label}</span>
                    <strong>{confidenceLabel(landmark)}</strong>
                  </div>
                );
              })}
            </div>
          </aside>
        ) : null}

        <div className="live-copy">
          <p className="eyebrow">{isRecordingMode ? 'Web realtime mocap' : '3D pose capture'}</p>
          <h1>{isRecordingMode ? '网页端实时动捕已启动' : '真实模型猫已上台'}</h1>
          <p>
            {isRecordingMode
              ? '左侧是你的真人动捕输入，右侧是同步驱动的 Model53 猫模型。举手、左右摇摆或下蹲后，头、前爪、后腿和尾巴都会实时跟动。'
              : '先点“开启摄像头”完成授权，再举手、左右摇摆或下蹲。Model53 猫模型的头、前爪、后腿和尾巴会跟着动；手部只落到真实的 `hand.L / hand.R`，后脚会额外参考 `ankle` 到 `foot index` 去驱动 `foot.L / foot.R`。'}
          </p>
        </div>

        <div className="live-skin-switcher" aria-label="切换猫咪皮肤">
          {catOptions.map((cat) => (
            <button
              key={cat.id}
              className={selectedCat === cat.id ? 'skin-chip skin-chip-active' : 'skin-chip'}
              type="button"
              onClick={() => setSelectedCat(cat.id)}
            >
              {cat.label}
            </button>
          ))}
        </div>

        <div className="live-actions">
          <button
            className="primary-button"
            onClick={() => void startCapture()}
            disabled={isStartingCapture}
          >
            {isStartingCapture
              ? '正在请求摄像头'
              : cameraStatus === 'active'
                ? '重新连接摄像头'
                : cameraPermission === 'denied' || error
                  ? '重新申请权限'
                  : '开启摄像头'}
          </button>
          <button className="secondary-button" onClick={() => setDebugVisible((value) => !value)}>
            {debugVisible ? '隐藏 Debug' : '显示 Debug'}
          </button>
          <button className="secondary-button" onClick={recalibrate}>
            重新校准
          </button>
          <button className="secondary-button" onClick={onBack}>
            停止并返回
          </button>
          <button
            className={isRecordingMode ? 'secondary-button' : 'primary-button'}
            onClick={() => (isRecordingMode ? setRecordingStatus('idle') : void beginRecording())}
            disabled={isStartingCapture}
          >
            {isRecordingMode ? '返回舞台封面' : isStartingCapture ? '正在进入录制画面' : '开始录制'}
          </button>
        </div>
      </section>
    </main>
  );
}

export default function App() {
  const selectedCat = useAppStore((state) => state.selectedCat);
  const setSelectedCat = useAppStore((state) => state.setSelectedCat);
  const [started, setStarted] = useState(() => new URLSearchParams(window.location.search).get('start') === '1');

  if (started) {
    return <LiveStage onBack={() => setStarted(false)} />;
  }

  return (
    <main className="app">
      <section className="home-panel">
        <div className="intro">
          <p className="eyebrow">真人动捕 · 真实模型猫</p>
          <h1>Model53 猫咪动捕跳舞</h1>
          <p className="subtitle">站到镜头前，让已经绑定骨骼的真实猫模型跟随你的动作。</p>
        </div>

        <div className="cat-selector" aria-label="选择猫咪">
          {catOptions.map((cat) => (
            <button
              key={cat.id}
              className={`cat-card ${selectedCat === cat.id ? 'cat-card-active' : ''}`}
              type="button"
              onClick={() => setSelectedCat(cat.id)}
            >
              {cat.imageUrl ? (
                <span className="cat-token cat-token-photo">
                  <img src={cat.imageUrl} alt="" />
                </span>
              ) : (
                <span className={`cat-token cat-token-${cat.id}`} />
              )}
              <span className="cat-card-text">
                <strong>{cat.label}</strong>
                <span>{cat.description}</span>
              </span>
            </button>
          ))}
        </div>

        <button className="primary-button start-button" type="button" onClick={() => setStarted(true)}>
          开始跳舞
        </button>
      </section>
    </main>
  );
}
