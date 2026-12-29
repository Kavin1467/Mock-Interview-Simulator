import path from 'node:path';
import { app, BrowserWindow, session } from 'electron';
import { AppLogger } from './logger';
import { SidecarManager, SidecarInfo } from './sidecarManager';
import { registerIpcHandlers } from './ipcHandlers';

let mainWindow: BrowserWindow | null = null;
let sidecarManager: SidecarManager | null = null;
let isQuitting = false;

const dataDir = path.join(app.getPath('appData'), 'MockInterviewSimulator');
const logger = new AppLogger(dataDir, 'app.log');

// Single-instance lock so two copies do not fight over camera/SQLite
const gotSingleInstanceLock = app.requestSingleInstanceLock();
if (!gotSingleInstanceLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}

function broadcastSidecarStatus(info: SidecarInfo): void {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('sidecar:status', info);
  }
}

function createMainWindow(): BrowserWindow {
  const win = new BrowserWindow({
    width: 1360,
    height: 860,
    minWidth: 1024,
    minHeight: 680,
    backgroundColor: '#07090f',
    title: 'Interview Simulator',
    icon: path.join(__dirname, '..', 'build', 'icon.ico'),
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  // Allow webcam & microphone permissions strictly inside our local desktop app
  session.defaultSession.setPermissionRequestHandler((_webContents, permission, callback) => {
    const allowed = ['media', 'audioCapture', 'videoCapture'];
    callback(allowed.includes(permission));
  });

  const devServerUrl = process.env.VITE_DEV_SERVER_URL;
  if (devServerUrl) {
    win.loadURL(devServerUrl);
  } else {
    win.loadFile(path.join(__dirname, '..', 'dist', 'index.html'));
  }

  win.once('ready-to-show', () => {
    win.show();
  });

  win.on('closed', () => {
    mainWindow = null;
  });

  return win;
}

app.whenReady().then(async () => {
  logger.info('Starting Interview Simulator desktop shell', { dataDir });

  sidecarManager = new SidecarManager(dataDir, logger, broadcastSidecarStatus);
  registerIpcHandlers(dataDir, sidecarManager, logger);

  mainWindow = createMainWindow();

  // Launch Python AI engine asynchronously so UI splash renders immediately
  void sidecarManager.start();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      mainWindow = createMainWindow();
    }
  });
});

app.on('before-quit', async (event) => {
  if (isQuitting) return;
  event.preventDefault();
  isQuitting = true;
  logger.info('App quitting — shutting down Python sidecar cleanly');
  if (sidecarManager) {
    await sidecarManager.stop();
  }
  app.quit();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
