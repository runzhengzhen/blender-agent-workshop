import type { CatMotionProps } from '../cat/ProceduralCat';

export type DriverRotation = [number, number, number];

export type DriverArmState = {
  raise: number;
  upperAngle: number;
  lowerAngle: number;
  elbowBend: number;
  extension: number;
  side: number;
  reach: number;
  forearmReach: number;
  pawPitch: number;
  pawRoll: number;
};

export type DriverLegState = {
  lift: number;
  upperAngle: number;
  lowerAngle: number;
  kneeBend: number;
  extension: number;
  reach: number;
  lowerReach: number;
  footFlex: number;
};

export type DriverRigState = {
  headRotation: DriverRotation;
  neckRotation: DriverRotation;
  torso: {
    lean: number;
    turn: number;
    spineBend: number;
    hipShift: number;
    squat: number;
    bounce: number;
  };
  leftArm: DriverArmState;
  rightArm: DriverArmState;
  leftLeg: DriverLegState;
  rightLeg: DriverLegState;
  tail: {
    swing: number;
    curl: number;
  };
};

export const idleDriverRigState: DriverRigState = {
  headRotation: [0, 0, 0],
  neckRotation: [0, 0, 0],
  torso: {
    lean: 0,
    turn: 0,
    spineBend: 0,
    hipShift: 0,
    squat: 0,
    bounce: 0,
  },
  leftArm: {
    raise: 0,
    upperAngle: 0.14,
    lowerAngle: 0.08,
    elbowBend: 0.24,
    extension: 0,
    side: 0,
    reach: 0,
    forearmReach: 0,
    pawPitch: 0,
    pawRoll: 0,
  },
  rightArm: {
    raise: 0,
    upperAngle: -0.14,
    lowerAngle: -0.08,
    elbowBend: 0.24,
    extension: 0,
    side: 0,
    reach: 0,
    forearmReach: 0,
    pawPitch: 0,
    pawRoll: 0,
  },
  leftLeg: {
    lift: 0,
    upperAngle: 0.08,
    lowerAngle: 0.03,
    kneeBend: 0.15,
    extension: 0,
    reach: 0,
    lowerReach: 0,
    footFlex: 0,
  },
  rightLeg: {
    lift: 0,
    upperAngle: -0.08,
    lowerAngle: -0.03,
    kneeBend: 0.15,
    extension: 0,
    reach: 0,
    lowerReach: 0,
    footFlex: 0,
  },
  tail: {
    swing: 0,
    curl: 0.3,
  },
};

export function cloneDriverRigState(state: DriverRigState): DriverRigState {
  return {
    headRotation: [...state.headRotation],
    neckRotation: [...state.neckRotation],
    torso: { ...state.torso },
    leftArm: { ...state.leftArm },
    rightArm: { ...state.rightArm },
    leftLeg: { ...state.leftLeg },
    rightLeg: { ...state.rightLeg },
    tail: { ...state.tail },
  };
}

export function driverRigToCatMotion(state: DriverRigState): Required<CatMotionProps> {
  return {
    headRotation: [...state.headRotation],
    neckRotation: [...state.neckRotation],
    bodyLean: state.torso.lean,
    bodyTurn: state.torso.turn,
    spineBend: state.torso.spineBend,
    leftArmRaise: state.leftArm.raise,
    rightArmRaise: state.rightArm.raise,
    leftUpperArmAngle: state.leftArm.upperAngle,
    rightUpperArmAngle: state.rightArm.upperAngle,
    leftForearmAngle: state.leftArm.lowerAngle,
    rightForearmAngle: state.rightArm.lowerAngle,
    leftElbowBend: state.leftArm.elbowBend,
    rightElbowBend: state.rightArm.elbowBend,
    leftArmExtension: state.leftArm.extension,
    rightArmExtension: state.rightArm.extension,
    leftArmSide: state.leftArm.side,
    rightArmSide: state.rightArm.side,
    leftArmReach: state.leftArm.reach,
    rightArmReach: state.rightArm.reach,
    leftForearmReach: state.leftArm.forearmReach,
    rightForearmReach: state.rightArm.forearmReach,
    leftPawPitch: state.leftArm.pawPitch,
    rightPawPitch: state.rightArm.pawPitch,
    leftPawRoll: state.leftArm.pawRoll,
    rightPawRoll: state.rightArm.pawRoll,
    leftLegLift: state.leftLeg.lift,
    rightLegLift: state.rightLeg.lift,
    leftUpperLegAngle: state.leftLeg.upperAngle,
    rightUpperLegAngle: state.rightLeg.upperAngle,
    leftLowerLegAngle: state.leftLeg.lowerAngle,
    rightLowerLegAngle: state.rightLeg.lowerAngle,
    leftKneeBend: state.leftLeg.kneeBend,
    rightKneeBend: state.rightLeg.kneeBend,
    leftLegExtension: state.leftLeg.extension,
    rightLegExtension: state.rightLeg.extension,
    leftLegReach: state.leftLeg.reach,
    rightLegReach: state.rightLeg.reach,
    leftLowerLegReach: state.leftLeg.lowerReach,
    rightLowerLegReach: state.rightLeg.lowerReach,
    leftFootFlex: state.leftLeg.footFlex,
    rightFootFlex: state.rightLeg.footFlex,
    hipShift: state.torso.hipShift,
    squat: state.torso.squat,
    bounce: state.torso.bounce,
    tailSwing: state.tail.swing,
    tailCurl: state.tail.curl,
  };
}
