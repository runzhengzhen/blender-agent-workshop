import { create } from 'zustand';
import type { PoseServiceStatus } from '../pose/poseService';

export type CatSkin = 'ragdoll' | 'orange' | 'black' | 'cow';
export type CameraStatus = 'idle' | 'starting-camera' | 'active' | 'error' | 'stopped';
export type RecordingStatus = 'idle' | 'pending' | 'recording' | 'finished';

type AppState = {
  selectedCat: CatSkin;
  cameraStatus: CameraStatus;
  poseStatus: PoseServiceStatus;
  recordingStatus: RecordingStatus;
  setSelectedCat: (cat: CatSkin) => void;
  setCameraStatus: (status: CameraStatus) => void;
  setPoseStatus: (status: PoseServiceStatus) => void;
  setRecordingStatus: (status: RecordingStatus) => void;
};

export const useAppStore = create<AppState>((set) => ({
  selectedCat: 'ragdoll',
  cameraStatus: 'idle',
  poseStatus: 'idle',
  recordingStatus: 'idle',
  setSelectedCat: (cat) => set({ selectedCat: cat }),
  setCameraStatus: (cameraStatus) => set({ cameraStatus }),
  setPoseStatus: (poseStatus) => set({ poseStatus }),
  setRecordingStatus: (recordingStatus) => set({ recordingStatus }),
}));
