import fs from 'node:fs';
import path from 'node:path';

export class AppLogger {
  private logFilePath: string;

  constructor(dataDir: string, fileName = 'app.log') {
    const logsDir = path.join(dataDir, 'logs');
    fs.mkdirSync(logsDir, { recursive: true });
    this.logFilePath = path.join(logsDir, fileName);
  }

  private write(level: 'INFO' | 'WARN' | 'ERROR', message: string, meta?: unknown): void {
    const ts = new Date().toISOString();
    const extra = meta !== undefined ? ` ${JSON.stringify(meta)}` : '';
    const line = `[${ts}] [${level}] ${message}${extra}\n`;

    try {
      // Rotate if larger than 5 MB
      if (fs.existsSync(this.logFilePath) && fs.statSync(this.logFilePath).size > 5 * 1024 * 1024) {
        const rotated = `${this.logFilePath}.1`;
        if (fs.existsSync(rotated)) fs.unlinkSync(rotated);
        fs.renameSync(this.logFilePath, rotated);
      }
      fs.appendFileSync(this.logFilePath, line, 'utf8');
    } catch {
      // Never crash the shell on logging I/O issues
    }

    if (level === 'ERROR') {
      console.error(line.trim());
    } else if (level === 'WARN') {
      console.warn(line.trim());
    } else {
      console.log(line.trim());
    }
  }

  info(message: string, meta?: unknown): void {
    this.write('INFO', message, meta);
  }

  warn(message: string, meta?: unknown): void {
    this.write('WARN', message, meta);
  }

  error(message: string, meta?: unknown): void {
    this.write('ERROR', message, meta);
  }
}
