import type { Landmark, NormalizedLandmark } from '@mediapipe/tasks-vision';
import type { CatMotionProps } from '../cat/ProceduralCat';
import { cloneDriverRigState, driverRigToCatMotion, idleDriverRigState, type DriverRigState } from '../rig/driverRig';
import type { PoseFrame } from './poseService';

export type CatMotionState = Required<CatMotionProps>;

type PoseKey =
  | 'nose'
  | 'leftEar'
  | 'rightEar'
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

type HandKey = 'wrist' | 'thumbTip' | 'indexMcp' | 'middleMcp' | 'pinkyMcp' | 'indexTip';

type Point3 = {
  x: number;
  y: number;
  z: number;
  visibility?: number;
};

type Vector3 = {
  x: number;
  y: number;
  z: number;
};

type KeyPose<T extends Point3> = Partial<Record<PoseKey, T>>;
type KeyHand<T extends Point3> = Partial<Record<HandKey, T>>;

const SMOOTH_PREVIOUS_WEIGHT = 0.68;
const SMOOTH_CURRENT_WEIGHT = 0.32;
const MIN_VISIBILITY = 0.35;

const landmarkIndexes: Record<PoseKey, number> = {
  nose: 0,
  leftEar: 7,
  rightEar: 8,
  leftShoulder: 11,
  rightShoulder: 12,
  leftElbow: 13,
  rightElbow: 14,
  leftWrist: 15,
  rightWrist: 16,
  leftHip: 23,
  rightHip: 24,
  leftKnee: 25,
  rightKnee: 26,
  leftAnkle: 27,
  rightAnkle: 28,
  leftFootIndex: 31,
  rightFootIndex: 32,
};

const handLandmarkIndexes: Record<HandKey, number> = {
  wrist: 0,
  thumbTip: 4,
  indexMcp: 5,
  indexTip: 8,
  middleMcp: 9,
  pinkyMcp: 17,
};

const scalarMotionKeys = [
  'bodyLean',
  'bodyTurn',
  'spineBend',
  'leftArmRaise',
  'rightArmRaise',
  'leftUpperArmAngle',
  'rightUpperArmAngle',
  'leftForearmAngle',
  'rightForearmAngle',
  'leftElbowBend',
  'rightElbowBend',
  'leftArmExtension',
  'rightArmExtension',
  'leftArmSide',
  'rightArmSide',
  'leftArmReach',
  'rightArmReach',
  'leftForearmReach',
  'rightForearmReach',
  'leftPawPitch',
  'rightPawPitch',
  'leftPawRoll',
  'rightPawRoll',
  'leftLegLift',
  'rightLegLift',
  'leftUpperLegAngle',
  'rightUpperLegAngle',
  'leftLowerLegAngle',
  'rightLowerLegAngle',
  'leftKneeBend',
  'rightKneeBend',
  'leftLegExtension',
  'rightLegExtension',
  'leftLegReach',
  'rightLegReach',
  'leftLowerLegReach',
  'rightLowerLegReach',
  'leftFootFlex',
  'rightFootFlex',
  'hipShift',
  'squat',
  'bounce',
  'tailSwing',
  'tailCurl',
] as const;

export const idleCatMotion: CatMotionState = {
  ...driverRigToCatMotion(idleDriverRigState),
};

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function isVisible<T extends { visibility?: number }>(landmark?: T): landmark is T {
  return Boolean(landmark && (landmark.visibility ?? 1) >= MIN_VISIBILITY);
}

function average(a: number, b: number) {
  return (a + b) / 2;
}

function midpoint<T extends Point3>(a?: T, b?: T): Point3 | undefined {
  if (!a || !b) {
    return undefined;
  }

  return {
    x: average(a.x, b.x),
    y: average(a.y, b.y),
    z: average(a.z, b.z),
    visibility: Math.min(a.visibility ?? 1, b.visibility ?? 1),
  };
}

function subtract(a: Point3, b: Point3): Vector3 {
  return {
    x: a.x - b.x,
    y: a.y - b.y,
    z: a.z - b.z,
  };
}

function vectorLength(vector: Vector3) {
  return Math.hypot(vector.x, vector.y, vector.z);
}

function normalize(vector: Vector3) {
  const length = vectorLength(vector);
  if (length < 0.0001) {
    return undefined;
  }

  return {
    x: vector.x / length,
    y: vector.y / length,
    z: vector.z / length,
  };
}

function segmentDirection(start?: Point3, end?: Point3) {
  if (!start || !end) {
    return undefined;
  }

  return normalize(subtract(end, start));
}

function smoothNumber(previous: number, current: number) {
  return previous * SMOOTH_PREVIOUS_WEIGHT + current * SMOOTH_CURRENT_WEIGHT;
}

function smoothTuple(previous: [number, number, number], current: [number, number, number]): [number, number, number] {
  return [
    smoothNumber(previous[0], current[0]),
    smoothNumber(previous[1], current[1]),
    smoothNumber(previous[2], current[2]),
  ];
}

function cloneMotion(motion: CatMotionState): CatMotionState {
  return {
    ...motion,
    headRotation: [...motion.headRotation],
    neckRotation: [...motion.neckRotation],
  };
}

function getKeyPose<T extends Point3>(landmarks: T[]) {
  const pose: KeyPose<T> = {};

  for (const [key, index] of Object.entries(landmarkIndexes) as Array<[PoseKey, number]>) {
    const landmark = landmarks[index];
    if (isVisible(landmark)) {
      pose[key] = landmark;
    }
  }

  return pose;
}

function getHandPose<T extends Point3>(landmarks: T[]) {
  const pose: KeyHand<T> = {};

  for (const [key, index] of Object.entries(handLandmarkIndexes) as Array<[HandKey, number]>) {
    const landmark = landmarks[index];
    if (isVisible(landmark)) {
      pose[key] = landmark;
    }
  }

  return pose;
}

function hasCorePose<T extends Point3>(
  pose: KeyPose<T>,
): pose is KeyPose<T> &
  Required<Pick<KeyPose<T>, 'nose' | 'leftShoulder' | 'rightShoulder' | 'leftHip' | 'rightHip'>> {
  return Boolean(pose.nose && pose.leftShoulder && pose.rightShoulder && pose.leftHip && pose.rightHip);
}

function jointBend(a?: Point3, b?: Point3, c?: Point3) {
  if (!a || !b || !c) {
    return 0;
  }

  const ab = subtract(a, b);
  const cb = subtract(c, b);
  const abLength = vectorLength(ab);
  const cbLength = vectorLength(cb);

  if (abLength < 0.001 || cbLength < 0.001) {
    return 0;
  }

  const cosine = clamp((ab.x * cb.x + ab.y * cb.y + ab.z * cb.z) / (abLength * cbLength), -1, 1);
  return clamp((Math.PI - Math.acos(cosine)) / 1.32, 0, 1);
}

function distance(a?: Point3, b?: Point3) {
  return a && b ? vectorLength(subtract(a, b)) : 0;
}

function limbExtension(a?: Point3, b?: Point3, c?: Point3) {
  const upper = distance(a, b);
  const lower = distance(b, c);
  const reach = distance(a, c);

  if (upper < 0.0001 || lower < 0.0001) {
    return 0;
  }

  return clamp(reach / (upper + lower), 0, 1);
}

function limbRaise(parent?: NormalizedLandmark, end?: NormalizedLandmark, direction?: Vector3, bias = 0.08) {
  const projectedLift = parent && end ? clamp((parent.y - end.y + bias) * 3.25, 0, 1) : 0;
  const directionalLift = direction ? clamp((-direction.y + 0.16) / 1.06, 0, 1) : 0;
  return clamp(Math.max(projectedLift, directionalLift * 0.96), 0, 1);
}

function limbSide(parent?: NormalizedLandmark, end?: NormalizedLandmark, direction?: Vector3) {
  const projectedSide = parent && end ? clamp((parent.x - end.x) * 4.1, -1, 1) : 0;
  const directionalSide = direction ? clamp(-direction.x * 1.4, -1, 1) : 0;
  return clamp(projectedSide * 0.62 + directionalSide * 0.38, -1, 1);
}

function segmentAngle(start: NormalizedLandmark | undefined, end: NormalizedLandmark | undefined, fallback: number) {
  if (!start || !end) {
    return fallback;
  }

  const dx = start.x - end.x;
  const dy = end.y - start.y;

  if (Math.hypot(dx, dy) < 0.005) {
    return fallback;
  }

  return clamp(Math.atan2(dx, dy), -2.85, 2.85);
}

function segmentReach(direction?: Vector3) {
  return direction ? clamp(-direction.z * 1.55, -1, 1) : 0;
}

function depthTwist(left?: Point3, right?: Point3) {
  if (!left || !right) {
    return 0;
  }

  const width = Math.max(Math.abs(right.x - left.x), 0.04);
  return clamp(((right.z - left.z) / width) * 0.75, -1, 1);
}

function torsoSideTilt(top?: Point3, bottom?: Point3) {
  if (!top || !bottom) {
    return 0;
  }

  const height = Math.max(Math.abs(bottom.y - top.y), 0.04);
  return clamp((top.x - bottom.x) / height, -0.45, 0.45);
}

function torsoForwardTilt(top?: Point3, bottom?: Point3) {
  if (!top || !bottom) {
    return 0;
  }

  const height = Math.max(Math.abs(bottom.y - top.y), 0.04);
  return clamp((top.z - bottom.z) / height, -0.45, 0.45);
}

function headRollFromEars(leftEar?: NormalizedLandmark, rightEar?: NormalizedLandmark) {
  if (!leftEar || !rightEar) {
    return 0;
  }

  return clamp(Math.atan2(rightEar.y - leftEar.y, rightEar.x - leftEar.x) * 1.4, -0.35, 0.35);
}

function handPitch<T extends Point3>(hand: KeyHand<T>) {
  const fingerDirection = segmentDirection(hand.wrist, hand.indexTip ?? hand.middleMcp);
  if (!fingerDirection) {
    return undefined;
  }

  return clamp((-fingerDirection.y + 0.16) * 0.92 + fingerDirection.z * 0.28, -1, 1);
}

function handRoll<T extends Point3>(hand: KeyHand<T>) {
  if (!hand.indexMcp || !hand.pinkyMcp) {
    return undefined;
  }

  return clamp(Math.atan2(hand.indexMcp.y - hand.pinkyMcp.y, hand.indexMcp.x - hand.pinkyMcp.x) * 1.12, -1, 1);
}

function footFlex(
  start?: NormalizedLandmark,
  end?: NormalizedLandmark,
  direction?: Vector3,
) {
  const planar = start && end ? clamp(segmentAngle(start, end, 0) / 1.4, -1, 1) : 0;
  const depth = direction ? clamp(-direction.z * 1.15, -1, 1) : 0;
  return clamp(planar * 0.72 + depth * 0.28, -1, 1);
}

function mapPoseToDriverRig(frame: PoseFrame): DriverRigState {
  const imagePose = getKeyPose(frame.landmarks);
  if (!hasCorePose(imagePose)) {
    return cloneDriverRigState(idleDriverRigState);
  }

  const worldPose = getKeyPose(frame.worldLandmarks);

  const shoulderCenter = midpoint(imagePose.leftShoulder, imagePose.rightShoulder);
  const hipCenter = midpoint(imagePose.leftHip, imagePose.rightHip);
  const shoulderCenterWorld = midpoint(worldPose.leftShoulder, worldPose.rightShoulder);
  const hipCenterWorld = midpoint(worldPose.leftHip, worldPose.rightHip);

  if (!shoulderCenter || !hipCenter) {
    return cloneDriverRigState(idleDriverRigState);
  }

  const torsoHeight = Math.max(0.05, hipCenter.y - shoulderCenter.y);
  const torsoLean3d = torsoSideTilt(shoulderCenterWorld, hipCenterWorld);
  const torsoPitch3d = torsoForwardTilt(shoulderCenterWorld, hipCenterWorld);

  const leftUpperArmDirection = segmentDirection(worldPose.leftShoulder, worldPose.leftElbow);
  const rightUpperArmDirection = segmentDirection(worldPose.rightShoulder, worldPose.rightElbow);
  const leftForearmDirection = segmentDirection(worldPose.leftElbow, worldPose.leftWrist);
  const rightForearmDirection = segmentDirection(worldPose.rightElbow, worldPose.rightWrist);
  const leftUpperLegDirection = segmentDirection(worldPose.leftHip, worldPose.leftKnee);
  const rightUpperLegDirection = segmentDirection(worldPose.rightHip, worldPose.rightKnee);
  const leftLowerLegDirection = segmentDirection(worldPose.leftKnee, worldPose.leftAnkle);
  const rightLowerLegDirection = segmentDirection(worldPose.rightKnee, worldPose.rightAnkle);
  const leftFootDirection = segmentDirection(worldPose.leftAnkle, worldPose.leftFootIndex);
  const rightFootDirection = segmentDirection(worldPose.rightAnkle, worldPose.rightFootIndex);

  const leftArmRaise = limbRaise(imagePose.leftShoulder, imagePose.leftWrist, leftUpperArmDirection);
  const rightArmRaise = limbRaise(imagePose.rightShoulder, imagePose.rightWrist, rightUpperArmDirection);
  const leftElbowBend = clamp(0.14 + jointBend(worldPose.leftShoulder, worldPose.leftElbow, worldPose.leftWrist) * 0.9, 0, 1);
  const rightElbowBend = clamp(0.14 + jointBend(worldPose.rightShoulder, worldPose.rightElbow, worldPose.rightWrist) * 0.9, 0, 1);
  const leftArmSide = limbSide(imagePose.leftShoulder, imagePose.leftWrist, leftUpperArmDirection);
  const rightArmSide = limbSide(imagePose.rightShoulder, imagePose.rightWrist, rightUpperArmDirection);
  const leftKneeBend = clamp(0.1 + jointBend(worldPose.leftHip, worldPose.leftKnee, worldPose.leftAnkle) * 0.95, 0, 1);
  const rightKneeBend = clamp(0.1 + jointBend(worldPose.rightHip, worldPose.rightKnee, worldPose.rightAnkle) * 0.95, 0, 1);
  const leftLegLift = limbRaise(imagePose.leftHip, imagePose.leftKnee, leftUpperLegDirection, -0.02);
  const rightLegLift = limbRaise(imagePose.rightHip, imagePose.rightKnee, rightUpperLegDirection, -0.02);

  const leftUpperArmAngle = segmentAngle(imagePose.leftShoulder, imagePose.leftElbow, idleCatMotion.leftUpperArmAngle);
  const rightUpperArmAngle = segmentAngle(imagePose.rightShoulder, imagePose.rightElbow, idleCatMotion.rightUpperArmAngle);
  const leftForearmAngle = segmentAngle(imagePose.leftElbow, imagePose.leftWrist, leftUpperArmAngle);
  const rightForearmAngle = segmentAngle(imagePose.rightElbow, imagePose.rightWrist, rightUpperArmAngle);
  const leftUpperLegAngle = segmentAngle(imagePose.leftHip, imagePose.leftKnee, idleCatMotion.leftUpperLegAngle);
  const rightUpperLegAngle = segmentAngle(imagePose.rightHip, imagePose.rightKnee, idleCatMotion.rightUpperLegAngle);
  const leftLowerLegAngle = segmentAngle(imagePose.leftKnee, imagePose.leftAnkle, leftUpperLegAngle);
  const rightLowerLegAngle = segmentAngle(imagePose.rightKnee, imagePose.rightAnkle, rightUpperLegAngle);

  const bodyLean = clamp((shoulderCenter.x - hipCenter.x) * 3.35 + torsoLean3d * 0.4, -0.7, 0.7);
  const bodyTurn = clamp(depthTwist(worldPose.leftShoulder, worldPose.rightShoulder) * 1.34 + depthTwist(worldPose.leftHip, worldPose.rightHip) * 0.96, -1, 1);
  const squat = clamp(Math.max((hipCenter.y - 0.56) * 2.5, ((leftKneeBend + rightKneeBend) / 2 - 0.18) * 0.8), 0, 1);
  const bounce = clamp((0.58 - hipCenter.y) * 3.8 + Math.max(leftLegLift, rightLegLift) * 0.24 - squat * 0.12, 0, 1);
  const hipShift = clamp((hipCenter.x - 0.5) * 1.55, -0.6, 0.6);
  const spineBend = clamp((0.34 - torsoHeight) * 2.24 + squat * 0.22 - torsoPitch3d * 0.24, -0.4, 0.58);

  const headRotation: [number, number, number] = [
    clamp((imagePose.nose.y - shoulderCenter.y + 0.18) * 2.1 - torsoPitch3d * 0.12, -0.55, 0.6),
    clamp((imagePose.nose.x - shoulderCenter.x) * 3 + bodyTurn * 0.25, -0.85, 0.85),
    clamp(headRollFromEars(imagePose.leftEar, imagePose.rightEar) - bodyLean * 0.28, -0.5, 0.5),
  ];
  const neckRotation: [number, number, number] = [
    clamp(headRotation[0] * 0.56 + spineBend * 0.18, -0.4, 0.4),
    clamp(headRotation[1] * 0.42 + bodyTurn * 0.08, -0.45, 0.45),
    clamp(headRotation[2] * 0.64 - bodyLean * 0.08, -0.35, 0.35),
  ];
  const leftHandPose = frame.hands.left ? getHandPose(frame.hands.left.landmarks) : {};
  const rightHandPose = frame.hands.right ? getHandPose(frame.hands.right.landmarks) : {};
  const leftHandWorldPose = frame.hands.left ? getHandPose(frame.hands.left.worldLandmarks) : {};
  const rightHandWorldPose = frame.hands.right ? getHandPose(frame.hands.right.worldLandmarks) : {};
  const leftArmExtension = limbExtension(worldPose.leftShoulder, worldPose.leftElbow, worldPose.leftWrist);
  const rightArmExtension = limbExtension(worldPose.rightShoulder, worldPose.rightElbow, worldPose.rightWrist);
  const leftLegExtension = limbExtension(worldPose.leftHip, worldPose.leftKnee, worldPose.leftAnkle);
  const rightLegExtension = limbExtension(worldPose.rightHip, worldPose.rightKnee, worldPose.rightAnkle);

  return {
    headRotation,
    neckRotation,
    torso: {
      lean: bodyLean,
      turn: bodyTurn,
      spineBend,
      hipShift,
      squat,
      bounce,
    },
    leftArm: {
      raise: leftArmRaise,
      upperAngle: leftUpperArmAngle,
      lowerAngle: leftForearmAngle,
      elbowBend: leftElbowBend,
      extension: leftArmExtension,
      side: leftArmSide,
      reach: segmentReach(leftUpperArmDirection),
      forearmReach: segmentReach(leftForearmDirection),
      pawPitch: handPitch(leftHandWorldPose) ?? handPitch(leftHandPose) ?? 0,
      pawRoll: handRoll(leftHandWorldPose) ?? handRoll(leftHandPose) ?? 0,
    },
    rightArm: {
      raise: rightArmRaise,
      upperAngle: rightUpperArmAngle,
      lowerAngle: rightForearmAngle,
      elbowBend: rightElbowBend,
      extension: rightArmExtension,
      side: rightArmSide,
      reach: segmentReach(rightUpperArmDirection),
      forearmReach: segmentReach(rightForearmDirection),
      pawPitch: handPitch(rightHandWorldPose) ?? handPitch(rightHandPose) ?? 0,
      pawRoll: handRoll(rightHandWorldPose) ?? handRoll(rightHandPose) ?? 0,
    },
    leftLeg: {
      lift: leftLegLift,
      upperAngle: leftUpperLegAngle,
      lowerAngle: leftLowerLegAngle,
      kneeBend: leftKneeBend,
      extension: leftLegExtension,
      reach: segmentReach(leftUpperLegDirection),
      lowerReach: segmentReach(leftLowerLegDirection),
      footFlex: footFlex(imagePose.leftAnkle, imagePose.leftFootIndex, leftFootDirection),
    },
    rightLeg: {
      lift: rightLegLift,
      upperAngle: rightUpperLegAngle,
      lowerAngle: rightLowerLegAngle,
      kneeBend: rightKneeBend,
      extension: rightLegExtension,
      reach: segmentReach(rightUpperLegDirection),
      lowerReach: segmentReach(rightLowerLegDirection),
      footFlex: footFlex(imagePose.rightAnkle, imagePose.rightFootIndex, rightFootDirection),
    },
    tail: {
      swing: clamp(bodyLean * 1.25 + bodyTurn * 0.42 + (leftArmRaise - rightArmRaise) * 0.18 + (leftLegLift - rightLegLift) * 0.12, -1, 1),
      curl: clamp(0.3 + squat * 0.34 + Math.abs(bodyTurn) * 0.06 + bounce * 0.14, 0.18, 0.86),
    },
  };
}

export class PoseToCatMapper {
  private previous = cloneMotion(idleCatMotion);
  private latestDriverRig = cloneDriverRigState(idleDriverRigState);

  update(frame?: PoseFrame | null): CatMotionState {
    const targetDriverRig = frame?.hasPose ? mapPoseToDriverRig(frame) : cloneDriverRigState(idleDriverRigState);
    const target = driverRigToCatMotion(targetDriverRig);
    const next = cloneMotion(this.previous);
    this.latestDriverRig = cloneDriverRigState(targetDriverRig);

    next.headRotation = smoothTuple(this.previous.headRotation, target.headRotation);
    next.neckRotation = smoothTuple(this.previous.neckRotation, target.neckRotation);

    for (const key of scalarMotionKeys) {
      next[key] = smoothNumber(this.previous[key], target[key]);
    }

    this.previous = cloneMotion(next);
    return next;
  }

  reset() {
    this.previous = cloneMotion(idleCatMotion);
    this.latestDriverRig = cloneDriverRigState(idleDriverRigState);
  }

  getDriverRig() {
    return cloneDriverRigState(this.latestDriverRig);
  }
}
