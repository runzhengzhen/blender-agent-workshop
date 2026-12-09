import { Canvas, useFrame } from '@react-three/fiber';
import { useRef } from 'react';
import type { Group } from 'three';
import { MathUtils } from 'three';
import type { CatSkin } from '../state/useAppStore';

export type CatMotionProps = Partial<{
  headRotation: [number, number, number];
  neckRotation: [number, number, number];
  bodyLean: number;
  bodyTurn: number;
  spineBend: number;
  leftArmRaise: number;
  rightArmRaise: number;
  leftUpperArmAngle: number;
  rightUpperArmAngle: number;
  leftForearmAngle: number;
  rightForearmAngle: number;
  leftElbowBend: number;
  rightElbowBend: number;
  leftArmExtension: number;
  rightArmExtension: number;
  leftArmSide: number;
  rightArmSide: number;
  leftArmReach: number;
  rightArmReach: number;
  leftForearmReach: number;
  rightForearmReach: number;
  leftPawPitch: number;
  rightPawPitch: number;
  leftPawRoll: number;
  rightPawRoll: number;
  leftLegLift: number;
  rightLegLift: number;
  leftUpperLegAngle: number;
  rightUpperLegAngle: number;
  leftLowerLegAngle: number;
  rightLowerLegAngle: number;
  leftKneeBend: number;
  rightKneeBend: number;
  leftLegExtension: number;
  rightLegExtension: number;
  leftLegReach: number;
  rightLegReach: number;
  leftLowerLegReach: number;
  rightLowerLegReach: number;
  leftFootFlex: number;
  rightFootFlex: number;
  hipShift: number;
  squat: number;
  bounce: number;
  tailSwing: number;
  tailCurl: number;
}>;

type Palette = {
  fur: string;
  belly: string;
  point: string;
  pointSoft: string;
  innerEar: string;
  eye: string;
  nose: string;
  paw: string;
};

const palettes: Record<CatSkin, Palette> = {
  ragdoll: {
    fur: '#f3ead9',
    belly: '#fff9ec',
    point: '#5b463b',
    pointSoft: '#8a7464',
    innerEar: '#d9a8a2',
    eye: '#86c9ff',
    nose: '#d29a97',
    paw: '#f9f0e2',
  },
  orange: {
    fur: '#df8232',
    belly: '#ffe2b7',
    point: '#b75f23',
    pointSoft: '#f0a34f',
    innerEar: '#f4b093',
    eye: '#8fd8b3',
    nose: '#db8c7b',
    paw: '#ffd3a3',
  },
  black: {
    fur: '#202024',
    belly: '#2d2d32',
    point: '#111115',
    pointSoft: '#393940',
    innerEar: '#815b67',
    eye: '#c4f36d',
    nose: '#6b4a54',
    paw: '#27272c',
  },
  cow: {
    fur: '#f4eee3',
    belly: '#fff8ec',
    point: '#202124',
    pointSoft: '#414248',
    innerEar: '#dfa8a1',
    eye: '#76c7ff',
    nose: '#d2938d',
    paw: '#f8efe1',
  },
};

const defaultMotion: Required<CatMotionProps> = {
  headRotation: [0, 0, 0],
  neckRotation: [0, 0, 0],
  bodyLean: 0,
  bodyTurn: 0,
  spineBend: 0,
  leftArmRaise: 0,
  rightArmRaise: 0,
  leftUpperArmAngle: 0.14,
  rightUpperArmAngle: -0.14,
  leftForearmAngle: 0.08,
  rightForearmAngle: -0.08,
  leftElbowBend: 0.24,
  rightElbowBend: 0.24,
  leftArmExtension: 0,
  rightArmExtension: 0,
  leftArmSide: 0,
  rightArmSide: 0,
  leftArmReach: 0,
  rightArmReach: 0,
  leftForearmReach: 0,
  rightForearmReach: 0,
  leftPawPitch: 0,
  rightPawPitch: 0,
  leftPawRoll: 0,
  rightPawRoll: 0,
  leftLegLift: 0,
  rightLegLift: 0,
  leftUpperLegAngle: 0.08,
  rightUpperLegAngle: -0.08,
  leftLowerLegAngle: 0.03,
  rightLowerLegAngle: -0.03,
  leftKneeBend: 0.15,
  rightKneeBend: 0.15,
  leftLegExtension: 0,
  rightLegExtension: 0,
  leftLegReach: 0,
  rightLegReach: 0,
  leftLowerLegReach: 0,
  rightLowerLegReach: 0,
  leftFootFlex: 0,
  rightFootFlex: 0,
  hipShift: 0,
  squat: 0,
  bounce: 0,
  tailSwing: 0,
  tailCurl: 0.3,
};

function motionWithDefaults(motion?: CatMotionProps): Required<CatMotionProps> {
  return {
    ...defaultMotion,
    ...motion,
    headRotation: motion?.headRotation ?? defaultMotion.headRotation,
    neckRotation: motion?.neckRotation ?? defaultMotion.neckRotation,
  };
}

function LimbSegment({
  color,
  length,
  radius,
  lower = false,
}: {
  color: string;
  length: number;
  radius: number;
  lower?: boolean;
}) {
  return (
    <group position={[0, -length / 2, 0]}>
      <mesh castShadow>
        <cylinderGeometry args={[radius * (lower ? 1.04 : 0.82), radius, length, 18]} />
        <meshStandardMaterial color={color} roughness={0.82} />
      </mesh>
      <mesh castShadow position={[0, -length / 2, 0]}>
        <sphereGeometry args={[lower ? radius * 1.48 : radius * 1.08, 20, 14]} />
        <meshStandardMaterial color={color} roughness={0.86} />
      </mesh>
    </group>
  );
}

function Tail({ color, swing, curl }: { color: string; swing: number; curl: number }) {
  const pieces = [0, 1, 2, 3, 4];

  return (
    <group position={[0, 0.82, -0.38]} rotation={[0.55, swing * 0.72, 0]}>
      {pieces.map((piece) => (
        <mesh
          key={piece}
          castShadow
          position={[-0.08 - piece * 0.08, 0.08 + piece * 0.24, -0.04 - piece * 0.07]}
          rotation={[0.26 + curl * 0.12 + piece * 0.07, swing * (0.22 + piece * 0.06), 0]}
          scale={[0.31 - piece * 0.018, 0.22, 0.3 - piece * 0.014]}
        >
          <sphereGeometry args={[1, 22, 16]} />
          <meshStandardMaterial color={color} roughness={0.9} />
        </mesh>
      ))}
      <mesh castShadow position={[-0.52, 1.22, -0.48]} rotation={[0.66 + curl * 0.18, swing * 0.62, -0.28]} scale={[0.25, 0.31, 0.24]}>
        <sphereGeometry args={[1, 22, 16]} />
        <meshStandardMaterial color={color} roughness={0.9} />
      </mesh>
    </group>
  );
}

function keepArmOutside(angle: number, side: 'left' | 'right') {
  const isLeftInwardDown = side === 'left' && angle > 0.28 && angle < 1.42;
  const isRightInwardDown = side === 'right' && angle < -0.28 && angle > -1.42;

  if (isLeftInwardDown) {
    return 0.28;
  }

  if (isRightInwardDown) {
    return -0.28;
  }

  return angle;
}

function CatModel({ skin, motion }: { skin: CatSkin; motion?: CatMotionProps }) {
  const rootRef = useFrameRoot(motion);
  const palette = palettes[skin];
  const state = motionWithDefaults(motion);

  const squash = 1 - state.squat * 0.11;
  const stretch = 1 + state.bounce * 0.055;
  const leftShoulder = -0.56;
  const rightShoulder = 0.56;
  const leftUpperArmAngle = keepArmOutside(MathUtils.clamp(state.leftUpperArmAngle, -2.85, 2.85), 'left');
  const rightUpperArmAngle = keepArmOutside(MathUtils.clamp(state.rightUpperArmAngle, -2.85, 2.85), 'right');
  const leftForearmAngle = keepArmOutside(MathUtils.clamp(state.leftForearmAngle, -2.85, 2.85), 'left');
  const rightForearmAngle = keepArmOutside(MathUtils.clamp(state.rightForearmAngle, -2.85, 2.85), 'right');
  const leftUpperLegAngle = MathUtils.clamp(state.leftUpperLegAngle, -1.75, 1.95);
  const rightUpperLegAngle = MathUtils.clamp(state.rightUpperLegAngle, -1.95, 1.75);
  const leftLowerLegAngle = MathUtils.clamp(state.leftLowerLegAngle, -1.95, 2.35);
  const rightLowerLegAngle = MathUtils.clamp(state.rightLowerLegAngle, -2.35, 1.95);
  const headLocalRotation: [number, number, number] = [
    state.headRotation[0] - state.neckRotation[0],
    state.headRotation[1] - state.neckRotation[1],
    state.headRotation[2] - state.neckRotation[2],
  ];

  return (
    <group ref={rootRef} position={[state.hipShift * 0.18, -state.squat * 0.18 + state.bounce * 0.12, 0]}>
      <group rotation={[0, 0, state.bodyLean]} scale={[1 + state.squat * 0.05, squash * stretch, 1]}>
        <Tail color={palette.pointSoft} swing={state.tailSwing} curl={state.tailCurl} />

        <mesh castShadow receiveShadow position={[0, 1.03, 0]} scale={[0.62, 0.82, 0.45]}>
          <sphereGeometry args={[1, 36, 28]} />
          <meshStandardMaterial color={palette.fur} roughness={0.88} />
        </mesh>
        <mesh castShadow position={[0, 0.82, 0.05]} scale={[0.5, 0.58, 0.36]}>
          <sphereGeometry args={[1, 32, 22]} />
          <meshStandardMaterial color={palette.belly} roughness={0.92} />
        </mesh>
        <mesh castShadow position={[-0.46, 0.72, -0.02]} rotation={[0, 0, -0.18]} scale={[0.22, 0.36, 0.26]}>
          <sphereGeometry args={[1, 24, 18]} />
          <meshStandardMaterial color={palette.fur} roughness={0.9} />
        </mesh>
        <mesh castShadow position={[0.46, 0.72, -0.02]} rotation={[0, 0, 0.18]} scale={[0.22, 0.36, 0.26]}>
          <sphereGeometry args={[1, 24, 18]} />
          <meshStandardMaterial color={palette.fur} roughness={0.9} />
        </mesh>

        <group position={[0, 1.56, 0]} rotation={[state.spineBend * 0.28, 0, -state.bodyLean * 0.32]}>
          <mesh castShadow scale={[0.54, 0.38, 0.39]}>
            <sphereGeometry args={[1, 32, 24]} />
            <meshStandardMaterial color={palette.fur} roughness={0.86} />
          </mesh>
          <mesh castShadow position={[0, -0.06, 0.12]} scale={[0.5, 0.22, 0.24]}>
            <sphereGeometry args={[1, 28, 18]} />
            <meshStandardMaterial color={palette.belly} roughness={0.94} />
          </mesh>

          <group position={[0, 0.12, 0.02]} rotation={[state.neckRotation[0], state.neckRotation[1], state.neckRotation[2]]}>
            <mesh castShadow position={[0, 0.12, 0.01]} scale={[0.22, 0.3, 0.19]}>
              <sphereGeometry args={[1, 22, 18]} />
              <meshStandardMaterial color={palette.fur} roughness={0.9} />
            </mesh>
            <mesh castShadow position={[0, 0.02, 0.11]} scale={[0.34, 0.18, 0.18]}>
              <sphereGeometry args={[1, 22, 14]} />
              <meshStandardMaterial color={palette.belly} roughness={0.94} />
            </mesh>

            <group position={[0, 0.42, 0.04]} rotation={headLocalRotation}>
              <mesh castShadow position={[0, 0.02, -0.02]} scale={[0.5, 0.38, 0.36]}>
                <sphereGeometry args={[1, 36, 28]} />
                <meshStandardMaterial color={palette.fur} roughness={0.86} />
              </mesh>
              <mesh castShadow position={[0, 0.08, 0.1]} scale={[0.38, 0.28, 0.22]}>
                <sphereGeometry args={[1, 30, 20]} />
                <meshStandardMaterial color={palette.fur} roughness={0.88} />
              </mesh>
              <mesh castShadow position={[-0.28, -0.04, 0.12]} rotation={[0.04, 0.1, -0.22]} scale={[0.23, 0.23, 0.16]}>
                <sphereGeometry args={[1, 22, 16]} />
                <meshStandardMaterial color={palette.fur} roughness={0.93} />
              </mesh>
              <mesh castShadow position={[0.28, -0.04, 0.12]} rotation={[0.04, -0.1, 0.22]} scale={[0.23, 0.23, 0.16]}>
                <sphereGeometry args={[1, 22, 16]} />
                <meshStandardMaterial color={palette.fur} roughness={0.93} />
              </mesh>
              <mesh castShadow position={[0, -0.04, 0.25]} scale={[0.28, 0.17, 0.18]}>
                <sphereGeometry args={[1, 32, 20]} />
                <meshStandardMaterial color={palette.belly} roughness={0.9} />
              </mesh>
              <mesh castShadow position={[0, -0.12, 0.36]} scale={[0.17, 0.09, 0.095]}>
                <sphereGeometry args={[1, 22, 14]} />
                <meshStandardMaterial color={palette.belly} roughness={0.92} />
              </mesh>
              <mesh castShadow position={[-0.22, 0.05, 0.18]} rotation={[0.1, 0.28, -0.18]} scale={[0.2, 0.28, 0.095]}>
                <sphereGeometry args={[1, 24, 16]} />
                <meshStandardMaterial color={palette.point} roughness={0.9} />
              </mesh>
              <mesh castShadow position={[0.22, 0.05, 0.18]} rotation={[0.1, -0.28, 0.18]} scale={[0.2, 0.28, 0.095]}>
                <sphereGeometry args={[1, 24, 16]} />
                <meshStandardMaterial color={palette.pointSoft} roughness={0.9} />
              </mesh>

              <group position={[-0.27, 0.31, -0.03]} rotation={[0.08, 0.08, -0.38]}>
                <mesh castShadow>
                  <coneGeometry args={[0.17, 0.43, 4]} />
                  <meshStandardMaterial color={palette.point} roughness={0.88} />
                </mesh>
                <mesh position={[0, -0.04, 0.02]} scale={[0.58, 0.62, 0.58]}>
                  <coneGeometry args={[0.14, 0.32, 4]} />
                  <meshStandardMaterial color={palette.innerEar} roughness={0.94} />
                </mesh>
              </group>
              <group position={[0.27, 0.31, -0.03]} rotation={[0.08, -0.08, 0.38]}>
                <mesh castShadow>
                  <coneGeometry args={[0.17, 0.43, 4]} />
                  <meshStandardMaterial color={palette.point} roughness={0.88} />
                </mesh>
                <mesh position={[0, -0.04, 0.02]} scale={[0.58, 0.62, 0.58]}>
                  <coneGeometry args={[0.14, 0.32, 4]} />
                  <meshStandardMaterial color={palette.innerEar} roughness={0.94} />
                </mesh>
              </group>

              <mesh position={[-0.16, 0.07, 0.405]} scale={[0.088, 0.105, 0.032]}>
                <sphereGeometry args={[1, 24, 18]} />
                <meshStandardMaterial color="#f3fbff" roughness={0.22} />
              </mesh>
              <mesh position={[0.16, 0.07, 0.405]} scale={[0.088, 0.105, 0.032]}>
                <sphereGeometry args={[1, 24, 18]} />
                <meshStandardMaterial color="#f3fbff" roughness={0.22} />
              </mesh>
              <mesh position={[-0.16, 0.07, 0.432]} scale={[0.057, 0.072, 0.016]}>
                <sphereGeometry args={[1, 24, 18]} />
                <meshStandardMaterial color={palette.eye} emissive={palette.eye} emissiveIntensity={0.18} roughness={0.35} />
              </mesh>
              <mesh position={[0.16, 0.07, 0.432]} scale={[0.057, 0.072, 0.016]}>
                <sphereGeometry args={[1, 24, 18]} />
                <meshStandardMaterial color={palette.eye} emissive={palette.eye} emissiveIntensity={0.18} roughness={0.35} />
              </mesh>
              <mesh position={[-0.16, 0.068, 0.448]} scale={[0.022, 0.038, 0.008]}>
                <sphereGeometry args={[1, 12, 10]} />
                <meshStandardMaterial color="#111116" roughness={0.3} />
              </mesh>
              <mesh position={[0.16, 0.068, 0.448]} scale={[0.022, 0.038, 0.008]}>
                <sphereGeometry args={[1, 12, 10]} />
                <meshStandardMaterial color="#111116" roughness={0.3} />
              </mesh>
              <mesh position={[-0.137, 0.098, 0.456]} scale={[0.011, 0.013, 0.004]}>
                <sphereGeometry args={[1, 8, 6]} />
                <meshStandardMaterial color="#ffffff" roughness={0.1} />
              </mesh>
              <mesh position={[0.183, 0.098, 0.456]} scale={[0.011, 0.013, 0.004]}>
                <sphereGeometry args={[1, 8, 6]} />
                <meshStandardMaterial color="#ffffff" roughness={0.1} />
              </mesh>
              <mesh castShadow position={[0, -0.085, 0.455]} scale={[0.058, 0.036, 0.024]}>
                <sphereGeometry args={[1, 18, 12]} />
                <meshStandardMaterial color={palette.nose} roughness={0.7} />
              </mesh>
              <mesh position={[-0.07, -0.142, 0.425]} rotation={[0, 0, -0.2]} scale={[0.055, 0.01, 0.009]}>
                <sphereGeometry args={[1, 12, 8]} />
                <meshStandardMaterial color="#6a534c" roughness={0.8} />
              </mesh>
              <mesh position={[0.07, -0.142, 0.425]} rotation={[0, 0, 0.2]} scale={[0.055, 0.01, 0.009]}>
                <sphereGeometry args={[1, 12, 8]} />
                <meshStandardMaterial color="#6a534c" roughness={0.8} />
              </mesh>
            </group>
          </group>
        </group>

        <mesh castShadow position={[leftShoulder, 1.3, 0.33]} scale={[0.17, 0.21, 0.15]}>
          <sphereGeometry args={[1, 20, 16]} />
          <meshStandardMaterial color={palette.fur} roughness={0.88} />
        </mesh>
        <group position={[leftShoulder, 1.24, 0.38]} rotation={[-0.08 - state.leftArmSide * 0.18, 0.18 + state.leftArmSide * 0.16, leftUpperArmAngle]}>
          <LimbSegment color={palette.fur} length={0.44} radius={0.12} />
          <group position={[0, -0.44, 0]} rotation={[-state.leftElbowBend * 0.55 - state.leftArmRaise * 0.16, 0, leftForearmAngle - leftUpperArmAngle]}>
            <LimbSegment color={palette.paw} length={0.38} radius={0.11} lower />
          </group>
        </group>

        <mesh castShadow position={[rightShoulder, 1.3, 0.33]} scale={[0.17, 0.21, 0.15]}>
          <sphereGeometry args={[1, 20, 16]} />
          <meshStandardMaterial color={palette.fur} roughness={0.88} />
        </mesh>
        <group position={[rightShoulder, 1.24, 0.38]} rotation={[-0.08 - state.rightArmSide * 0.18, -0.18 + state.rightArmSide * 0.16, rightUpperArmAngle]}>
          <LimbSegment color={palette.fur} length={0.44} radius={0.12} />
          <group position={[0, -0.44, 0]} rotation={[-state.rightElbowBend * 0.55 - state.rightArmRaise * 0.16, 0, rightForearmAngle - rightUpperArmAngle]}>
            <LimbSegment color={palette.paw} length={0.38} radius={0.11} lower />
          </group>
        </group>

        <group position={[-0.29, 0.3, 0.06]} rotation={[0.1 + state.leftLegLift * 0.18 + state.squat * 0.22, 0.02, leftUpperLegAngle]}>
          <LimbSegment color={palette.fur} length={0.38} radius={0.14} />
          <group position={[0, -0.38, 0]} rotation={[state.leftKneeBend * 0.4 + state.squat * 0.2, 0, leftLowerLegAngle - leftUpperLegAngle]}>
            <LimbSegment color={palette.paw} length={0.3} radius={0.13} lower />
          </group>
        </group>

        <group position={[0.29, 0.3, 0.06]} rotation={[0.1 + state.rightLegLift * 0.18 + state.squat * 0.22, -0.02, rightUpperLegAngle]}>
          <LimbSegment color={palette.fur} length={0.38} radius={0.14} />
          <group position={[0, -0.38, 0]} rotation={[state.rightKneeBend * 0.4 + state.squat * 0.2, 0, rightLowerLegAngle - rightUpperLegAngle]}>
            <LimbSegment color={palette.paw} length={0.3} radius={0.13} lower />
          </group>
        </group>
      </group>
    </group>
  );
}

function useFrameRoot(motion?: CatMotionProps) {
  const rootRef = useRef<Group | null>(null);
  const state = motionWithDefaults(motion);

  useFrame(({ clock }) => {
    if (!rootRef.current) {
      return;
    }

    const t = clock.getElapsedTime();
    rootRef.current.rotation.y = Math.sin(t * 0.42) * 0.08 + state.hipShift * 0.16;
    rootRef.current.position.y += Math.sin(t * 2.4) * 0.004;
  });

  return rootRef;
}

function StageLights() {
  return (
    <>
      <ambientLight intensity={0.72} />
      <directionalLight castShadow position={[3.4, 5.2, 4.2]} intensity={2.2} shadow-mapSize-width={1024} shadow-mapSize-height={1024} />
      <pointLight position={[-3.2, 2.2, 2.5]} intensity={0.9} color="#88cfff" />
    </>
  );
}

export function CatStage({ skin, motion }: { skin: CatSkin; motion?: CatMotionProps }) {
  return (
    <Canvas
      className="cat-canvas"
      shadows
      camera={{ position: [0, 1.22, 5.05], fov: 40 }}
      gl={{ antialias: true, alpha: true, preserveDrawingBuffer: true }}
      dpr={[1, 1.8]}
    >
      <color attach="background" args={['#18191b']} />
      <fog attach="fog" args={['#18191b', 5.8, 8.2]} />
      <StageLights />
      <group position={[0, -0.75, 0]} rotation={[0, MathUtils.degToRad(4), 0]} scale={0.82}>
        <CatModel skin={skin} motion={motion} />
      </group>
      <mesh receiveShadow position={[0, -1.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[2.2, 64]} />
        <meshStandardMaterial color="#24211f" roughness={0.95} />
      </mesh>
      <mesh position={[0, -1.075, -0.14]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.12, 1.2, 72]} />
        <meshBasicMaterial color="#7ee0b0" transparent opacity={0.22} />
      </mesh>
    </Canvas>
  );
}
