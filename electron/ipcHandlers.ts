import fs from 'node:fs';
import path from 'node:path';
import { app, dialog, ipcMain, safeStorage, shell } from 'electron';
import { SidecarManager } from './sidecarManager';
import { AppLogger } from './logger';

type SecretStoreMap = Record<string, string>;

function getSecretsPath(dataDir: string): string {
  return path.join(dataDir, 'secrets.enc');
}

function readSecretsMap(dataDir: string): SecretStoreMap {
  const filePath = getSecretsPath(dataDir);
  if (!fs.existsSync(filePath)) return {};
  try {
    const raw = fs.readFileSync(filePath, 'utf8');
    return JSON.parse(raw) as SecretStoreMap;
  } catch {
    return {};
  }
}

function writeSecretsMap(dataDir: string, data: SecretStoreMap): void {
  fs.mkdirSync(dataDir, { recursive: true });
  fs.writeFileSync(getSecretsPath(dataDir), JSON.stringify(data, null, 2), 'utf8');
}

export function registerIpcHandlers(
  dataDir: string,
  sidecarManager: SidecarManager,
  logger: AppLogger,
): void {
  ipcMain.handle('sidecar:get-info', () => sidecarManager.getInfo());

  ipcMain.handle('sidecar:restart', async () => {
    logger.info('User requested sidecar restart');
    await sidecarManager.stop();
    return sidecarManager.start();
  });

  ipcMain.handle('app:get-version', () => app.getVersion());

  ipcMain.handle('app:get-data-dir', () => dataDir);

  ipcMain.handle('app:open-data-folder', async () => {
    fs.mkdirSync(dataDir, { recursive: true });
    await shell.openPath(dataDir);
    return true;
  });

  ipcMain.handle('app:open-path', async (_event, targetPath: string) => {
    if (!targetPath || typeof targetPath !== 'string') return false;
    await shell.openPath(targetPath);
    return true;
  });

  ipcMain.handle('dialog:open-documents', async () => {
    const result = await dialog.showOpenDialog({
      title: 'Select Interview Documents',
      properties: ['openFile', 'multiSelections'],
      filters: [
        { name: 'Supported Documents', extensions: ['pdf', 'docx', 'txt', 'md'] },
        { name: 'PDF Files', extensions: ['pdf'] },
        { name: 'Word Documents', extensions: ['docx'] },
        { name: 'Text / Markdown', extensions: ['txt', 'md'] },
      ],
    });

    if (result.canceled) return [];

    return result.filePaths.map((filePath) => {
      const stat = fs.statSync(filePath);
      return {
        path: filePath,
        name: path.basename(filePath),
        size: stat.size,
        ext: path.extname(filePath).toLowerCase(),
      };
    });
  });

  ipcMain.handle('secrets:set', (_event, key: string, value: string) => {
    if (!key || typeof key !== 'string') {
      throw new Error('Invalid secret key');
    }
    const store = readSecretsMap(dataDir);
    if (!value) {
      delete store[key];
      writeSecretsMap(dataDir, store);
      return { saved: false, encrypted: safeStorage.isEncryptionAvailable() };
    }
    if (safeStorage.isEncryptionAvailable()) {
      store[key] = safeStorage.encryptString(value).toString('base64');
    } else {
      // Fallback only if OS keyring unavailable
      store[key] = Buffer.from(value, 'utf8').toString('base64');
    }
    writeSecretsMap(dataDir, store);
    return { saved: true, encrypted: safeStorage.isEncryptionAvailable() };
  });

  ipcMain.handle('secrets:has', (_event, key: string) => {
    const store = readSecretsMap(dataDir);
    return Boolean(store[key]);
  });

  ipcMain.handle('secrets:get', (_event, key: string) => {
    const store = readSecretsMap(dataDir);
    const encoded = store[key];
    if (!encoded) return null;
    try {
      const buf = Buffer.from(encoded, 'base64');
      if (safeStorage.isEncryptionAvailable()) {
        return safeStorage.decryptString(buf);
      }
      return buf.toString('utf8');
    } catch (err) {
      logger.error('Failed to decrypt secret', { key, error: String(err) });
      return null;
    }
  });
}
