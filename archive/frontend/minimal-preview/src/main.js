import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { CSS2DObject, CSS2DRenderer } from "three/examples/jsm/renderers/CSS2DRenderer.js";
import "./styles.css";

const sceneHost = document.querySelector("#scene");
const statusHost = document.querySelector("#status");
const mappingHost = document.querySelector("#mapping");
const params = new URLSearchParams(window.location.search);
const view = params.get("view") ?? "front";
const pose = params.get("pose") ?? "rest";
const MODEL_URL = "/models/model53_rigify_human_metarig.glb?v=model53-rigify-ce8e9ad";
const MAPPING_URL = "/models/model53_rigify_human_metarig_map.json";
const BONE_MAP_URL = "/models/model53_bone_map.json";

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(sceneHost.clientWidth, sceneHost.clientHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
sceneHost.appendChild(renderer.domElement);

const labelRenderer = new CSS2DRenderer();
labelRenderer.setSize(sceneHost.clientWidth, sceneHost.clientHeight);
labelRenderer.domElement.className = "labels";
sceneHost.appendChild(labelRenderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color("#f7f8fb");

const camera = new THREE.PerspectiveCamera(35, sceneHost.clientWidth / sceneHost.clientHeight, 0.01, 100);
const controls = new OrbitControls(camera, labelRenderer.domElement);
controls.enableDamping = true;

const hemi = new THREE.HemisphereLight("#ffffff", "#d6dce7", 2.4);
scene.add(hemi);

const key = new THREE.DirectionalLight("#ffffff", 2.2);
key.position.set(-2, -3, 4);
scene.add(key);

const grid = new THREE.GridHelper(1.6, 16, "#c9ced8", "#e5e8ee");
grid.position.y = -0.001;
scene.add(grid);

const colorByBone = (name) => {
  if (["spine", "spine.001", "spine.002", "spine.003"].includes(name)) return "#f5c542";
  if (name.includes("spine.004") || name.includes("ear") || name.includes("Head") || name.includes("Ear")) return "#ff7a45";
  if (name.includes("upper_arm") || name.includes("forearm") || name.includes("hand") || name.includes("UpperArm") || name.includes("LowerArm") || name.includes("Hand")) {
    return name.endsWith(".L") || name.startsWith("Left") ? "#3aa7ff" : "#15c8a8";
  }
  if (name.includes("thigh") || name.includes("shin") || name.includes("foot") || name.includes("UpperLeg") || name.includes("LowerLeg") || name.includes("Foot")) {
    return name.endsWith(".L") || name.startsWith("Left") ? "#9b6cff" : "#f05ca8";
  }
  if (name.includes("tail") || name.includes("Tail")) return "#ff9f1c";
  return "#111827";
};

function blenderToThree(point) {
  return new THREE.Vector3(point[0], point[2], -point[1]);
}

function createLabel(text, color) {
  const el = document.createElement("div");
  el.className = "bone-label";
  el.style.borderColor = color;
  el.textContent = text;
  return new CSS2DObject(el);
}

function addStatusCard(label, value, ok) {
  const card = document.createElement("div");
  card.className = `status-card ${ok ? "ok" : "bad"}`;
  card.innerHTML = `<span>${label}</span><strong>${value}</strong>`;
  statusHost.appendChild(card);
}

function describeEndpoint(endpoint) {
  if (!endpoint) return "";
  if (endpoint.type === "landmark") return `${endpoint.name}(${endpoint.index})`;
  if (endpoint.type === "midpoint") {
    return endpoint.landmarks.map((item) => `${item.name}(${item.index})`).join(" + ");
  }
  return JSON.stringify(endpoint);
}

function renderMapping(mapping) {
  const entries = mapping.retarget_order.map((bone) => [bone, mapping.mediapipe_to_cat_bones[bone]]).filter(([, config]) => config);
  mappingHost.innerHTML = entries
    .map(([bone, config]) => {
      const color = colorByBone(bone);
      return `
        <article class="mapping-row">
          <span class="swatch" style="background:${color}"></span>
          <div>
            <strong>${bone}</strong>
            <p>${describeEndpoint(config.from)} -> ${describeEndpoint(config.to)}</p>
          </div>
        </article>
      `;
    })
    .join("");
}

function addBoneLines(mapping) {
  const layout = mapping.deformation_bone_layout ?? mapping.cat_bone_layout;
  const group = new THREE.Group();
  group.name = "MediaPipe_Cat_Bone_Debug_Lines";

  for (const boneName of mapping.retarget_order) {
    const bone = layout[boneName];
    if (!bone) continue;

    const color = colorByBone(boneName);
    const head = blenderToThree(bone.head);
    const tail = blenderToThree(bone.tail);
    const midpoint = head.clone().lerp(tail, 0.5);
    const direction = tail.clone().sub(head);
    const length = direction.length();

    const material = new THREE.MeshBasicMaterial({
      color,
      depthTest: false,
      transparent: true,
      opacity: 0.96
    });
    const cylinder = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, length, 12), material);
    cylinder.name = `Debug_${boneName}`;
    cylinder.position.copy(midpoint);
    cylinder.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.clone().normalize());
    cylinder.renderOrder = 1000;
    group.add(cylinder);

    const jointMaterial = new THREE.MeshBasicMaterial({
      color,
      depthTest: false,
      transparent: true,
      opacity: 1
    });
    for (const point of [head, tail]) {
      const joint = new THREE.Mesh(new THREE.SphereGeometry(0.012, 16, 8), jointMaterial);
      joint.position.copy(point);
      joint.renderOrder = 1001;
      group.add(joint);
    }

    const labelPosition = head.clone().lerp(tail, 0.62);
    const label = createLabel(boneName, color);
    label.position.copy(labelPosition);
    group.add(label);
  }

  scene.add(group);
  return group;
}

function addMediaPipeDriverPoints(mapping) {
  const layout = mapping.mediapipe_driver_bone_layout ?? {};
  const group = new THREE.Group();
  group.name = "MediaPipe_33_Driver_Points";

  for (const [driverBone, item] of Object.entries(layout)) {
    const point = blenderToThree(item.head);
    const material = new THREE.MeshBasicMaterial({
      color: "#ef4444",
      depthTest: false,
      transparent: true,
      opacity: 0.95
    });
    const marker = new THREE.Mesh(new THREE.SphereGeometry(0.011, 16, 8), material);
    marker.position.copy(point);
    marker.renderOrder = 1100;
    group.add(marker);

    const label = createLabel(`${item.index}`, "#ef4444");
    label.position.copy(point.clone().add(new THREE.Vector3(0.012, 0.012, 0)));
    group.add(label);
  }

  scene.add(group);
  return group;
}

function fitCameraToRig(bboxMin, bboxMax) {
  const corners = [
    [bboxMin[0], bboxMin[1], bboxMin[2]],
    [bboxMin[0], bboxMin[1], bboxMax[2]],
    [bboxMin[0], bboxMax[1], bboxMin[2]],
    [bboxMin[0], bboxMax[1], bboxMax[2]],
    [bboxMax[0], bboxMin[1], bboxMin[2]],
    [bboxMax[0], bboxMin[1], bboxMax[2]],
    [bboxMax[0], bboxMax[1], bboxMin[2]],
    [bboxMax[0], bboxMax[1], bboxMax[2]]
  ].map(blenderToThree);
  const box = new THREE.Box3().setFromPoints(corners);
  const min = box.min;
  const max = box.max;
  const center = min.clone().add(max).multiplyScalar(0.5);
  const size = max.clone().sub(min);
  const distance = Math.max(size.x, size.y, size.z) * 2.2;

  camera.up.set(0, 1, 0);
  if (view === "side") {
    camera.position.set(center.x + distance, center.y + size.y * 0.08, center.z);
  } else if (view === "top") {
    camera.up.set(0, 0, -1);
    camera.position.set(center.x, center.y + distance, center.z);
  } else {
    camera.position.set(center.x, center.y + size.y * 0.08, center.z + distance);
  }

  camera.lookAt(center);
  controls.target.copy(center);
  controls.update();
}

function makeModelInspectable(root) {
  root.traverse((object) => {
    if (!object.isMesh) return;
    object.name = object.name || "Puff_Mesh";
    object.material = new THREE.MeshStandardMaterial({
      color: "#9aa5b5",
      roughness: 0.92,
      metalness: 0,
      transparent: true,
      opacity: 0.46,
      depthWrite: false,
      side: THREE.DoubleSide
    });
    object.renderOrder = 1;
  });
}

function addBoneAlias(index, name, bone) {
  if (!name) return;
  index.set(name, bone);
  index.set(name.replace(/(\D)(\d{3})$/, "$1.$2"), bone);
  index.set(name.replace(/([a-z])([LR])$/, "$1.$2"), bone);
  index.set(name.replace(/_(\d{3})$/, ".$1"), bone);
  index.set(name.replace(/_([LR])$/, ".$1"), bone);
  index.set(name.replace(/\.(\d{3})$/, "_$1"), bone);
  index.set(name.replace(/\.([LR])$/, "_$1"), bone);
  index.set(name.replace(/\./g, ""), bone);
}

function collectBoneIndex(root) {
  const index = new Map();
  root.traverse((object) => {
    if (object.isBone) addBoneAlias(index, object.name, object);
    if (object.isSkinnedMesh && object.skeleton) {
      for (const bone of object.skeleton.bones) {
        addBoneAlias(index, bone.name, bone);
      }
    }
  });
  return index;
}

function radians(rotation) {
  return rotation.map((value) => THREE.MathUtils.degToRad(value));
}

function resolveBone(logicalName, boneMap) {
  return boneMap[logicalName] ?? logicalName;
}

function setBoneRotation(boneIndex, boneMap, logicalName, rotationDegrees) {
  const boneName = resolveBone(logicalName, boneMap);
  const bone = boneIndex.get(boneName);
  if (!bone) return { logicalName, boneName, ok: false };
  const rotation = radians(rotationDegrees);
  bone.rotation.set(rotation[0], rotation[1], rotation[2]);
  return { logicalName, boneName, ok: true };
}

function applyTestPose(root, mapping, simpleBoneMap, boneIndex) {
  const boneMap = simpleBoneMap.bones ?? mapping.frontend_bone_map ?? {};
  const poseRotations = {
    rest: {},
    wave: {
      rightUpperArm: [0, 0, -34],
      rightLowerArm: [0, 0, 42],
      rightHand: [0, 0, 18],
      head: [0, -8, 5]
    },
    "left-paw": {
      leftUpperArm: [0, 0, 34],
      leftLowerArm: [0, 0, -42],
      leftHand: [0, 0, -18],
      head: [0, 8, -5]
    },
    squat: {
      leftUpperLeg: [0, 0, 24],
      leftLowerLeg: [0, 0, -30],
      leftFoot: [0, 0, 12],
      rightUpperLeg: [0, 0, -24],
      rightLowerLeg: [0, 0, 30],
      rightFoot: [0, 0, -12],
      hips: [0, 0, 6]
    },
    tail: {
      "tail.001": [0, 0, 18],
      "tail.002": [0, 0, 26],
      "tail.003": [0, 0, 22],
      "tail.004": [0, 0, 16]
    },
    head: {
      neck: [0, 0, 8],
      head: [0, 12, 12]
    }
  };

  const rotations = poseRotations[pose] ?? poseRotations.rest;
  const results = Object.entries(rotations).map(([logicalName, rotation]) => {
    return setBoneRotation(boneIndex, boneMap, logicalName, rotation);
  });
  root.updateMatrixWorld(true);
  return {
    pose,
    targeted: results.length,
    driven: results.filter((item) => item.ok),
    missing: results.filter((item) => !item.ok)
  };
}

async function main() {
  const [mapping, simpleBoneMap, gltf] = await Promise.all([
    fetch(MAPPING_URL).then((res) => res.json()),
    fetch(BONE_MAP_URL).then((res) => res.json()),
    new GLTFLoader().loadAsync(MODEL_URL)
  ]);

  makeModelInspectable(gltf.scene);
  const boneIndex = collectBoneIndex(gltf.scene);
  const poseResult = applyTestPose(gltf.scene, mapping, simpleBoneMap, boneIndex);
  scene.add(gltf.scene);
  addBoneLines(mapping);
  addMediaPipeDriverPoints(mapping);
  renderMapping(mapping);
  fitCameraToRig(mapping.bbox_min, mapping.bbox_max);

  const boneNames = Object.keys(mapping.deformation_bone_layout ?? mapping.cat_bone_layout);
  const mappedNames = Object.keys(mapping.mediapipe_to_cat_bones);
  const missing = mapping.status?.uses_rigify_human_metarig ? [] : boneNames.filter((name) => !mappedNames.includes(name));
  const modelBones = [];
  const skinnedMeshes = [];
  gltf.scene.traverse((object) => {
    if (object.isBone) modelBones.push(object.name);
    if (object.isSkinnedMesh) skinnedMeshes.push(object.name);
  });

  const requiredFrontendBones = Object.values(simpleBoneMap.bones).flat();
  const foundFrontendBones = requiredFrontendBones.filter((name) => boneIndex.has(name));

  addStatusCard("GLB Loaded", "yes", true);
  const expectedBones = mapping.status?.uses_rigify_human_metarig ? modelBones.length : mapping.total_bone_count;
  addStatusCard("All Bones", `${modelBones.length}/${expectedBones}`, modelBones.length === expectedBones);
  addStatusCard("MP Drivers", `${mapping.mediapipe_driver_bone_count}/16`, mapping.mediapipe_driver_bone_count === 16);
  addStatusCard("Deform Bones", `${mapping.deformation_bone_count}`, mapping.deformation_bone_count > 0);
  addStatusCard("SkinnedMesh", `${skinnedMeshes.length}`, mapping.status?.skinned ? skinnedMeshes.length > 0 : true);
  addStatusCard("Bone Map", `${foundFrontendBones.length}/${requiredFrontendBones.length}`, foundFrontendBones.length === requiredFrontendBones.length);
  addStatusCard("Mapping", `${mappedNames.length}`, mappedNames.length > 0);
  addStatusCard("Missing", `${missing.length}`, missing.length === 0);
  addStatusCard("View", view, true);
  addStatusCard("Pose", `${poseResult.driven.length}/${poseResult.targeted || 0}`, poseResult.missing.length === 0);
  addStatusCard("Mode", poseResult.pose, true);

  document.body.dataset.ready = "true";
  document.body.dataset.poseDriven = String(poseResult.driven.length);
  document.body.dataset.poseTargeted = String(poseResult.targeted);
}

function animate() {
  controls.update();
  renderer.render(scene, camera);
  labelRenderer.render(scene, camera);
  requestAnimationFrame(animate);
}

window.addEventListener("resize", () => {
  renderer.setSize(sceneHost.clientWidth, sceneHost.clientHeight);
  labelRenderer.setSize(sceneHost.clientWidth, sceneHost.clientHeight);
  camera.aspect = sceneHost.clientWidth / sceneHost.clientHeight;
  camera.updateProjectionMatrix();
});

main().catch((error) => {
  console.error(error);
  addStatusCard("Load Error", error.message, false);
});

animate();
