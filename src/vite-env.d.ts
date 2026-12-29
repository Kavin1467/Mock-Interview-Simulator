/// <reference types="vite/client" />

import type { SidecarInfo } from './types/api';

export interface PickedDocument {
  path: string;
  name: string;
  size: number;
  ext: string;
}

export interface ElectronAPI {
  getSidecarInfo: () => Promise<SidecarInfo>;
  restartSidecar: () => Promise<SidecarInfo>;
  onSidecarStatus: (callback: (info: SidecarInfo) => void) => () => void;
  getAppVersion: () => Promise<string>;
  getDataDir: () => Promise<string>;
  openDataFolder: () => Promise<boolean>;
  openPath: (targetPath: string) => Promise<boolean>;
  openDocumentsDialog: () => Promise<PickedDocument[]>;
  setSecret: (key: string, value: string) => Promise<{ saved: boolean; encrypted: boolean }>;
  hasSecret: (key: string) => Promise<boolean>;
  getSecret: (key: string) => Promise<string | null>;
}

declare global {
  interface Window {
    electronAPI?: ElectronAPI;
  }
}

export {};
