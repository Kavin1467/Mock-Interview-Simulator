export interface MediaDeviceLists {
  audioInputs: MediaDeviceInfo[];
  videoInputs: MediaDeviceInfo[];
}

export function formatDeviceError(err: unknown, kind: 'microphone' | 'camera'): string {
  const name = err instanceof DOMException ? err.name : '';
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return `${kind === 'camera' ? 'Camera' : 'Microphone'} permission denied. Allow access in Windows Privacy settings or switch to Text-Only mode.`;
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return `No ${kind} detected. Please connect a device and click Refresh.`;
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return `Your ${kind} is currently in use by another app (e.g., Teams/Zoom/OBS). Close it and try again.`;
  }
  if (err instanceof Error && err.message) return err.message;
  return `Could not access your ${kind}.`;
}

export async function listMediaDevices(): Promise<MediaDeviceLists> {
  if (!navigator.mediaDevices?.enumerateDevices) {
    return { audioInputs: [], videoInputs: [] };
  }
  const devices = await navigator.mediaDevices.enumerateDevices();
  return {
    audioInputs: devices.filter((d) => d.kind === 'audioinput'),
    videoInputs: devices.filter((d) => d.kind === 'videoinput'),
  };
}

export function speakTestPhrase(text: string): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!('speechSynthesis' in window)) {
      reject(new Error('Speech synthesis is unavailable in this environment.'));
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.onend = () => resolve();
    utterance.onerror = () => reject(new Error('Audio output failed. Check your default Windows speaker.'));
    window.speechSynthesis.speak(utterance);
  });
}
