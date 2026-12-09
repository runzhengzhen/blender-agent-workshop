export type SemanticArmSource = 'leftArm' | 'rightArm';
export type SemanticLegSource = 'leftLeg' | 'rightLeg';
export type Model53RouteMode = 'direct' | 'derived' | 'ik' | 'procedural';

export const model53RigMap = {
  torso: {
    hips: 'spine',
    spine: 'spine.001',
    chest: 'spine.002',
    neck: 'spine.003',
    head: 'spine.004',
  },
  frontPaws: {
    stageLeft: {
      label: '舞台左前爪',
      semanticSource: 'leftArm' as SemanticArmSource,
      shoulder: 'shoulder.L',
      upperArm: 'upper_arm.L',
      forearm: 'forearm.L',
      hand: 'hand.L',
    },
    stageRight: {
      label: '舞台右前爪',
      semanticSource: 'rightArm' as SemanticArmSource,
      shoulder: 'shoulder.R',
      upperArm: 'upper_arm.R',
      forearm: 'forearm.R',
      hand: 'hand.R',
    },
  },
  hindLegs: {
    left: {
      label: '左后腿',
      semanticSource: 'leftLeg' as SemanticLegSource,
      pelvis: 'pelvis.L',
      thigh: 'thigh.L',
      shin: 'shin.L',
      foot: 'foot.L',
    },
    right: {
      label: '右后腿',
      semanticSource: 'rightLeg' as SemanticLegSource,
      pelvis: 'pelvis.R',
      thigh: 'thigh.R',
      shin: 'shin.R',
      foot: 'foot.R',
    },
  },
  tail: ['tail.001', 'tail.002', 'tail.003', 'tail.004'] as const,
};

export const model53NodeCoverage: Array<{
  mode: Model53RouteMode;
  source: string;
  target: string;
}> = [
  {
    mode: 'direct',
    source: '肩中点 / 胯中点',
    target: `${model53RigMap.torso.hips} / ${model53RigMap.torso.spine} / ${model53RigMap.torso.chest}`,
  },
  {
    mode: 'direct',
    source: '肩中点 -> 鼻子',
    target: model53RigMap.torso.neck,
  },
  {
    mode: 'direct',
    source: '耳中点 -> 鼻子',
    target: model53RigMap.torso.head,
  },
  {
    mode: 'derived',
    source: '人体左臂语义',
    target: `${model53RigMap.frontPaws.stageLeft.shoulder} / ${model53RigMap.frontPaws.stageLeft.upperArm} / ${model53RigMap.frontPaws.stageLeft.forearm}`,
  },
  {
    mode: 'direct',
    source: 'Hand Landmarker',
    target: model53RigMap.frontPaws.stageLeft.hand,
  },
  {
    mode: 'derived',
    source: '人体右臂语义',
    target: `${model53RigMap.frontPaws.stageRight.shoulder} / ${model53RigMap.frontPaws.stageRight.upperArm} / ${model53RigMap.frontPaws.stageRight.forearm}`,
  },
  {
    mode: 'direct',
    source: 'Hand Landmarker',
    target: model53RigMap.frontPaws.stageRight.hand,
  },
  {
    mode: 'derived',
    source: '人体左腿语义',
    target: `${model53RigMap.hindLegs.left.pelvis} / ${model53RigMap.hindLegs.left.thigh} / ${model53RigMap.hindLegs.left.shin}`,
  },
  {
    mode: 'direct',
    source: 'LEFT_ANKLE -> LEFT_FOOT_INDEX',
    target: model53RigMap.hindLegs.left.foot,
  },
  {
    mode: 'derived',
    source: '人体右腿语义',
    target: `${model53RigMap.hindLegs.right.pelvis} / ${model53RigMap.hindLegs.right.thigh} / ${model53RigMap.hindLegs.right.shin}`,
  },
  {
    mode: 'direct',
    source: 'RIGHT_ANKLE -> RIGHT_FOOT_INDEX',
    target: model53RigMap.hindLegs.right.foot,
  },
  {
    mode: 'procedural',
    source: '身体重心 / 节奏派生',
    target: model53RigMap.tail.join(' / '),
  },
];

export const model53SemanticRoutes = [
  {
    source: '人体左臂 -> semantic leftArm',
    target: `${model53RigMap.frontPaws.stageLeft.label} -> ${model53RigMap.frontPaws.stageLeft.shoulder} / ${model53RigMap.frontPaws.stageLeft.upperArm} / ${model53RigMap.frontPaws.stageLeft.forearm} / ${model53RigMap.frontPaws.stageLeft.hand}`,
  },
  {
    source: '人体手掌朝向 -> Hand Landmarker',
    target: `只驱动 ${model53RigMap.frontPaws.stageLeft.hand} / ${model53RigMap.frontPaws.stageRight.hand}，不拆 palm / wrist 额外节点`,
  },
  {
    source: '人体右臂 -> semantic rightArm',
    target: `${model53RigMap.frontPaws.stageRight.label} -> ${model53RigMap.frontPaws.stageRight.shoulder} / ${model53RigMap.frontPaws.stageRight.upperArm} / ${model53RigMap.frontPaws.stageRight.forearm} / ${model53RigMap.frontPaws.stageRight.hand}`,
  },
  {
    source: '人体左腿 -> semantic leftLeg',
    target: `${model53RigMap.hindLegs.left.label} -> ${model53RigMap.hindLegs.left.pelvis} / ${model53RigMap.hindLegs.left.thigh} / ${model53RigMap.hindLegs.left.shin} / ${model53RigMap.hindLegs.left.foot}`,
  },
  {
    source: '人体右腿 -> semantic rightLeg',
    target: `${model53RigMap.hindLegs.right.label} -> ${model53RigMap.hindLegs.right.pelvis} / ${model53RigMap.hindLegs.right.thigh} / ${model53RigMap.hindLegs.right.shin} / ${model53RigMap.hindLegs.right.foot}`,
  },
  {
    source: '人体躯干 / 头部',
    target: `${model53RigMap.torso.hips} / ${model53RigMap.torso.spine} / ${model53RigMap.torso.chest} / ${model53RigMap.torso.neck} / ${model53RigMap.torso.head}`,
  },
];
