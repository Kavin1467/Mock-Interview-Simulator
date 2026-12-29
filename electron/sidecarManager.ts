import { spawn, ChildProcess, execFile } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import { app } from 'electron';
import { AppLogger } from './logger';

export type SidecarState = 'idle' | 'starting' | 'ready' | 'error' | 'stopping' | 'stopped';

export interface SidecarInfo {
  state: SidecarState;
  baseUrl: string;
  wsBaseUrl: string;
  port: number;
  token: string;
  pid: number | null;
  error: string | null;
  isPackagedSidecar: boolean;
}

export class SidecarManager {
  private proc: ChildProcess | null = null;
  private state: SidecarState = 'idle';
  private port = 0;
  private token = '';
  private lastError: string | null = null;
  private isPackagedSidecar = false;
  private intentionalStop = false;
  private readonly logger: AppLogger;
  private readonly dataDir: string;
  private readonly onStatusChange: (info: SidecarInfo) => void;

  constructor(
    dataDir: string,
    logger: AppLogger,
    onStatusChange: (info: SidecarInfo) => void,
  ) {
    this.dataDir = dataDir;
    this.logger = logger;
    this.onStatusChange = onStatusChange;
  }

  getInfo(): SidecarInfo {
    const baseUrl = this.port ? `http://127.0.0.1:${this.port}` : '';
    const wsBaseUrl = this.port ? `ws://127.0.0.1:${this.port}` : '';
    return {
      state: this.state,
      baseUrl,
      wsBaseUrl,
      port: this.port,
      token: this.token,
      pid: this.proc?.pid ?? null,
      error: this.lastError,
      isPackagedSidecar: this.isPackagedSidecar,
    };
  }

  private emitStatus(state: SidecarState, error: string | null = null): void {
    this.state = state;
    this.lastError = error;
    this.onStatusChange(this.getInfo());
  }

  private async findFreePort(): Promise<number> {
    return new Promise((resolve, reject) => {
      const server = net.createServer();
      server.unref();
      server.on('error', reject);
      server.listen(0, '127.0.0.1', () => {
        const address = server.address();
        if (address && typeof address === 'object') {
          const freePort = address.port;
          server.close(() => resolve(freePort));
        } else {
          server.close(() => reject(new Error('Failed to acquire an ephemeral localhost port.')));
        }
      });
    });
  }

  private resolveLaunchCommand(): { command: string; args: string[]; cwd: string } {
    const packagedExe = path.join(process.resourcesPath, 'sidecar', 'interview-sidecar.exe');
    if (app.isPackaged && fs.existsSync(packagedExe)) {
      this.isPackagedSidecar = true;
      return {
        command: packagedExe,
        args: ['--host', '127.0.0.1', '--port', String(this.port), '--data-dir', this.dataDir],
        cwd: path.dirname(packagedExe),
      };
    }

    this.isPackagedSidecar = false;
    const projectRoot = app.isPackaged ? path.dirname(app.getAppPath()) : process.cwd();
    const backendDir = path.join(projectRoot, 'backend');
    const entryScript = path.join(backendDir, 'sidecar_entry.py');

    // Prefer backend venv Python if present, else custom env override, else system python
    const candidatePythons = [
      process.env.MIS_PYTHON_PATH,
      path.join(backendDir, '.venv', 'Scripts', 'python.exe'),
      path.join(projectRoot, '.venv', 'Scripts', 'python.exe'),
      'python',
    ].filter((v): v is string => Boolean(v));

    const pythonCmd =
      candidatePythons.find((p) => p === 'python' || fs.existsSync(p)) ?? 'python';

    return {
      command: pythonCmd,
      args: [entryScript, '--host', '127.0.0.1', '--port', String(this.port), '--data-dir', this.dataDir],
      cwd: backendDir,
    };
  }

  async start(): Promise<SidecarInfo> {
    if (this.state === 'ready' || this.state === 'starting') {
      return this.getInfo();
    }

    this.intentionalStop = false;
    this.port = await this.findFreePort();
    this.token = crypto.randomBytes(32).toString('hex');
    this.emitStatus('starting');

    const { command, args, cwd } = this.resolveLaunchCommand();
    this.logger.info('Launching Python AI sidecar', { command, args, cwd });

    try {
      const child = spawn(command, args, {
        cwd,
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
        env: {
          ...process.env,
          PYTHONUNBUFFERED: '1',
          MIS_SIDECAR_TOKEN: this.token,
          MIS_DATA_DIR: this.dataDir,
        },
      });

      this.proc = child;

      child.stdout?.on('data', (chunk: Buffer) => {
        const text = chunk.toString('utf8').trim();
        if (text) this.logger.info(`[sidecar] ${text}`);
      });

      child.stderr?.on('data', (chunk: Buffer) => {
        const text = chunk.toString('utf8').trim();
        if (text) this.logger.warn(`[sidecar:err] ${text}`);
      });

      child.on('error', (err) => {
        this.logger.error('Failed to spawn sidecar process', { error: err.message });
        if (!this.intentionalStop) {
          this.emitStatus('error', `Could not start Python AI engine: ${err.message}`);
        }
      });

      child.on('exit', (code, signal) => {
        this.logger.info('Sidecar process exited', { code, signal });
        this.proc = null;
        if (!this.intentionalStop) {
          this.emitStatus(
            'error',
            `Python AI engine stopped unexpectedly (code=${code ?? 'null'}, signal=${signal ?? 'null'}).`,
          );
        } else {
          this.emitStatus('stopped');
        }
      });

      await this.waitForHealth(30_000);
      this.emitStatus('ready');
      this.logger.info('Sidecar is healthy and ready', { port: this.port });
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      this.logger.error('Sidecar startup failed', { error: message });
      await this.stop();
      this.emitStatus('error', message);
    }

    return this.getInfo();
  }

  private checkHealth(): Promise<boolean> {
    return new Promise((resolve) => {
      const req = http.get(
        {
          hostname: '127.0.0.1',
          port: this.port,
          path: '/api/health',
          timeout: 1000,
        },
        (res) => {
          res.resume();
          resolve(res.statusCode === 200);
        },
      );
      req.on('error', () => resolve(false));
      req.on('timeout', () => {
        req.destroy();
        resolve(false);
      });
    });
  }

  private async waitForHealth(timeoutMs: number): Promise<void> {
    const startTime = Date.now();
    while (Date.now() - startTime < timeoutMs) {
      if (!this.proc) {
        throw new Error('Sidecar exited before becoming ready. Check logs in %APPDATA%\\MockInterviewSimulator\\logs.');
      }
      const healthy = await this.checkHealth();
      if (healthy) return;
      await new Promise((r) => setTimeout(r, 300));
    }
    throw new Error(`Sidecar health check timed out after ${Math.round(timeoutMs / 1000)}s.`);
  }

  private sendGracefulShutdown(): Promise<void> {
    if (!this.port) return Promise.resolve();
    return new Promise((resolve) => {
      const req = http.request(
        {
          hostname: '127.0.0.1',
          port: this.port,
          path: '/api/shutdown',
          method: 'POST',
          headers: {
            'X-Sidecar-Token': this.token,
          },
          timeout: 1500,
        },
        (res) => {
          res.resume();
          resolve();
        },
      );
      req.on('error', () => resolve());
      req.on('timeout', () => {
        req.destroy();
        resolve();
      });
      req.end();
    });
  }

  private forceKillTree(pid: number): Promise<void> {
    return new Promise((resolve) => {
      if (process.platform === 'win32') {
        execFile('taskkill', ['/PID', String(pid), '/T', '/F'], () => resolve());
      } else {
        try {
          process.kill(pid, 'SIGKILL');
        } catch {
          // Process already exited
        }
        resolve();
      }
    });
  }

  async stop(): Promise<void> {
    if (!this.proc) {
      this.intentionalStop = true;
      return;
    }

    this.intentionalStop = true;
    this.emitStatus('stopping');
    const targetPid = this.proc.pid;

    await this.sendGracefulShutdown();

    // Wait up to 2.5s for clean shutdown
    const exitedCleanly = await new Promise<boolean>((resolve) => {
      if (!this.proc) return resolve(true);
      const timer = setTimeout(() => resolve(false), 2500);
      this.proc.once('exit', () => {
        clearTimeout(timer);
        resolve(true);
      });
    });

    if (!exitedCleanly && targetPid) {
      this.logger.warn('Force-terminating sidecar process tree', { pid: targetPid });
      await this.forceKillTree(targetPid);
    }

    this.proc = null;
    this.emitStatus('stopped');
  }
}
