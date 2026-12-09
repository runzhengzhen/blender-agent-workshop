import { useFrame } from '@react-three/fiber';
import { OrbitControls, useGLTF } from '@react-three/drei';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { useEffect, useMemo, useRef } from 'react';
import { Canvas } from '@react-three/fiber';
import { CCDIKSolver } from 'three-stdlib';
import type { IKS } from 'three-stdlib';
import type { Euler, Group, Material, Mesh, Object3D, SkinnedMesh } from 'three';
import { Bone, DoubleSide, FrontSide, MathUtils, Vector3 } from 'three';
import { model53RigMap } from './model53RigMap';
import type { CatSkin } from '../state/useAppStore';
import type { CatMotionProps } from './ProceduralCat';

const MODEL_URL = '/models/model53_rigify_human_metarig.glb?v=model53-rigify-ce8e9ad';
const LEFT_ARM_RAISE_LIMIT = 0.58;
const RIGHT_ARM_RAISE_LIMIT = 1.18;

type BoneIndex = Map<string, Bone>;

function motionWithDefaults(motion?: CatMotionProps): Required<CatMotionProps> {
  return {
    headRotation: motion?.headRotation ?? [0, 0, 0],
    neckRotation: motion?.neckRotation ?? [0, 0, 0],
    bodyLean: motion?.bodyLean ?? 0,
    bodyTurn: motion?.bodyTurn ?? 0,
    spineBend: motion?.spineBend ?? 0,
    leftArmRaise: motion?.leftArmRaise ?? 0,
    rightArmRaise: motion?.rightArmRaise ?? 0,
    leftUpperArmAngle: motion?.leftUpperArmAngle ?? 0.14,
    rightUpperArmAngle: motion?.rightUpperArmAngle ?? -0.14,
    leftForearmAngle: motion?.leftForearmAngle ?? 0.08,
    rightForearmAngle: motion?.rightForearmAngle ?? -0.08,
    leftElbowBend: motion?.leftElbowBend ?? 0.24,
    rightElbowBend: motion?.rightElbowBend ?? 0.24,
    leftArmExtension: motion?.leftArmExtension ?? 0,
    rightArmExtension: motion?.rightArmExtension ?? 0,
    leftArmSide: motion?.leftArmSide ?? 0,
    rightArmSide: motion?.rightArmSide ?? 0,
    leftArmReach: motion?.leftArmReach ?? 0,
    rightArmReach: motion?.rightArmReach ?? 0,
    leftForearmReach: motion?.leftForearmReach ?? 0,
    rightForearmReach: motion?.rightForearmReach ?? 0,
    leftPawPitch: motion?.leftPawPitch ?? 0,
    rightPawPitch: motion?.rightPawPitch ?? 0,
    leftPawRoll: motion?.leftPawRoll ?? 0,
    rightPawRoll: motion?.rightPawRoll ?? 0,
    leftLegLift: motion?.leftLegLift ?? 0,
    rightLegLift: motion?.rightLegLift ?? 0,
    leftUpperLegAngle: motion?.leftUpperLegAngle ?? 0.08,
    rightUpperLegAngle: motion?.rightUpperLegAngle ?? -0.08,
    leftLowerLegAngle: motion?.leftLowerLegAngle ?? 0.03,
    rightLowerLegAngle: motion?.rightLowerLegAngle ?? -0.03,
    leftKneeBend: motion?.leftKneeBend ?? 0.15,
    rightKneeBend: motion?.rightKneeBend ?? 0.15,
    leftLegExtension: motion?.leftLegExtension ?? 0,
    rightLegExtension: motion?.rightLegExtension ?? 0,
    leftLegReach: motion?.leftLegReach ?? 0,
    rightLegReach: motion?.rightLegReach ?? 0,
    leftLowerLegReach: motion?.leftLowerLegReach ?? 0,
    rightLowerLegReach: motion?.rightLowerLegReach ?? 0,
    leftFootFlex: motion?.leftFootFlex ?? 0,
    rightFootFlex: motion?.rightFootFlex ?? 0,
    hipShift: motion?.hipShift ?? 0,
    squat: motion?.squat ?? 0,
    bounce: motion?.bounce ?? 0,
    tailSwing: motion?.tailSwing ?? 0,
    tailCurl: motion?.tailCurl ?? 0.3,
  };
}

function clampTuple(rotation: [number, number, number], limits: [[number, number], [number, number], [number, number]]) {
  return [
    MathUtils.clamp(rotation[0], limits[0][0], limits[0][1]),
    MathUtils.clamp(rotation[1], limits[1][0], limits[1][1]),
    MathUtils.clamp(rotation[2], limits[2][0], limits[2][1]),
  ] as [number, number, number];
}

function keepArmClear(side: number, raise: number, defaultOutwardSide: number) {
  const outwardBias = raise < 0.22 ? defaultOutwardSide * 0.32 : defaultOutwardSide * 0.2;
  const sideWithClearance = side * (0.28 + raise * 0.38) + outwardBias;
  return MathUtils.clamp(sideWithClearance, -0.42, 0.42);
}

function constrainMotion(state: Required<CatMotionProps>): Required<CatMotionProps> {
  const leftArmRaise = MathUtils.clamp(state.leftArmRaise, 0, LEFT_ARM_RAISE_LIMIT);
  const rightArmRaise = MathUtils.clamp(state.rightArmRaise, 0, RIGHT_ARM_RAISE_LIMIT);
  const squat = MathUtils.clamp(state.squat, 0, 0.68);

  return {
    ...state,
    headRotation: clampTuple(state.headRotation, [
      [-0.42, 0.46],
      [-0.62, 0.62],
      [-0.38, 0.38],
    ]),
    neckRotation: clampTuple(state.neckRotation, [
      [-0.28, 0.32],
      [-0.36, 0.36],
      [-0.28, 0.28],
    ]),
    bodyLean: MathUtils.clamp(state.bodyLean, -0.38, 0.38),
    bodyTurn: MathUtils.clamp(state.bodyTurn, -0.82, 0.82),
    spineBend: MathUtils.clamp(state.spineBend, -0.22, 0.34),
    leftArmRaise,
    rightArmRaise,
    leftElbowBend: MathUtils.clamp(state.leftElbowBend, 0.03, leftArmRaise < 0.2 ? 0.16 : 0.68),
    rightElbowBend: MathUtils.clamp(state.rightElbowBend, 0.03, rightArmRaise < 0.2 ? 0.16 : 0.68),
    leftArmExtension: MathUtils.clamp(state.leftArmExtension, 0, 1),
    rightArmExtension: MathUtils.clamp(state.rightArmExtension, 0, 1),
    leftArmSide: keepArmClear(state.leftArmSide, leftArmRaise, 0.16),
    rightArmSide: keepArmClear(state.rightArmSide, rightArmRaise, -0.16),
    leftArmReach: MathUtils.clamp(state.leftArmReach, -1, 1),
    rightArmReach: MathUtils.clamp(state.rightArmReach, -1, 1),
    leftForearmReach: MathUtils.clamp(state.leftForearmReach, -1, 1),
    rightForearmReach: MathUtils.clamp(state.rightForearmReach, -1, 1),
    leftPawPitch: MathUtils.clamp(state.leftPawPitch, -1, 1),
    rightPawPitch: MathUtils.clamp(state.rightPawPitch, -1, 1),
    leftPawRoll: MathUtils.clamp(state.leftPawRoll, -1, 1),
    rightPawRoll: MathUtils.clamp(state.rightPawRoll, -1, 1),
    leftLegLift: MathUtils.clamp(state.leftLegLift, 0, 0.58),
    rightLegLift: MathUtils.clamp(state.rightLegLift, 0, 0.58),
    leftUpperLegAngle: MathUtils.clamp(state.leftUpperLegAngle, -0.52, 0.52),
    rightUpperLegAngle: MathUtils.clamp(state.rightUpperLegAngle, -0.52, 0.52),
    leftLowerLegAngle: MathUtils.clamp(state.leftLowerLegAngle, -0.44, 0.44),
    rightLowerLegAngle: MathUtils.clamp(state.rightLowerLegAngle, -0.44, 0.44),
    leftKneeBend: MathUtils.clamp(state.leftKneeBend, 0.03, squat > 0.48 ? 0.46 : 0.62),
    rightKneeBend: MathUtils.clamp(state.rightKneeBend, 0.03, squat > 0.48 ? 0.46 : 0.62),
    leftLegExtension: MathUtils.clamp(state.leftLegExtension, 0, 1),
    rightLegExtension: MathUtils.clamp(state.rightLegExtension, 0, 1),
    leftLegReach: MathUtils.clamp(state.leftLegReach, -1, 1),
    rightLegReach: MathUtils.clamp(state.rightLegReach, -1, 1),
    leftLowerLegReach: MathUtils.clamp(state.leftLowerLegReach, -1, 1),
    rightLowerLegReach: MathUtils.clamp(state.rightLowerLegReach, -1, 1),
    leftFootFlex: MathUtils.clamp(state.leftFootFlex, -1, 1),
    rightFootFlex: MathUtils.clamp(state.rightFootFlex, -1, 1),
    hipShift: MathUtils.clamp(state.hipShift, -0.34, 0.34),
    squat,
    bounce: MathUtils.clamp(state.bounce, 0, 0.88),
    tailSwing: MathUtils.clamp(state.tailSwing, -0.58, 0.58),
    tailCurl: MathUtils.clamp(state.tailCurl, 0.16, 0.62),
  };
}

function lerpTuple(current: [number, number, number], target: [number, number, number], alpha: number): [number, number, number] {
  return [
    MathUtils.lerp(current[0], target[0], alpha),
    MathUtils.lerp(current[1], target[1], alpha),
    MathUtils.lerp(current[2], target[2], alpha),
  ];
}

function smoothMotionFrame(current: Required<CatMotionProps>, target: Required<CatMotionProps>, alpha: number): Required<CatMotionProps> {
  return {
    headRotation: lerpTuple(current.headRotation, target.headRotation, alpha),
    neckRotation: lerpTuple(current.neckRotation, target.neckRotation, alpha),
    bodyLean: MathUtils.lerp(current.bodyLean, target.bodyLean, alpha),
    bodyTurn: MathUtils.lerp(current.bodyTurn, target.bodyTurn, alpha),
    spineBend: MathUtils.lerp(current.spineBend, target.spineBend, alpha),
    leftArmRaise: MathUtils.lerp(current.leftArmRaise, target.leftArmRaise, alpha),
    rightArmRaise: MathUtils.lerp(current.rightArmRaise, target.rightArmRaise, alpha),
    leftUpperArmAngle: MathUtils.lerp(current.leftUpperArmAngle, target.leftUpperArmAngle, alpha),
    rightUpperArmAngle: MathUtils.lerp(current.rightUpperArmAngle, target.rightUpperArmAngle, alpha),
    leftForearmAngle: MathUtils.lerp(current.leftForearmAngle, target.leftForearmAngle, alpha),
    rightForearmAngle: MathUtils.lerp(current.rightForearmAngle, target.rightForearmAngle, alpha),
    leftElbowBend: MathUtils.lerp(current.leftElbowBend, target.leftElbowBend, alpha),
    rightElbowBend: MathUtils.lerp(current.rightElbowBend, target.rightElbowBend, alpha),
    leftArmExtension: MathUtils.lerp(current.leftArmExtension, target.leftArmExtension, alpha),
    rightArmExtension: MathUtils.lerp(current.rightArmExtension, target.rightArmExtension, alpha),
    leftArmSide: MathUtils.lerp(current.leftArmSide, target.leftArmSide, alpha),
    rightArmSide: MathUtils.lerp(current.rightArmSide, target.rightArmSide, alpha),
    leftArmReach: MathUtils.lerp(current.leftArmReach, target.leftArmReach, alpha),
    rightArmReach: MathUtils.lerp(current.rightArmReach, target.rightArmReach, alpha),
    leftForearmReach: MathUtils.lerp(current.leftForearmReach, target.leftForearmReach, alpha),
    rightForearmReach: MathUtils.lerp(current.rightForearmReach, target.rightForearmReach, alpha),
    leftPawPitch: MathUtils.lerp(current.leftPawPitch, target.leftPawPitch, alpha),
    rightPawPitch: MathUtils.lerp(current.rightPawPitch, target.rightPawPitch, alpha),
    leftPawRoll: MathUtils.lerp(current.leftPawRoll, target.leftPawRoll, alpha),
    rightPawRoll: MathUtils.lerp(current.rightPawRoll, target.rightPawRoll, alpha),
    leftLegLift: MathUtils.lerp(current.leftLegLift, target.leftLegLift, alpha),
    rightLegLift: MathUtils.lerp(current.rightLegLift, target.rightLegLift, alpha),
    leftUpperLegAngle: MathUtils.lerp(current.leftUpperLegAngle, target.leftUpperLegAngle, alpha),
    rightUpperLegAngle: MathUtils.lerp(current.rightUpperLegAngle, target.rightUpperLegAngle, alpha),
    leftLowerLegAngle: MathUtils.lerp(current.leftLowerLegAngle, target.leftLowerLegAngle, alpha),
    rightLowerLegAngle: MathUtils.lerp(current.rightLowerLegAngle, target.rightLowerLegAngle, alpha),
    leftKneeBend: MathUtils.lerp(current.leftKneeBend, target.leftKneeBend, alpha),
    rightKneeBend: MathUtils.lerp(current.rightKneeBend, target.rightKneeBend, alpha),
    leftLegExtension: MathUtils.lerp(current.leftLegExtension, target.leftLegExtension, alpha),
    rightLegExtension: MathUtils.lerp(current.rightLegExtension, target.rightLegExtension, alpha),
    leftLegReach: MathUtils.lerp(current.leftLegReach, target.leftLegReach, alpha),
    rightLegReach: MathUtils.lerp(current.rightLegReach, target.rightLegReach, alpha),
    leftLowerLegReach: MathUtils.lerp(current.leftLowerLegReach, target.leftLowerLegReach, alpha),
    rightLowerLegReach: MathUtils.lerp(current.rightLowerLegReach, target.rightLowerLegReach, alpha),
    leftFootFlex: MathUtils.lerp(current.leftFootFlex, target.leftFootFlex, alpha),
    rightFootFlex: MathUtils.lerp(current.rightFootFlex, target.rightFootFlex, alpha),
    hipShift: MathUtils.lerp(current.hipShift, target.hipShift, alpha),
    squat: MathUtils.lerp(current.squat, target.squat, alpha),
    bounce: MathUtils.lerp(current.bounce, target.bounce, alpha),
    tailSwing: MathUtils.lerp(current.tailSwing, target.tailSwing, alpha),
    tailCurl: MathUtils.lerp(current.tailCurl, target.tailCurl, alpha),
  };
}

function addBoneAlias(index: BoneIndex, name: string, bone: Bone) {
  for (const alias of boneNameAliases(name)) {
    index.set(alias, bone);
  }
}

function boneNameAliases(name: string) {
  return Array.from(
    new Set([
      name,
      name.replace(/(\D)(\d{3})$/, '$1.$2'),
      name.replace(/([a-z])([LR])$/, '$1.$2'),
      name.replace(/_(\d{3})$/, '.$1'),
      name.replace(/_([LR])$/, '.$1'),
      name.replace(/\.(\d{3})$/, '_$1'),
      name.replace(/\.([LR])$/, '_$1'),
      name.replace(/\./g, ''),
    ]),
  );
}

function isSkinnedMesh(object: Object3D): object is SkinnedMesh {
  return 'isSkinnedMesh' in object && object.isSkinnedMesh === true;
}

function hasMaterial(object: Object3D): object is Object3D & { material: Material | Material[] } {
  return 'isMesh' in object && object.isMesh === true && 'material' in object;
}

function collectBoneIndex(root: Object3D) {
  const index: BoneIndex = new Map();
  root.traverse((object) => {
    if ((object as Bone).isBone) {
      addBoneAlias(index, object.name, object as Bone);
    }
    if (isSkinnedMesh(object) && object.skeleton) {
      for (const bone of object.skeleton.bones) {
        addBoneAlias(index, bone.name, bone);
      }
    }
  });
  return index;
}

function collectRestRotations(index: BoneIndex) {
  const rest = new Map<string, Euler>();
  for (const bone of new Set(index.values())) {
    rest.set(bone.uuid, bone.rotation.clone());
  }
  return rest;
}

type LimbIkChain = {
  anchor: Bone;
  effector: Bone;
  target: Bone;
  totalLength: number;
};

type LimbIkDebugState = {
  blend: number;
  normalizedDistance: number;
};

type Model53IkRig = {
  solver: CCDIKSolver;
  chains: {
    frontStageLeft: LimbIkChain;
    frontStageRight: LimbIkChain;
    hindLeft: LimbIkChain;
    hindRight: LimbIkChain;
  };
};

function findPrimarySkinnedMesh(root: Object3D) {
  let primary: SkinnedMesh | null = null;

  root.traverse((object) => {
    if (isSkinnedMesh(object) && object.skeleton && (!primary || object.skeleton.bones.length > primary.skeleton.bones.length)) {
      primary = object;
    }
  });

  return primary;
}

function requireBone(index: BoneIndex, name: string) {
  const bone = index.get(name);
  if (!bone) {
    throw new Error(`Missing bone: ${name}`);
  }
  return bone;
}

function ensureIkTarget(root: Group, mesh: SkinnedMesh, name: string) {
  const existing = root.getObjectByName(name);
  const target = existing && (existing as Bone).isBone ? (existing as Bone) : new Bone();

  if (target.parent !== root) {
    target.name = name;
    root.add(target);
  }

  if (!mesh.skeleton.bones.includes(target)) {
    mesh.skeleton.bones.push(target);
    mesh.skeleton.boneInverses.push(target.matrixWorld.clone().invert());
  }

  return target;
}

function skeletonIndex(mesh: SkinnedMesh, name: string) {
  for (const alias of boneNameAliases(name)) {
    const index = mesh.skeleton.bones.findIndex((bone) => bone.name === alias);
    if (index !== -1) {
      return index;
    }
  }

  return -1;
}

function requireSkeletonIndex(mesh: SkinnedMesh, name: string) {
  const index = skeletonIndex(mesh, name);
  if (index !== -1) {
    return index;
  }

  const sampleBones = mesh.skeleton.bones
    .slice(0, 16)
    .map((bone) => bone.name)
    .join(', ');

  throw new Error(
    `Missing IK skeleton bone "${name}" on "${mesh.name || 'unnamed skinned mesh'}" (${mesh.skeleton.bones.length} bones). Sample bones: ${sampleBones}`,
  );
}

function sumSegmentLengths(index: BoneIndex, segmentNames: string[]) {
  return segmentNames.reduce((total, name) => total + requireBone(index, name).position.length(), 0);
}

function rotationRange(min: [number, number, number], max: [number, number, number]) {
  return {
    rotationMin: new Vector3(...min),
    rotationMax: new Vector3(...max),
  };
}

function createIkRig(root: Group, boneIndex: BoneIndex): Model53IkRig | null {
  const mesh = findPrimarySkinnedMesh(root);
  if (!mesh) {
    return null;
  }

  try {
    const frontStageLeftTarget = ensureIkTarget(root, mesh, 'ik_target_front_stage_left');
    const frontStageRightTarget = ensureIkTarget(root, mesh, 'ik_target_front_stage_right');
    const hindLeftTarget = ensureIkTarget(root, mesh, 'ik_target_hind_left');
    const hindRightTarget = ensureIkTarget(root, mesh, 'ik_target_hind_right');

    const iks: IKS[] = [
      {
        target: requireSkeletonIndex(mesh, frontStageLeftTarget.name),
        effector: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageLeft.hand),
        iteration: 2,
        minAngle: 0,
        maxAngle: 0.28,
        links: [
          { index: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageLeft.forearm), enabled: true, ...rotationRange([-0.72, -0.42, -0.18], [0.72, 0.42, 1.16]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageLeft.upperArm), enabled: true, ...rotationRange([-0.88, -0.55, -0.92], [0.82, 0.55, 0.92]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageLeft.shoulder), enabled: true, ...rotationRange([-0.28, -0.28, -0.52], [0.28, 0.28, 0.52]) },
        ],
      },
      {
        target: requireSkeletonIndex(mesh, frontStageRightTarget.name),
        effector: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageRight.hand),
        iteration: 2,
        minAngle: 0,
        maxAngle: 0.28,
        links: [
          { index: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageRight.forearm), enabled: true, ...rotationRange([-0.72, -0.42, -1.16], [0.72, 0.42, 0.18]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageRight.upperArm), enabled: true, ...rotationRange([-0.82, -0.55, -0.92], [0.88, 0.55, 1.72]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.frontPaws.stageRight.shoulder), enabled: true, ...rotationRange([-0.28, -0.28, -0.52], [0.28, 0.28, 0.52]) },
        ],
      },
      {
        target: requireSkeletonIndex(mesh, hindLeftTarget.name),
        effector: requireSkeletonIndex(mesh, model53RigMap.hindLegs.left.foot),
        iteration: 2,
        minAngle: 0,
        maxAngle: 0.24,
        links: [
          { index: requireSkeletonIndex(mesh, model53RigMap.hindLegs.left.shin), enabled: true, ...rotationRange([-0.38, -0.25, -0.65], [0.38, 0.25, 0.36]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.hindLegs.left.thigh), enabled: true, ...rotationRange([-0.5, -0.28, -0.78], [0.5, 0.28, 0.52]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.hindLegs.left.pelvis), enabled: true, ...rotationRange([-0.2, -0.22, -0.45], [0.2, 0.22, 0.45]) },
        ],
      },
      {
        target: requireSkeletonIndex(mesh, hindRightTarget.name),
        effector: requireSkeletonIndex(mesh, model53RigMap.hindLegs.right.foot),
        iteration: 2,
        minAngle: 0,
        maxAngle: 0.24,
        links: [
          { index: requireSkeletonIndex(mesh, model53RigMap.hindLegs.right.shin), enabled: true, ...rotationRange([-0.38, -0.25, -0.36], [0.38, 0.25, 0.65]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.hindLegs.right.thigh), enabled: true, ...rotationRange([-0.5, -0.28, -0.52], [0.5, 0.28, 0.78]) },
          { index: requireSkeletonIndex(mesh, model53RigMap.hindLegs.right.pelvis), enabled: true, ...rotationRange([-0.2, -0.22, -0.45], [0.2, 0.22, 0.45]) },
        ],
      },
    ];

    return {
      solver: new CCDIKSolver(mesh, iks),
      chains: {
        frontStageLeft: {
          anchor: requireBone(boneIndex, model53RigMap.frontPaws.stageLeft.shoulder),
          effector: requireBone(boneIndex, model53RigMap.frontPaws.stageLeft.hand),
          target: frontStageLeftTarget,
          totalLength: sumSegmentLengths(boneIndex, [
            model53RigMap.frontPaws.stageLeft.upperArm,
            model53RigMap.frontPaws.stageLeft.forearm,
            model53RigMap.frontPaws.stageLeft.hand,
          ]),
        },
        frontStageRight: {
          anchor: requireBone(boneIndex, model53RigMap.frontPaws.stageRight.shoulder),
          effector: requireBone(boneIndex, model53RigMap.frontPaws.stageRight.hand),
          target: frontStageRightTarget,
          totalLength: sumSegmentLengths(boneIndex, [
            model53RigMap.frontPaws.stageRight.upperArm,
            model53RigMap.frontPaws.stageRight.forearm,
            model53RigMap.frontPaws.stageRight.hand,
          ]),
        },
        hindLeft: {
          anchor: requireBone(boneIndex, model53RigMap.hindLegs.left.pelvis),
          effector: requireBone(boneIndex, model53RigMap.hindLegs.left.foot),
          target: hindLeftTarget,
          totalLength: sumSegmentLengths(boneIndex, [
            model53RigMap.hindLegs.left.thigh,
            model53RigMap.hindLegs.left.shin,
            model53RigMap.hindLegs.left.foot,
          ]),
        },
        hindRight: {
          anchor: requireBone(boneIndex, model53RigMap.hindLegs.right.pelvis),
          effector: requireBone(boneIndex, model53RigMap.hindLegs.right.foot),
          target: hindRightTarget,
          totalLength: sumSegmentLengths(boneIndex, [
            model53RigMap.hindLegs.right.thigh,
            model53RigMap.hindLegs.right.shin,
            model53RigMap.hindLegs.right.foot,
          ]),
        },
      },
    };
  } catch (error) {
    console.warn('Failed to create IK rig for Model53.', error);
    return null;
  }
}

function updateIkTarget(root: Group, chain: LimbIkChain, normalizedDistance: number, blend: number) {
  const anchorWorld = new Vector3().setFromMatrixPosition(chain.anchor.matrixWorld);
  const effectorWorld = new Vector3().setFromMatrixPosition(chain.effector.matrixWorld);
  const currentVector = effectorWorld.clone().sub(anchorWorld);

  if (currentVector.lengthSq() < 1e-8) {
    return { normalizedDistance: 0, blend: 0 };
  }

  const clampedBlend = MathUtils.clamp(blend, 0, 1);
  const clampedDistance = MathUtils.clamp(normalizedDistance, 0.34, 0.98);
  const worldScale = chain.anchor.getWorldScale(new Vector3());
  const averageScale = (Math.abs(worldScale.x) + Math.abs(worldScale.y) + Math.abs(worldScale.z)) / 3;
  const scaledLength = chain.totalLength * Math.max(averageScale, 0.0001);
  const desiredDistance = MathUtils.clamp(scaledLength * clampedDistance, scaledLength * 0.34, scaledLength * 0.98);
  const desiredTargetWorld = anchorWorld.clone().add(currentVector.normalize().multiplyScalar(desiredDistance));
  const blendedTargetWorld = effectorWorld.lerp(desiredTargetWorld, clampedBlend);
  const targetParent = chain.target.parent ?? root;
  chain.target.position.copy(targetParent.worldToLocal(blendedTargetWorld));
  return {
    normalizedDistance: clampedDistance,
    blend: clampedBlend,
  };
}

function armIkDistance(extension: number, raise: number, forearmReach: number) {
  return MathUtils.clamp(0.58 + extension * 0.3 + raise * 0.08 + Math.abs(forearmReach) * 0.05, 0.46, 0.98);
}

function armIkBlend(raise: number, reach: number, extension: number) {
  return MathUtils.clamp(0.28 + raise * 0.3 + Math.abs(reach) * 0.14 + extension * 0.12, 0.28, 0.88);
}

function legIkDistance(extension: number, lift: number, squat: number) {
  return MathUtils.clamp(0.72 + extension * 0.18 + lift * 0.06 - squat * 0.18, 0.42, 0.98);
}

function legIkBlend(lift: number, squat: number, extension: number) {
  return MathUtils.clamp(0.38 + squat * 0.24 + lift * 0.18 + extension * 0.08, 0.34, 0.9);
}

function applyRotation(index: BoneIndex, rest: Map<string, Euler>, name: string, rotation: [number, number, number]) {
  const bone = index.get(name);
  const base = bone ? rest.get(bone.uuid) : undefined;
  if (!bone || !base) {
    return;
  }
  bone.rotation.set(base.x + rotation[0], base.y + rotation[1], base.z + rotation[2]);
}

function armLiftZ(raise: number, side: number, restDrop = 0) {
  return MathUtils.clamp(0.14 + restDrop - raise * 1.68 + side * 0.05, -1.72, 1.42);
}

function elbowFold(bend: number, raise: number) {
  const maxFold = raise < 0.2 ? 0.12 : 0.58;
  return MathUtils.clamp(0.02 + bend * 0.34 + raise * 0.1, -0.02, maxFold);
}

function centeredAngle(angle: number, rest: number) {
  return MathUtils.clamp(angle - rest, -1.25, 1.25);
}

function relativeBend(upperAngle: number, lowerAngle: number) {
  return MathUtils.clamp(lowerAngle - upperAngle, -0.72, 0.72);
}

function legSwing(lift: number, angle: number, squat: number, sideSign: 1 | -1) {
  return MathUtils.clamp(sideSign * angle * 0.2 + lift * 0.26 + squat * 0.1, -0.42, 0.46);
}

function armReachX(reach: number, raise: number, sign: 1 | -1) {
  return MathUtils.clamp(sign * reach * 0.22 + raise * 0.04, -0.3, 0.3);
}

function forearmReachX(reach: number, sign: 1 | -1) {
  return MathUtils.clamp(sign * reach * 0.16, -0.22, 0.22);
}

function legReachX(reach: number, sign: 1 | -1) {
  return MathUtils.clamp(sign * reach * 0.12, -0.18, 0.18);
}

function getDemoMotion(t = 0): CatMotionProps | undefined {
  const demo = new URLSearchParams(window.location.search).get('demo');
  if (demo === 'sweep-dance') {
    const beat = t * 2.4;
    const leftSweep = Math.max(0, Math.sin(beat));
    const rightSweep = Math.max(0, Math.sin(beat + Math.PI));
    const turn = Math.sin(beat * 0.5);
    const hop = Math.max(0, Math.sin(beat * 2));
    return {
      bounce: 0.42 + hop * 0.42,
      bodyTurn: turn * 0.62,
      bodyLean: Math.sin(beat + 0.8) * 0.16,
      hipShift: Math.sin(beat) * 0.22,
      spineBend: -0.06 + hop * 0.08,
      leftArmRaise: Math.min(LEFT_ARM_RAISE_LIMIT, 0.22 + rightSweep * 0.36),
      rightArmRaise: 0.36 + leftSweep * 0.68,
      leftArmSide: -0.28 + Math.sin(beat + 0.4) * 0.18,
      rightArmSide: 0.28 + Math.sin(beat + Math.PI + 0.4) * 0.18,
      leftElbowBend: 0.28 + rightSweep * 0.36,
      rightElbowBend: 0.28 + leftSweep * 0.36,
      leftLegLift: leftSweep * 0.54,
      rightLegLift: rightSweep * 0.54,
      leftUpperLegAngle: -0.18 + leftSweep * 0.82 - rightSweep * 0.22,
      rightUpperLegAngle: 0.18 - rightSweep * 0.82 + leftSweep * 0.22,
      leftLowerLegAngle: -0.12 - leftSweep * 0.44,
      rightLowerLegAngle: 0.12 + rightSweep * 0.44,
      leftKneeBend: 0.22 + leftSweep * 0.44,
      rightKneeBend: 0.22 + rightSweep * 0.44,
      leftLegExtension: leftSweep * 0.9,
      rightLegExtension: rightSweep * 0.9,
      squat: 0.16 + (1 - hop) * 0.22,
      headRotation: [0.03 + hop * 0.08, turn * 0.38, -turn * 0.18],
      neckRotation: [0.02 + hop * 0.04, turn * 0.2, -turn * 0.1],
      tailSwing: Math.sin(beat + 0.5) * 0.52,
      tailCurl: 0.38 + hop * 0.18,
    };
  }
  if (demo === 'right-arm') {
    return {
      rightArmRaise: RIGHT_ARM_RAISE_LIMIT,
      rightArmSide: 0.35,
      rightElbowBend: 0.68,
      headRotation: [0.02, -0.12, 0.04],
      neckRotation: [0.01, -0.06, 0.02],
    };
  }
  if (demo === 'right-arm-down') {
    return {
      rightArmRaise: 0,
      rightArmSide: 0,
      rightElbowBend: 0.12,
    };
  }
  if (demo === 'left-arm') {
    return {
      leftArmRaise: LEFT_ARM_RAISE_LIMIT,
      leftArmSide: -0.18,
      leftElbowBend: 0.46,
      headRotation: [0.02, 0.12, -0.04],
      neckRotation: [0.01, 0.06, -0.02],
    };
  }
  if (demo === 'left-arm-down') {
    return {
      leftArmRaise: 0,
      leftArmSide: 0,
      leftElbowBend: 0.12,
    };
  }
  if (demo === 'neck') {
    return {
      headRotation: [0.18, 0.62, 0.18],
      neckRotation: [0.12, 0.34, 0.12],
      bodyLean: 0.12,
    };
  }
  if (demo === 'jump-turn') {
    return {
      bounce: 1,
      bodyTurn: 0.85,
      hipShift: 0.18,
      spineBend: -0.12,
      headRotation: [-0.08, 0.42, 0.12],
      neckRotation: [-0.04, 0.2, 0.08],
      leftArmRaise: Math.min(LEFT_ARM_RAISE_LIMIT, 0.62),
      rightArmRaise: 0.72,
      leftElbowBend: 0.35,
      rightElbowBend: 0.35,
      tailSwing: 0.5,
      tailCurl: 0.62,
    };
  }
  if (demo === 'squat') {
    return {
      squat: 0.8,
      leftLegLift: 0.45,
      rightLegLift: 0.2,
      leftKneeBend: 0.85,
      rightKneeBend: 0.7,
      leftUpperLegAngle: 0.5,
      rightUpperLegAngle: -0.35,
      leftLowerLegAngle: -0.45,
      rightLowerLegAngle: 0.35,
      tailSwing: 0.45,
      tailCurl: 0.78,
    };
  }
  return undefined;
}

function RealModel({ motion, showIkDebug = false }: { motion?: CatMotionProps; showIkDebug?: boolean }) {
  const gltf = useGLTF(MODEL_URL) as unknown as { scene: Group };
  const root = useMemo(() => clone(gltf.scene) as Group, [gltf.scene]);
  const modelRef = useRef<Group | null>(null);
  const displayedMotionRef = useRef<Required<CatMotionProps> | null>(null);
  const ikDebugMeshesRef = useRef<Record<string, Mesh | null>>({
    frontStageLeft: null,
    frontStageRight: null,
    hindLeft: null,
    hindRight: null,
  });
  const ikDebugStateRef = useRef<Record<string, LimbIkDebugState>>({
    frontStageLeft: { normalizedDistance: 0, blend: 0 },
    frontStageRight: { normalizedDistance: 0, blend: 0 },
    hindLeft: { normalizedDistance: 0, blend: 0 },
    hindRight: { normalizedDistance: 0, blend: 0 },
  });
  const boneIndex = useMemo(() => collectBoneIndex(root), [root]);
  const restRotations = useMemo(() => collectRestRotations(boneIndex), [boneIndex]);
  const ikRig = useMemo(() => createIkRig(root, boneIndex), [boneIndex, root]);

  useEffect(() => {
    root.traverse((object) => {
      if (hasMaterial(object)) {
        object.castShadow = true;
        object.receiveShadow = true;
        const material = object.material;
        const materials = Array.isArray(material) ? material : [material];
        for (const currentMaterial of materials) {
          currentMaterial.side = currentMaterial.name.includes('Stitch_Fur') ? DoubleSide : FrontSide;
          currentMaterial.transparent = false;
          currentMaterial.alphaTest = 0.72;
          currentMaterial.depthTest = true;
          currentMaterial.depthWrite = true;
          currentMaterial.needsUpdate = true;
        }
      }
    });
  }, [root]);

  useFrame(({ clock, camera }, delta) => {
    const t = clock.getElapsedTime();
    const targetState = constrainMotion(motionWithDefaults(getDemoMotion(t) ?? motion));
    const previousState = displayedMotionRef.current ?? targetState;
    const alpha = MathUtils.clamp(delta * 14, 0.14, 0.36);
    const state = smoothMotionFrame(previousState, targetState, alpha);
    displayedMotionRef.current = state;
    const rootGroup = modelRef.current;
    if (rootGroup) {
      rootGroup.position.x = state.hipShift * 0.22;
      rootGroup.position.y = -1.12 - state.squat * 0.16 + state.bounce * 0.42 + Math.sin(t * 2.4) * 0.01;
      rootGroup.rotation.y = state.bodyTurn * 1.05 + Math.sin(t * 0.42) * 0.04 + state.bodyLean * 0.26 + state.hipShift * 0.14;
    }

    applyRotation(boneIndex, restRotations, model53RigMap.torso.hips, [
      state.spineBend * 0.04 + state.squat * 0.02,
      state.bodyTurn * 0.04,
      state.bodyLean * 0.12,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.torso.spine, [
      state.spineBend * 0.08 + state.squat * 0.04,
      state.bodyTurn * 0.05,
      state.bodyLean * 0.16,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.torso.chest, [
      state.spineBend * 0.12,
      state.bodyTurn * 0.08,
      state.bodyLean * 0.2,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.torso.neck, [
      state.neckRotation[0] * 0.82,
      state.neckRotation[1] * 0.72,
      state.neckRotation[2] * 1.2 + state.headRotation[1] * 0.3,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.torso.head, [
      state.headRotation[0] * 0.9,
      state.headRotation[1] * 1.15,
      state.headRotation[2] * 1.25,
    ]);

    // Front-paw routing now follows the user's live left/right expectation directly.
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageLeft.shoulder, [
      armReachX(state.leftArmReach, state.leftArmRaise, 1) * 0.38,
      state.leftArmSide * 0.2,
      -state.leftArmRaise * 0.18 + state.leftArmReach * 0.06 + state.leftArmSide * 0.04,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageLeft.upperArm, [
      armReachX(state.leftArmReach, state.leftArmRaise, 1) * 1.12 - state.leftArmSide * 0.24,
      state.leftArmSide * 0.22 + state.leftArmReach * 0.08,
      armLiftZ(state.leftArmRaise, state.leftArmSide, 0.04) - centeredAngle(state.leftUpperArmAngle, 0.14) * 0.08,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageLeft.forearm, [
      forearmReachX(state.leftForearmReach, 1) * 1.2,
      state.leftForearmReach * 0.1,
      elbowFold(state.leftElbowBend, state.leftArmRaise) * 0.82 + relativeBend(state.leftUpperArmAngle, state.leftForearmAngle) * 0.08,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageLeft.hand, [
      state.leftForearmReach * 0.14 + state.leftPawPitch * 0.28,
      state.leftPawRoll * 0.28,
      state.leftArmRaise * 0.08 + state.leftArmReach * 0.05 + state.leftPawRoll * 0.12,
    ]);

    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageRight.shoulder, [
      armReachX(state.rightArmReach, state.rightArmRaise, -1) * 0.38,
      state.rightArmSide * 0.2,
      state.rightArmRaise * 0.18 - state.rightArmReach * 0.06 - state.rightArmSide * 0.04,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageRight.upperArm, [
      armReachX(state.rightArmReach, state.rightArmRaise, -1) * 1.12 + state.rightArmSide * 0.24,
      state.rightArmSide * 0.22 - state.rightArmReach * 0.08,
      armLiftZ(state.rightArmRaise, -state.rightArmSide, 0.04) + centeredAngle(state.rightUpperArmAngle, -0.14) * 0.08,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageRight.forearm, [
      forearmReachX(state.rightForearmReach, -1) * 1.2,
      -state.rightForearmReach * 0.1,
      -elbowFold(state.rightElbowBend, state.rightArmRaise) * 0.82 - relativeBend(state.rightUpperArmAngle, state.rightForearmAngle) * 0.08,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.frontPaws.stageRight.hand, [
      -state.rightForearmReach * 0.14 + state.rightPawPitch * 0.28,
      state.rightPawRoll * 0.28,
      -state.rightArmRaise * 0.08 - state.rightArmReach * 0.05 - state.rightPawRoll * 0.12,
    ]);

    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.left.pelvis, [
      legReachX(state.leftLegReach, 1) * 0.3,
      state.hipShift * 0.08,
      state.leftLegLift * 0.14 - state.squat * 0.06,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.left.thigh, [
      legReachX(state.leftLegReach, 1),
      0,
      legSwing(state.leftLegLift, state.leftUpperLegAngle, state.squat, 1) * 1.18,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.left.shin, [
      legReachX(state.leftLowerLegReach, 1),
      0,
      MathUtils.clamp(state.leftKneeBend * -0.28 + relativeBend(state.leftUpperLegAngle, state.leftLowerLegAngle) * 0.08, -0.42, 0.24),
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.left.foot, [
      state.leftLowerLegReach * 0.14,
      0,
      state.leftLegLift * 0.34 - state.squat * 0.16 + state.leftFootFlex * 0.28,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.right.pelvis, [
      legReachX(state.rightLegReach, -1) * 0.3,
      -state.hipShift * 0.08,
      -state.rightLegLift * 0.14 + state.squat * 0.06,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.right.thigh, [
      legReachX(state.rightLegReach, -1),
      0,
      legSwing(state.rightLegLift, state.rightUpperLegAngle, state.squat, -1) * 1.18,
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.right.shin, [
      legReachX(state.rightLowerLegReach, -1),
      0,
      MathUtils.clamp(state.rightKneeBend * 0.28 - relativeBend(state.rightUpperLegAngle, state.rightLowerLegAngle) * 0.08, -0.24, 0.42),
    ]);
    applyRotation(boneIndex, restRotations, model53RigMap.hindLegs.right.foot, [
      -state.rightLowerLegReach * 0.14,
      0,
      -state.rightLegLift * 0.34 + state.squat * 0.16 - state.rightFootFlex * 0.28,
    ]);

    applyRotation(boneIndex, restRotations, model53RigMap.tail[0], [0, 0, state.tailSwing * 0.22]);
    applyRotation(boneIndex, restRotations, model53RigMap.tail[1], [0, 0, state.tailSwing * 0.34 + state.tailCurl * 0.08]);
    applyRotation(boneIndex, restRotations, model53RigMap.tail[2], [0, 0, state.tailSwing * 0.42 + state.tailCurl * 0.1]);
    applyRotation(boneIndex, restRotations, model53RigMap.tail[3], [0, 0, state.tailSwing * 0.5 + state.tailCurl * 0.12]);

    if (ikRig && rootGroup) {
      rootGroup.updateMatrixWorld(true);

      ikDebugStateRef.current.frontStageLeft = updateIkTarget(
        rootGroup,
        ikRig.chains.frontStageLeft,
        armIkDistance(state.leftArmExtension, state.leftArmRaise, state.leftForearmReach),
        armIkBlend(state.leftArmRaise, state.leftArmReach, state.leftArmExtension),
      );
      ikDebugStateRef.current.frontStageRight = updateIkTarget(
        rootGroup,
        ikRig.chains.frontStageRight,
        armIkDistance(state.rightArmExtension, state.rightArmRaise, state.rightForearmReach),
        armIkBlend(state.rightArmRaise, state.rightArmReach, state.rightArmExtension),
      );
      ikDebugStateRef.current.hindLeft = updateIkTarget(
        rootGroup,
        ikRig.chains.hindLeft,
        legIkDistance(state.leftLegExtension, state.leftLegLift, state.squat),
        legIkBlend(state.leftLegLift, state.squat, state.leftLegExtension),
      );
      ikDebugStateRef.current.hindRight = updateIkTarget(
        rootGroup,
        ikRig.chains.hindRight,
        legIkDistance(state.rightLegExtension, state.rightLegLift, state.squat),
        legIkBlend(state.rightLegLift, state.squat, state.rightLegExtension),
      );

      rootGroup.updateMatrixWorld(true);
      ikRig.solver.update();

      for (const [key, mesh] of Object.entries(ikDebugMeshesRef.current)) {
        if (!mesh) {
          continue;
        }
        const chain = ikRig.chains[key as keyof typeof ikRig.chains];
        mesh.visible = showIkDebug;
        mesh.position.copy(chain.target.position);
        const intensity = ikDebugStateRef.current[key].blend;
        mesh.scale.setScalar(0.65 + intensity * 0.8);
      }
    }

  });

  return (
    <group ref={modelRef}>
      <primitive object={root} scale={2.75} />
      <mesh ref={(mesh) => void (ikDebugMeshesRef.current.frontStageLeft = mesh)} visible={showIkDebug}>
        <sphereGeometry args={[0.04, 18, 18]} />
        <meshBasicMaterial color="#7ee0b0" />
      </mesh>
      <mesh ref={(mesh) => void (ikDebugMeshesRef.current.frontStageRight = mesh)} visible={showIkDebug}>
        <sphereGeometry args={[0.04, 18, 18]} />
        <meshBasicMaterial color="#70c4ff" />
      </mesh>
      <mesh ref={(mesh) => void (ikDebugMeshesRef.current.hindLeft = mesh)} visible={showIkDebug}>
        <sphereGeometry args={[0.04, 18, 18]} />
        <meshBasicMaterial color="#ffda6b" />
      </mesh>
      <mesh ref={(mesh) => void (ikDebugMeshesRef.current.hindRight = mesh)} visible={showIkDebug}>
        <sphereGeometry args={[0.04, 18, 18]} />
        <meshBasicMaterial color="#ff9a90" />
      </mesh>
    </group>
  );
}

function StageLights() {
  return (
    <>
      <ambientLight intensity={0.82} />
      <directionalLight castShadow position={[3.4, 5.2, 4.2]} intensity={2.35} shadow-mapSize-width={1024} shadow-mapSize-height={1024} />
      <pointLight position={[-3.2, 2.2, 2.5]} intensity={0.9} color="#88cfff" />
    </>
  );
}

export function CatStage({ motion, showIkDebug = false }: { skin: CatSkin; motion?: CatMotionProps; showIkDebug?: boolean }) {
  return (
    <Canvas
      className="cat-canvas"
      shadows
      camera={{ position: [0, 1.0, 5.05], fov: 40 }}
      gl={{ antialias: true, alpha: true, preserveDrawingBuffer: true }}
      dpr={[1, 1.8]}
    >
      <color attach="background" args={['#18191b']} />
      <fog attach="fog" args={['#18191b', 5.8, 8.2]} />
      <StageLights />
      <RealModel motion={motion} showIkDebug={showIkDebug} />
      <OrbitControls enablePan={false} enableDamping target={[0, 0.28, 0]} />
      <mesh receiveShadow position={[0, -1.18, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[2.2, 64]} />
        <meshStandardMaterial color="#24211f" roughness={0.95} />
      </mesh>
      <mesh position={[0, -1.175, -0.14]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.12, 1.2, 72]} />
        <meshBasicMaterial color="#7ee0b0" transparent opacity={0.22} />
      </mesh>
    </Canvas>
  );
}

useGLTF.preload(MODEL_URL);
