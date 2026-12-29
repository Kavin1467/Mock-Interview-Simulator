import { contextBridge, ipcRenderer } from 'electron';

export interface SidecarInfoPayload {
  state: 'idle' | 'starting' | 'ready' | 'error' | 'stopping' | 'stopped';
  baseUrl: string;
  wsBaseUrl: string;
  port: number;
  token: string;
  pid: number | null;
  error: string | null;
  isPackagedSidecar: boolean;
}

export interface PickedDocument {
  path: string;
  name: string;
  size: number;
  ext: string;
}

const electronAPI = {
  getSidecarInfo: (): Promise<SidecarInfoPayload> => ipcRenderer.invoke('sidecar:get-info'),
  restartSidecar: (): Promise<SidecarInfoPayload> => ipcRenderer.invoke('sidecar:restart'),
  onSidecarStatus: (callback: (info: SidecarInfoPayload) => void): (() => void) => {
    const listener = (_event: Electron.IpcRendererEvent, info: SidecarInfoPayload) => callback(info);
    ipcRenderer.on('sidecar:status', listener);
    return () => ipcRenderer.removeListener('sidecar:status', listener);
  },
  getAppVersion: (): Promise<string> => ipcRenderer.invoke('app:get-version'),
  getDataDir: (): Promise<string> => ipcRenderer.invoke('app:get-data-dir'),
  openDataFolder: (): Promise<boolean> => ipcRenderer.invoke('app:open-data-folder'),
  openPath: (targetPath: string): Promise<boolean> => ipcRenderer.invoke('app:open-path', targetPath),
  openDocumentsDialog: (): Promise<PickedDocument[]> => ipcRenderer.invoke('dialog:open-documents'),
  setSecret: (key: string, value: string): Promise<{ saved: boolean; encrypted: boolean }> =>
    ipcRenderer.invoke('secrets:set', key, value),
  hasSecret: (key: string): Promise<boolean> => ipcRenderer.invoke('secrets:has', key),
  getSecret: (key: string): Promise<string | null> => ipcRenderer.invoke('secrets:get', key),
};

contextBridge.exposeInMainWorld('electronAPI', electronAPI);

export type ElectronAPI = typeof electronAPI;
