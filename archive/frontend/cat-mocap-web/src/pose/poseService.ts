import {
  FilesetResolver,
  HandLandmarker,
  type Landmark,
  PoseLandmarker,
  type HandLandmarkerResult,
  type NormalizedLandmark,
  type PoseLandmarkerResult,
} from '@mediapipe/tasks-vision';

export type TrackedPoseKeypoint =
  | 'nose'
  | 'leftShoulder'
  | 'rightShoulder'
  | 'leftElbow'
  | 'rightElbow'
  | 'leftWrist'
  | 'rightWrist'
  | 'leftHip'
  | 'rightHip'
  | 'leftKnee'
  | 'rightKnee'
  | 'leftAnkle'
  | 'rightAnkle'
  | 'leftFootIndex'
  | 'rightFootIndex';

export type PoseFrame = {
  timestamp: number;
  hasPose: boolean;
  landmarks: NormalizedLandmark[];
  worldLandmarks: Landmark[];
  tracked: Partial<Record<TrackedPoseKeypoint, NormalizedLandmark>>;
  hands: Partial<Record<TrackedHandSide, TrackedHand>>;
};

export type TrackedHandSide = 'left' | 'right';
export type TrackedHandKeypoint = 'wrist' | 'thumbTip' | 'indexMcp' | 'middleMcp' | 'pinkyMcp' | 'indexTip';

export type TrackedHand = {
  handedness: TrackedHandSide;
  score: number;
  landmarks: NormalizedLandmark[];
  worldLandmarks: Landmark[];
  tracked: Partial<Record<TrackedHandKeypoint, NormalizedLandmark>>;
};

export type PoseServiceStatus = 'idle' | 'loading-model' | 'starting-camera' | 'detecting' | 'no-pose' | 'stopped';
export type CameraPermissionState = PermissionState | 'unsupported' | 'query-failed';

export type PoseServiceCallbacks = {
  onFrame: (frame: PoseFrame) => void;
  onStatus?: (status: PoseServiceStatus) => void;
  onError?: (error: Error) => void;
};

const WASM_URL = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.35/wasm';
const POSE_MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task';
const HAND_MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';

const MIN_VISIBILITY = 0.25;
const CAMERA_REQUESTS: MediaStreamConstraints[] = [
  {
    audio: false,
    video: {
      width: { ideal: 960 },
      height: { ideal: 720 },
      facingMode: 'user',
    },
  },
  {
    audio: false,
    video: {
      facingMode: 'user',
    },
  },
  {
    audio: false,
    video: true,
  },
];

export async function readCameraPermissionState(): Promise<CameraPermissionState> {
  if (typeof navigator === 'undefined' || typeof navigator.permissions?.query !== 'function') {
    return 'unsupported';
  }

  try {
    const permissionStatus = await navigator.permissions.query({ name: 'camera' as PermissionName });
    return permissionStatus.state;
  } catch {
    return 'query-failed';
  }
}

export const trackedPoseKeypoints: Array<{ key: TrackedPoseKeypoint; label: string; index: number }> = [
  { key: 'nose', label: 'Nose', index: 0 },
  { key: 'leftShoulder', label: 'L Shoulder', index: 11 },
  { key: 'rightShoulder', label: 'R Shoulder', index: 12 },
  { key: 'leftElbow', label: 'L Elbow', index: 13 },
  { key: 'rightElbow', label: 'R Elbow', index: 14 },
  { key: 'leftWrist', label: 'L Wrist', index: 15 },
  { key: 'rightWrist', label: 'R Wrist', index: 16 },
  { key: 'leftHip', label: 'L Hip', index: 23 },
  { key: 'rightHip', label: 'R Hip', index: 24 },
  { key: 'leftKnee', label: 'L Knee', index: 25 },
  { key: 'rightKnee', label: 'R Knee', index: 26 },
  { key: 'leftAnkle', label: 'L Ankle', index: 27 },
  { key: 'rightAnkle', label: 'R Ankle', index: 28 },
  { key: 'leftFootIndex', label: 'L Foot', index: 31 },
  { key: 'rightFootIndex', label: 'R Foot', index: 32 },
];

const trackedHandKeypoints: Array<{ key: TrackedHandKeypoint; index: number }> = [
  { key: 'wrist', index: 0 },
  { key: 'thumbTip', index: 4 },
  { key: 'indexMcp', index: 5 },
  { key: 'indexTip', index: 8 },
  { key: 'middleMcp', index: 9 },
  { key: 'pinkyMcp', index: 17 },
];

let sharedVision: Promise<Awaited<ReturnType<typeof FilesetResolver.forVisionTasks>>> | null = null;
let sharedPoseLandmarker: Promise<PoseLandmarker> | null = null;
let sharedHandLandmarker: Promise<HandLandmarker> | null = null;

function isLandmarkVisible(landmark?: NormalizedLandmark): landmark is NormalizedLandmark {
  return Boolean(landmark && (landmark.visibility ?? 1) >= MIN_VISIBILITY);
}

function emptyHandResult(): HandLandmarkerResult {
  return {
    landmarks: [],
    worldLandmarks: [],
    handedness: [],
    handednesses: [],
  };
}

function getTrackedHands(result: HandLandmarkerResult) {
  const hands: Partial<Record<TrackedHandSide, TrackedHand>> = {};

  for (let handIndex = 0; handIndex < result.landmarks.length; handIndex += 1) {
    const landmarks = result.landmarks[handIndex] ?? [];
    const worldLandmarks = result.worldLandmarks[handIndex] ?? [];
    const handedness = result.handedness[handIndex]?.[0] ?? result.handednesses[handIndex]?.[0];
    const side = handedness?.categoryName?.toLowerCase().includes('left')
      ? 'left'
      : handedness?.categoryName?.toLowerCase().includes('right')
        ? 'right'
        : undefined;

    if (!side) {
      continue;
    }

    const tracked: Partial<Record<TrackedHandKeypoint, NormalizedLandmark>> = {};
    for (const keypoint of trackedHandKeypoints) {
      const landmark = landmarks[keypoint.index];
      if (isLandmarkVisible(landmark)) {
        tracked[keypoint.key] = { ...landmark };
      }
    }

    const score = handedness?.score ?? 0;
    if (!hands[side] || score >= (hands[side]?.score ?? 0)) {
      hands[side] = {
        handedness: side,
        score,
        landmarks: landmarks.map((landmark) => ({ ...landmark })),
        worldLandmarks: worldLandmarks.map((landmark) => ({ ...landmark })),
        tracked,
      };
    }
  }

  return hands;
}

function toPoseFrame(result: PoseLandmarkerResult, handResult: HandLandmarkerResult, timestamp: number): PoseFrame {
  const landmarks = result.landmarks[0] ?? [];
  const worldLandmarks = result.worldLandmarks[0] ?? [];
  const tracked: Partial<Record<TrackedPoseKeypoint, NormalizedLandmark>> = {};

  for (const keypoint of trackedPoseKeypoints) {
    const landmark = landmarks[keypoint.index];
    if (isLandmarkVisible(landmark)) {
      tracked[keypoint.key] = { ...landmark };
    }
  }

  const hasPose = Boolean(tracked.nose && tracked.leftShoulder && tracked.rightShoulder && tracked.leftHip && tracked.rightHip);

  return {
    timestamp,
    hasPose,
    landmarks: landmarks.map((landmark) => ({ ...landmark })),
    worldLandmarks: worldLandmarks.map((landmark) => ({ ...landmark })),
    tracked,
    hands: getTrackedHands(handResult),
  };
}

async function getVision() {
  sharedVision ??= FilesetResolver.forVisionTasks(WASM_URL);
  return sharedVision;
}

async function createPoseLandmarker() {
  const vision = await getVision();

  return PoseLandmarker.createFromOptions(vision, {
    baseOptions: {
      modelAssetPath: POSE_MODEL_URL,
      delegate: 'CPU',
    },
    runningMode: 'VIDEO',
    numPoses: 1,
    minPoseDetectionConfidence: 0.35,
    minPosePresenceConfidence: 0.35,
    minTrackingConfidence: 0.35,
  });
}

async function getPoseLandmarker() {
  sharedPoseLandmarker ??= createPoseLandmarker();
  return sharedPoseLandmarker;
}

async function createHandLandmarker() {
  const vision = await getVision();

  return HandLandmarker.createFromOptions(vision, {
    baseOptions: {
      modelAssetPath: HAND_MODEL_URL,
      delegate: 'CPU',
    },
    runningMode: 'VIDEO',
    numHands: 2,
    minHandDetectionConfidence: 0.35,
    minHandPresenceConfidence: 0.35,
    minTrackingConfidence: 0.35,
  });
}

async function getHandLandmarker() {
  sharedHandLandmarker ??= createHandLandmarker();
  return sharedHandLandmarker;
}

function getCameraErrorMessage(error: unknown) {
  if (!(error instanceof DOMException)) {
    return error instanceof Error ? error.message : '摄像头启动失败';
  }

  if (error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError') {
    return '摄像头权限被拒绝。请在浏览器地址栏或系统设置里允许摄像头权限后重试。';
  }

  if (error.name === 'NotFoundError' || error.name === 'DevicesNotFoundError') {
    return '没有找到可用摄像头。请连接摄像头后重试。';
  }

  if (error.name === 'NotReadableError' || error.name === 'TrackStartError') {
    return '摄像头正被其他应用占用，请关闭其他使用摄像头的软件后重试。';
  }

  if (error.name === 'OverconstrainedError') {
    return '当前摄像头不支持请求的分辨率或朝向设置，请改用默认摄像头后重试。';
  }

  if (error.name === 'SecurityError') {
    return '当前页面不允许访问摄像头。请使用 localhost 或 HTTPS 地址打开。';
  }

  return `${error.name}: ${error.message}`;
}

function canRetryCameraRequest(error: unknown) {
  return error instanceof DOMException && (error.name === 'OverconstrainedError' || error.name === 'NotFoundError');
}

async function requestCameraStream() {
  let lastError: unknown;

  for (let attempt = 0; attempt < CAMERA_REQUESTS.length; attempt += 1) {
    try {
      return await navigator.mediaDevices.getUserMedia(CAMERA_REQUESTS[attempt]);
    } catch (error) {
      lastError = error;
      if (attempt === CAMERA_REQUESTS.length - 1 || !canRetryCameraRequest(error)) {
        throw error;
      }
    }
  }

  throw lastError instanceof Error ? lastError : new Error('摄像头启动失败');
}

export class BrowserPoseService {
  private animationFrameId: number | null = null;
  private lastVideoTime = -1;
  private runId = 0;
  private stream: MediaStream | null = null;
  private running = false;

  async start(video: HTMLVideoElement, callbacks: PoseServiceCallbacks) {
    this.stop(video);
    const runId = this.runId;

    try {
      if (!window.isSecureContext) {
        throw new Error('当前页面不是安全上下文。摄像头需要 localhost 或 HTTPS。');
      }

      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('当前浏览器不支持 getUserMedia 摄像头 API。请使用桌面 Chrome 或 Safari。');
      }

      callbacks.onStatus?.('starting-camera');
      let stream: MediaStream;
      try {
        stream = await requestCameraStream();
      } catch (cameraError) {
        throw new Error(getCameraErrorMessage(cameraError));
      }

      if (runId !== this.runId) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      this.stream = stream;
      video.srcObject = this.stream;
      video.muted = true;
      video.playsInline = true;
      await video.play();

      callbacks.onStatus?.('loading-model');
      const [landmarker, handLandmarker] = await Promise.all([
        getPoseLandmarker(),
        getHandLandmarker().catch((error) => {
          console.warn('Hand Landmarker unavailable, continuing with pose only.', error);
          return null;
        }),
      ]);
      if (runId !== this.runId) {
        return;
      }

      this.running = true;
      callbacks.onStatus?.('detecting');

      const detect = () => {
        if (!this.running || runId !== this.runId) {
          return;
        }

        if (video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && video.currentTime !== this.lastVideoTime) {
          this.lastVideoTime = video.currentTime;
          const timestamp = performance.now();
          const result = landmarker.detectForVideo(video, timestamp);
          const handResult = handLandmarker?.detectForVideo(video, timestamp) ?? emptyHandResult();
          const frame = toPoseFrame(result, handResult, timestamp);
          callbacks.onFrame(frame);
          callbacks.onStatus?.(frame.hasPose ? 'detecting' : 'no-pose');
        }

        this.animationFrameId = window.requestAnimationFrame(detect);
      };

      this.animationFrameId = window.requestAnimationFrame(detect);
    } catch (cause) {
      this.stop(video);
      callbacks.onError?.(cause instanceof Error ? cause : new Error('Failed to start pose detection'));
    }
  }

  stop(video?: HTMLVideoElement | null) {
    this.runId += 1;
    this.running = false;
    this.lastVideoTime = -1;

    if (this.animationFrameId !== null) {
      window.cancelAnimationFrame(this.animationFrameId);
      this.animationFrameId = null;
    }

    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;

    if (video) {
      video.pause();
      video.srcObject = null;
    }
  }
}
