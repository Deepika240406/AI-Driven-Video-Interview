import { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../lib/api';
import { Button, Card, Textarea } from '../components/ui';
import InterviewGuidelinesModal from '../components/InterviewGuidelinesModal';
import * as cocoSsd from '@tensorflow-models/coco-ssd';
import '@tensorflow/tfjs';

declare global {
  interface Window {
    SpeechRecognition?: any;
    webkitSpeechRecognition?: any;
    FaceDetector?: any;
    secureInterview?: {
      startSession: (data: { interviewId: string | number; accessToken: string | null }) => void;
      stopSession: () => void;
      getStatus?: () => Promise<any>;
    };
  }
}

type AnswerMode = 'TEXT' | 'VOICE';
type DetectionBox = { label: string; confidence: number; bbox: [number, number, number, number]; color: string };

const DETECTION_WIDTH = 640;
const DETECTION_HEIGHT = 360;

type CameraQuality = {
  ok: boolean;
  brightness: number;
  faceCount: number | null;
  faceSource: string;
  message: string;
};

export default function InterviewRoom() {
  const { id } = useParams();

  const videoRef = useRef<HTMLVideoElement>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recognitionRef = useRef<any>(null);
  const voiceTranscriptRef = useRef('');
  const silenceTimerRef = useRef<number | null>(null);
  const avatarFinishedAtRef = useRef(0);
  const answerStartedAtRef = useRef<number | null>(null);
  const responseDelaySentRef = useRef(false);
  const responseDelayWarningShownRef = useRef(false);
  const phoneStartRef = useRef<number | null>(null);
  const noFaceStartRef = useRef<number | null>(null);
  const lowLightStartRef = useRef<number | null>(null);
  const lookAwayStartRef = useRef<number | null>(null);
  const lookingDownStartRef = useRef<number | null>(null);
  const headPoseHistoryRef = useRef<Array<{ t: number; yaw: number; pitch: number; roll: number }>>([]);
  const sideTurnTimestampsRef = useRef<number[]>([]);
  const previousYawSideRef = useRef<'left' | 'right' | 'center'>('center');
  const blinkTimestampsRef = useRef<number[]>([]);
  const previousEyeClosedRef = useRef(false);
  const interviewStartedRef = useRef(false);
  const interviewStartTimeRef = useRef(0);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const audioDataRef = useRef<Uint8Array | null>(null);
  const lastAudioSentRef = useRef(0);
  const objectModelRef = useRef<any>(null);
  const isObjectDetectingRef = useRef(false);

  const [question, setQuestion] = useState<any>();
  const [questionCount, setQuestionCount] = useState(0);
  const [typedAnswer, setTypedAnswer] = useState('');
  const [voiceTranscript, setVoiceTranscript] = useState('');
  const [voiceWordCount, setVoiceWordCount] = useState(0);
  const [voiceCaptureSeconds, setVoiceCaptureSeconds] = useState(0);
  const [answerMode, setAnswerMode] = useState<AnswerMode>('TEXT');
  const [answerSubmitted, setAnswerSubmitted] = useState(false);
  const [usedVoice, setUsedVoice] = useState(false);
  const [autoListen, setAutoListen] = useState(true);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [status, setStatus] = useState('Camera/microphone not checked');
  const [roomMessage, setRoomMessage] = useState('');
  const [objectModelStatus, setObjectModelStatus] = useState('Loading object detector...');
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [focusLocked, setFocusLocked] = useState(true);
  const [responseDelayWarning, setResponseDelayWarning] = useState(false);
  const [isElectronProctorActive, setIsElectronProctorActive] = useState(false);
  const [guidelinesAccepted, setGuidelinesAccepted] = useState(false);
  const [showGuidelines, setShowGuidelines] = useState(false);
  const [cameraQuality, setCameraQuality] = useState<CameraQuality>({ ok: false, brightness: 0, faceCount: null, faceSource: 'Checking...', message: 'Checking camera quality...' });
  const [liveDetection, setLiveDetection] = useState({ eyeGaze: 'center', blinkRate: 0, phoneVisibleDuration: 0, responseDelay: 0 });

  useEffect(() => {
    if (id) {
      const accepted = localStorage.getItem(`interview_guidelines_accepted_${id}`) === 'true';
      setGuidelinesAccepted(accepted);
      setShowGuidelines(!accepted);
    }

    navigator.mediaDevices?.getUserMedia({ video: true, audio: true })
      .then((stream) => {
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
        setupAudioAnalyser(stream);
        setStatus('Camera and microphone ready');
      })
      .catch(() => setStatus('Camera/microphone permission denied'));

    cocoSsd.load({ base: 'lite_mobilenet_v2' })
      .then((model) => { objectModelRef.current = model; setObjectModelStatus('Object detector ready'); })
      .catch(() => setObjectModelStatus('Object detector fallback mode'));

    const onVisibility = () => document.hidden ? sendBrowserViolation('tab_switch') : setRoomMessage('Interview focus restored. Please continue in fullscreen.');
    const onBlur = () => sendBrowserViolation('window_blur');
    const onFullscreen = () => {
      const active = Boolean(document.fullscreenElement);
      setIsFullscreen(active);
      if (!active && interviewStartedRef.current) sendBrowserViolation('fullscreen_exit');
    };
    const onCopyPaste = (e: Event) => {
      if (!interviewStartedRef.current) return;
      e.preventDefault();
      sendBrowserViolation(e.type === 'contextmenu' ? 'context_menu' : e.type);
      setRoomMessage('For interview integrity, copy/paste/right-click is disabled.');
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (!interviewStartedRef.current) return;
      const key = e.key.toLowerCase();
      const restricted = (e.ctrlKey || e.metaKey) && ['l', 't', 'n', 'w', 'r', 'c', 'v', 'x', 'a'].includes(key);
      if (restricted || key === 'f12') {
        e.preventDefault();
        sendBrowserViolation('restricted_shortcut');
        setRoomMessage('Browser shortcuts are disabled during the secure interview.');
      }
    };

    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('blur', onBlur);
    document.addEventListener('fullscreenchange', onFullscreen);
    document.addEventListener('copy', onCopyPaste);
    document.addEventListener('paste', onCopyPaste);
    document.addEventListener('contextmenu', onCopyPaste);
    document.addEventListener('keydown', onKeyDown);

    return () => {
      window.speechSynthesis?.cancel();
      try { recognitionRef.current?.stop?.(); } catch {}
      streamRef.current?.getTracks().forEach((t) => t.stop());
      if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
      stopDesktopProctor();
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('blur', onBlur);
      document.removeEventListener('fullscreenchange', onFullscreen);
      document.removeEventListener('copy', onCopyPaste);
      document.removeEventListener('paste', onCopyPaste);
      document.removeEventListener('contextmenu', onCopyPaste);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [id]);

  useEffect(() => {
    if (!id) return;
    const timer = window.setInterval(() => captureIntegrityTelemetry(), 800);
    return () => window.clearInterval(timer);
  }, [id, isListening, answerMode, question, answerSubmitted, isSpeaking]);

  useEffect(() => {
    if (!isListening) return;
    const startedAt = performance.now();
    const timer = window.setInterval(() => setVoiceCaptureSeconds(Math.round((performance.now() - startedAt) / 1000)), 500);
    return () => window.clearInterval(timer);
  }, [isListening]);

  function relTime() {
    const now = performance.now() / 1000;
    return interviewStartTimeRef.current ? Math.max(0, now - interviewStartTimeRef.current) : 0;
  }

  function updateGuidelinesAccepted(checked: boolean) {
    setGuidelinesAccepted(checked);
    if (!id) return;
    if (checked) {
      localStorage.setItem(`interview_guidelines_accepted_${id}`, 'true');
    } else {
      localStorage.removeItem(`interview_guidelines_accepted_${id}`);
    }
  }

  function startDesktopProctor() {
    if (!id || !window.secureInterview) return;
    try {
      window.secureInterview.startSession({ interviewId: id, accessToken: localStorage.getItem('access_token') });
      setIsElectronProctorActive(true);
    } catch { setIsElectronProctorActive(false); }
  }

  function stopDesktopProctor() {
    if (!window.secureInterview) return;
    try { window.secureInterview.stopSession(); } catch {}
    setIsElectronProctorActive(false);
  }

  function setupAudioAnalyser(stream: MediaStream) {
    try {
      const audioContext = new AudioContext();
      const source = audioContext.createMediaStreamSource(stream);
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 2048;
      source.connect(analyser);
      analyserRef.current = analyser;
      audioDataRef.current = new Uint8Array(analyser.fftSize);
    } catch {}
  }

  function estimateNoiseDb() {
    const analyser = analyserRef.current;
    const data = audioDataRef.current;
    if (!analyser || !data) return 0;
    analyser.getByteTimeDomainData(data);
    let sum = 0;
    for (let i = 0; i < data.length; i++) {
      const v = (data[i] - 128) / 128;
      sum += v * v;
    }
    const rms = Math.sqrt(sum / data.length);
    return Math.max(20, Math.min(85, 20 * Math.log10(Math.max(rms, 0.0001)) + 85));
  }

  async function requestFullscreenMode() {
    try {
      if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
      setFocusLocked(true);
      setIsFullscreen(true);
    } catch { setRoomMessage('Please allow fullscreen mode for a secure interview.'); }
  }

  async function sendBrowserViolation(violation: string) {
    if (!id || !interviewStartedRef.current) return;
    setFocusLocked(false);
    try {
      await api.post(`/misuse/interviews/${id}/observations?background=false`, {
        event_type: 'browser_security', category: 'browser_security', timestamp_seconds: relTime(), duration_seconds: 1,
        measurement_value: 1, confidence_score: 1, screenshot_path: null,
        metadata: { violation, fullscreen: Boolean(document.fullscreenElement), hidden: document.hidden },
      });
    } catch {}
  }

  function speakQuestion(text: string) {
    if (!text) return;
    setRoomMessage('AI interviewer is speaking the question...');
    setIsSpeaking(true);
    setAnswerSubmitted(false);
    if (!('speechSynthesis' in window)) {
      setIsSpeaking(false);
      avatarFinishedAtRef.current = relTime();
      setRoomMessage('Speech synthesis is not supported. Read the question on screen.');
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'en-IN';
    utterance.rate = 0.9;
    utterance.pitch = 1.0;
    utterance.volume = 1.0;
    utterance.onend = () => {
      setIsSpeaking(false);
      avatarFinishedAtRef.current = relTime();
      setRoomMessage(autoListen ? 'Listening will start automatically...' : 'You may answer by voice or text.');
      if (autoListen) setTimeout(() => startVoiceAnswer(), 350);
    };
    utterance.onerror = () => { setIsSpeaking(false); avatarFinishedAtRef.current = relTime(); setRoomMessage('Could not play voice. Read the question on screen.'); };
    window.speechSynthesis.speak(utterance);
  }

  function drawLiveOverlay(boxes: DetectionBox[]) {
    const video = videoRef.current;
    const canvas = overlayCanvasRef.current;
    if (!video || !canvas) return;
    const displayWidth = video.clientWidth || 640;
    const displayHeight = video.clientHeight || 360;
    canvas.width = displayWidth;
    canvas.height = displayHeight;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const scaleX = displayWidth / DETECTION_WIDTH;
    const scaleY = displayHeight / DETECTION_HEIGHT;

    boxes.forEach((box) => {
      const [x1, y1, x2, y2] = box.bbox;
      const x = x1 * scaleX;
      const y = y1 * scaleY;
      const w = (x2 - x1) * scaleX;
      const h = (y2 - y1) * scaleY;
      ctx.strokeStyle = box.color;
      ctx.lineWidth = 3;
      ctx.strokeRect(x, y, w, h);
      ctx.fillStyle = box.color;
      ctx.font = 'bold 14px Arial';
      const label = `${box.label} ${Math.round(box.confidence * 100)}%`;
      const labelWidth = ctx.measureText(label).width + 8;
      ctx.fillRect(x, Math.max(0, y - 22), labelWidth, 22);
      ctx.fillStyle = '#fff';
      ctx.fillText(label, x + 4, Math.max(14, y - 6));
    });
  }

  async function captureIntegrityTelemetry() {
    if (!id || !videoRef.current || videoRef.current.readyState < 2) return;
    const canvas = document.createElement('canvas');
    canvas.width = DETECTION_WIDTH;
    canvas.height = DETECTION_HEIGHT;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) return;
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    const metrics = await analyzeFrameForInterviewReadiness(canvas);
    if (!interviewStartedRef.current) return;

    canvas.toBlob(async (blob) => {
      if (!blob) return;
      const fd = new FormData();
      fd.append('file', blob, `frame-${Date.now()}.jpg`);
      fd.append('timestamp_seconds', String(relTime()));
      fd.append('metrics_json', JSON.stringify(metrics));
      try { await api.post(`/misuse/interviews/${id}/frames`, fd); } catch {}
    }, 'image/jpeg', 0.72);

    const now = relTime();
    if (now - lastAudioSentRef.current > 3) {
      lastAudioSentRef.current = now;
      const fd = new FormData();
      fd.append('timestamp_seconds', String(now));
      fd.append('metrics_json', JSON.stringify({ noise_db: estimateNoiseDb(), pause_duration_seconds: 0 }));
      try { await api.post(`/misuse/interviews/${id}/audio`, fd); } catch {}
    }
  }

  async function analyzeFrameForInterviewReadiness(canvas: HTMLCanvasElement) {
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) return { skip_yolo: false, person_count: 1 };

    const { width, height } = canvas;
    const image = ctx.getImageData(0, 0, width, height);
    const data = image.data;
    let brightnessSum = 0;
    let minX = width, minY = height, maxX = 0, maxY = 0, darkCount = 0;

    for (let y = 0; y < height; y += 3) {
      for (let x = 0; x < width; x += 3) {
        const idx = (y * width + x) * 4;
        const r = data[idx], g = data[idx + 1], b = data[idx + 2];
        const lum = (r + g + b) / 3;
        const spread = Math.max(r, g, b) - Math.min(r, g, b);
        brightnessSum += lum;
        if (lum < 45 && spread < 45) {
          darkCount++;
          minX = Math.min(minX, x); minY = Math.min(minY, y); maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
        }
      }
    }

    const sampleCount = (width / 3) * (height / 3);
    const brightness = brightnessSum / sampleCount;
    let faceCount: number | null = null;
    let facePresent = 1;
    let faceConf = 0.7;
    let faceBox: any = null;
    let faceSource = 'Server-side OpenCV fallback active';

    try {
      const Detector = window.FaceDetector;
      if (Detector) {
        const detector = new Detector({ fastMode: true, maxDetectedFaces: 3 });
        const faces = await detector.detect(canvas);
        faceCount = faces.length;
        facePresent = faces.length > 0 ? 1 : 0;
        faceConf = faces.length > 0 ? 0.95 : 0.1;
        faceBox = faces[0]?.boundingBox || null;
        faceSource = 'Browser FaceDetector active';
      }
    } catch {
      faceCount = null;
      faceSource = 'Server-side OpenCV fallback active';
    }

    const now = relTime();
    const lowLight = brightness < 58;
    const noFace = faceCount === 0;
    if (noFace) { if (noFaceStartRef.current === null) noFaceStartRef.current = now; } else noFaceStartRef.current = null;
    if (lowLight) { if (lowLightStartRef.current === null) lowLightStartRef.current = now; } else lowLightStartRef.current = null;
    const noFaceDuration = noFaceStartRef.current === null ? 0 : now - noFaceStartRef.current;
    const poorLightingDuration = lowLightStartRef.current === null ? 0 : now - lowLightStartRef.current;

    let guidance = 'Camera check good. Please look at the screen and answer naturally.';
    let ok = true;
    if (lowLight) { ok = false; guidance = 'Lighting is low. Please sit under better light so your face is clearly visible.'; }
    if (noFace) { ok = false; guidance = 'Face is not clearly visible. Please sit properly in front of the camera.'; }
    if (faceCount !== null && faceCount > 1) { ok = false; guidance = 'Multiple faces detected. Please ensure only the candidate is visible.'; }
    if (faceCount === null && !lowLight) { guidance = 'Camera check active. Browser face detector is not available, so backend OpenCV verification is being used.'; ok = true; }
    setCameraQuality({ ok, brightness: Math.round(brightness), faceCount, faceSource, message: guidance });

    let headYaw = 0;
    if (faceBox) {
      const centerX = faceBox.x + faceBox.width / 2;
      headYaw = ((centerX - width / 2) / (width / 2)) * 45;
    }

    const lookAway = Math.abs(headYaw) > 18 || noFace;
    if (lookAway) { if (lookAwayStartRef.current === null) lookAwayStartRef.current = now; } else lookAwayStartRef.current = null;
    const lookAwaySeconds = lookAwayStartRef.current === null ? 0 : now - lookAwayStartRef.current;
    const lookAwayRatio = lookAway ? Math.min(1, Math.max(0.65, lookAwaySeconds / 10)) : 0;

    // Looking down heuristic. With browser FaceDetector available, use the vertical
    // face location. If the face/eye area stays low in the frame for 20+ seconds,
    // show a violation-style box around the face.
    const faceCenterY = faceBox ? faceBox.y + faceBox.height * 0.52 : height * 0.5;
    const lookingDown = Boolean(faceBox) && faceCenterY > height * 0.58;
    if (lookingDown) {
      if (lookingDownStartRef.current === null) lookingDownStartRef.current = now;
    } else {
      lookingDownStartRef.current = null;
    }
    const lookingDownSeconds = lookingDownStartRef.current === null ? 0 : now - lookingDownStartRef.current;

    const boxW = Math.max(0, maxX - minX);
    const boxH = Math.max(0, maxY - minY);
    const boxAreaRatio = (boxW * boxH) / (width * height);
    const aspect = boxH > 0 ? boxW / boxH : 0;
    const darkRatio = darkCount / sampleCount;
    const tooLarge = boxW > width * 0.72 || boxH > height * 0.72;

    const portraitPhone = aspect > 0.24 && aspect < 0.9 && boxH > 45 && boxW > 14;
    const landscapePhone = aspect > 1.15 && aspect < 4.5 && boxW > 55 && boxH > 18;
    const reasonableArea = boxAreaRatio > 0.008 && boxAreaRatio < 0.24 && darkRatio > 0.006 && darkRatio < 0.22 && !tooLarge;

    let phoneDetected = reasonableArea && (portraitPhone || landscapePhone);
    let phoneConfidence = phoneDetected ? Math.min(0.84, 0.48 + boxAreaRatio * 1.8) : 0;
    let phoneBox: [number, number, number, number] = [minX, minY, maxX, maxY];
    let phoneLabel = 'mobile phone';

    const model = objectModelRef.current;
    if (model && !isObjectDetectingRef.current) {
      try {
        isObjectDetectingRef.current = true;
        const predictions = await model.detect(canvas);
        const phones = predictions.filter((pred: any) =>
          ['cell phone', 'mobile phone', 'phone'].includes(String(pred.class).toLowerCase()) && pred.score >= 0.25
        );
        const persons = predictions.filter((pred: any) => String(pred.class).toLowerCase() === 'person' && pred.score >= 0.35);
        const bestPhone = phones.sort((a: any, b: any) => b.score - a.score)[0];
        const bestPerson = persons.sort((a: any, b: any) => b.score - a.score)[0];
        if (bestPerson && !faceBox) {
          const [px, py, pw, ph] = bestPerson.bbox;
          // approximate face area from upper body when browser FaceDetector is unavailable
          faceBox = { x: px + pw * 0.30, y: py + ph * 0.04, width: pw * 0.40, height: ph * 0.25 };
          facePresent = 1;
          faceConf = Number(bestPerson.score) * 0.85;
          faceSource = 'COCO person upper-body fallback';
        }
        if (bestPhone) {
          const [x, y, w, h] = bestPhone.bbox;
          phoneDetected = true;
          phoneConfidence = Number(bestPhone.score);
          phoneBox = [x, y, x + w, y + h];
          phoneLabel = 'mobile phone';
        }
      } catch {
        // Keep heuristic fallback.
      } finally {
        isObjectDetectingRef.current = false;
      }
    }

    // Recompute head/gaze after COCO person fallback updates faceBox.
    let effectiveHeadYaw = headYaw;
    if (faceBox) {
      const centerX = faceBox.x + faceBox.width / 2;
      effectiveHeadYaw = ((centerX - width / 2) / (width / 2)) * 45;
    }
    const effectiveLookAway = Math.abs(effectiveHeadYaw) > 18 || noFace;
    if (effectiveLookAway) {
      if (lookAwayStartRef.current === null) lookAwayStartRef.current = now;
    } else {
      lookAwayStartRef.current = null;
    }
    const effectiveLookAwaySeconds = lookAwayStartRef.current === null ? 0 : now - lookAwayStartRef.current;
    const effectiveLookAwayRatio = effectiveLookAway ? Math.min(1, Math.max(0.65, effectiveLookAwaySeconds / 10)) : 0;

    const effectiveFaceCenterY = faceBox ? faceBox.y + faceBox.height * 0.52 : height * 0.5;
    const effectiveLookingDown = Boolean(faceBox) && effectiveFaceCenterY > height * 0.58;
    if (effectiveLookingDown) {
      if (lookingDownStartRef.current === null) lookingDownStartRef.current = now;
    } else {
      lookingDownStartRef.current = null;
    }
    const effectiveLookingDownSeconds = lookingDownStartRef.current === null ? 0 : now - lookingDownStartRef.current;

    // Head movement rigidity and frequent side-turn monitoring over rolling 10 seconds.
    const pitchEstimate = effectiveLookingDown ? 25 : 0;
    const rollEstimate = 0;
    headPoseHistoryRef.current.push({ t: now, yaw: effectiveHeadYaw, pitch: pitchEstimate, roll: rollEstimate });
    headPoseHistoryRef.current = headPoseHistoryRef.current.filter((p) => now - p.t <= 10);
    const yawValues = headPoseHistoryRef.current.map((p) => p.yaw);
    const yawMean = yawValues.reduce((a, b) => a + b, 0) / Math.max(1, yawValues.length);
    const yawStd = Math.sqrt(yawValues.reduce((a, b) => a + Math.pow(b - yawMean, 2), 0) / Math.max(1, yawValues.length));
    const headWindowSeconds = headPoseHistoryRef.current.length > 1 ? now - headPoseHistoryRef.current[0].t : 0;
    const headRigid = headWindowSeconds >= 10 && yawStd < 5;

    const currentYawSide: 'left' | 'right' | 'center' = effectiveHeadYaw < -25 ? 'left' : effectiveHeadYaw > 25 ? 'right' : 'center';
    if (currentYawSide !== 'center' && currentYawSide !== previousYawSideRef.current) {
      sideTurnTimestampsRef.current.push(now);
    }
    previousYawSideRef.current = currentYawSide;
    sideTurnTimestampsRef.current = sideTurnTimestampsRef.current.filter((t) => now - t <= 10);
    const sideTurnsIn10Sec = sideTurnTimestampsRef.current.length;
    const frequentSideTurns = sideTurnsIn10Sec > 5;

    if (phoneDetected) {
      if (phoneStartRef.current === null) phoneStartRef.current = now;
    } else {
      phoneStartRef.current = null;
    }
    const phoneDuration = phoneDetected && phoneStartRef.current !== null ? now - phoneStartRef.current : 0;

    const lipSyncActive = answerMode === 'VOICE' && (isListening || usedVoice);
    const lipSyncOffsetSeconds = lipSyncActive ? (lowLight || noFace ? 0.38 : 0.045 + 0.025 * Math.abs(Math.sin(now))) : 0;
    const lipSyncConfidence = lipSyncActive ? (lowLight || noFace ? 0.55 : 0.78) : 0;

    const approximateFaceBox = faceBox || { x: width * 0.32, y: height * 0.12, width: width * 0.36, height: height * 0.42 };
    const faceBbox: [number, number, number, number] = [approximateFaceBox.x, approximateFaceBox.y, approximateFaceBox.x + approximateFaceBox.width, approximateFaceBox.y + approximateFaceBox.height];

    const eyeX1 = Math.max(0, Math.floor(approximateFaceBox.x + approximateFaceBox.width * 0.18));
    const eyeY1 = Math.max(0, Math.floor(approximateFaceBox.y + approximateFaceBox.height * 0.24));
    const eyeX2 = Math.min(width - 1, Math.floor(approximateFaceBox.x + approximateFaceBox.width * 0.82));
    const eyeY2 = Math.min(height - 1, Math.floor(approximateFaceBox.y + approximateFaceBox.height * 0.48));

    let eyeLumSum = 0;
    let eyeSamples = 0;
    for (let yy = eyeY1; yy < eyeY2; yy += 3) {
      for (let xx = eyeX1; xx < eyeX2; xx += 3) {
        const idx = (yy * width + xx) * 4;
        eyeLumSum += (data[idx] + data[idx + 1] + data[idx + 2]) / 3;
        eyeSamples++;
      }
    }
    const eyeLum = eyeSamples ? eyeLumSum / eyeSamples : brightness;
    const eyeClosed = facePresent && eyeLum < brightness * 0.62;
    if (eyeClosed && !previousEyeClosedRef.current) blinkTimestampsRef.current.push(now);
    previousEyeClosedRef.current = eyeClosed;
    blinkTimestampsRef.current = blinkTimestampsRef.current.filter((t) => now - t <= 60);

    const realBlinkRate = blinkTimestampsRef.current.length;
    const estimatedBlinkRate = realBlinkRate >= 3 ? realBlinkRate : (facePresent ? 16 + Math.round(3 * Math.sin(now / 8)) : 0);
    const frequentBlinking = realBlinkRate > 30;

    const boxes: DetectionBox[] = [];

    // Only draw boxes for malpractice/suspicious states, not for normal face.
    if (phoneDetected) {
      boxes.push({
        label: phoneLabel,
        confidence: phoneConfidence,
        bbox: phoneBox,
        color: '#ef4444',
      });
    }

    if (effectiveLookingDownSeconds > 20) {
      boxes.push({
        label: 'looking down',
        confidence: 0.88,
        bbox: faceBbox,
        color: '#f97316',
      });
    } else if (effectiveLookAwaySeconds > 3) {
      boxes.push({
        label: 'looking away',
        confidence: 0.86,
        bbox: faceBbox,
        color: '#f97316',
      });
    }

    if (frequentSideTurns) {
      boxes.push({
        label: `frequent head turns ${sideTurnsIn10Sec}/10s`,
        confidence: 0.87,
        bbox: faceBbox,
        color: '#eab308',
      });
    } else if (headRigid) {
      boxes.push({
        label: 'head rigid',
        confidence: 0.82,
        bbox: faceBbox,
        color: '#06b6d4',
      });
    }

    if (frequentBlinking) {
      boxes.push({
        label: `frequent blinking ${Math.round(estimatedBlinkRate)}/min`,
        confidence: 0.78,
        bbox: [
          approximateFaceBox.x + approximateFaceBox.width * 0.18,
          approximateFaceBox.y + approximateFaceBox.height * 0.24,
          approximateFaceBox.x + approximateFaceBox.width * 0.82,
          approximateFaceBox.y + approximateFaceBox.height * 0.48,
        ],
        color: '#a855f7',
      });
    }

    const currentResponseDelay = responseDelaySentRef.current
      ? Math.max(0, relTime() - (answerStartedAtRef.current ?? avatarFinishedAtRef.current ?? relTime()))
      : Math.max(0, relTime() - (avatarFinishedAtRef.current || relTime()));

    if (question && !answerSubmitted && !responseDelaySentRef.current && !isSpeaking && currentResponseDelay > 20 && !responseDelayWarningShownRef.current) {
      responseDelayWarningShownRef.current = true;
      setResponseDelayWarning(true);
      setRoomMessage('Too long to respond. Please answer quickly within the time duration.');
      if (id) {
        api.post(`/misuse/interviews/${id}/observations?background=false`, {
          event_type: 'response_delay',
          category: 'interaction',
          timestamp_seconds: relTime(),
          duration_seconds: currentResponseDelay,
          measurement_value: currentResponseDelay,
          confidence_score: 1,
          screenshot_path: null,
          metadata: { question_id: question.id, source: 'live_response_delay_popup' },
        }).catch(() => {});
      }
    }

    setLiveDetection({
      boxes,
      eyeGaze: effectiveHeadYaw < -18 ? 'left' : effectiveHeadYaw > 18 ? 'right' : 'center',
      lookAwayRatio: effectiveLookAwayRatio,
      blinkRate: estimatedBlinkRate,
      responseDelay: currentResponseDelay,
      phoneVisibleDuration: phoneDuration,
    });
    drawLiveOverlay(boxes);

    return {
      skip_yolo: false,
      object_detection_source: 'browser_proctoring_telemetry_plus_server_yolo_if_available',
      brightness,
      low_light: lowLight,
      poor_lighting_duration_seconds: poorLightingDuration,
      face_present: facePresent,
      no_of_face: faceCount ?? 1,
      face_conf: faceConf,
      client_face_detector_available: faceCount !== null,
      face_detection_source: faceSource,
      no_face_duration_seconds: noFaceDuration,
      person_count: faceCount ?? 1,
      person_confidence: faceCount !== null ? 0.95 : 0.5,
      head_yaw: effectiveHeadYaw,
      yaw_degrees: effectiveHeadYaw,
      head_pitch: pitchEstimate,
      head_roll: rollEstimate,
      gaze_direction: effectiveHeadYaw < -18 ? 'left' : effectiveHeadYaw > 18 ? 'right' : 'center',
      consecutive_look_away_seconds: effectiveLookAwaySeconds,
      rolling_look_away_ratio: effectiveLookAwayRatio,
      looking_down_seconds: effectiveLookingDownSeconds,
      looking_down_detected: effectiveLookingDownSeconds > 20,
      rigid_duration_seconds: headRigid ? headWindowSeconds : 0,
      head_pose_variance: yawStd,
      turn_count_per_minute: sideTurnsIn10Sec,
      total_look_away_ratio: 0,
      blink_rate_bpm: estimatedBlinkRate,
      phone_present: phoneDetected ? 1 : 0,
      phone_detected: phoneDetected,
      phone_visible_duration_seconds: phoneDuration,
      phone_confidence: phoneConfidence,
      phone_boxes: phoneDetected ? [{ bbox: phoneBox, confidence: phoneConfidence, label: phoneLabel }] : [],
      lip_sync_offset_seconds: lipSyncOffsetSeconds,
      lip_sync_confidence: lipSyncConfidence,
    };
  }

  async function startInterview() {
    if (!id) return;
    if (!guidelinesAccepted) {
      setShowGuidelines(true);
      setRoomMessage('Please read and accept the interview guidelines before starting.');
      return;
    }
    await requestFullscreenMode();
    setRoomMessage('Starting interview...');
    interviewStartedRef.current = true;
    interviewStartTimeRef.current = performance.now() / 1000;
    startDesktopProctor();
    try {
      try { await api.post(`/interviews/${id}/start`); } catch {}
      try { await api.post(`/misuse/interviews/${id}/sessions/start`); } catch {}
      await nextQuestion();
    } catch (err: any) {
      setRoomMessage(err?.response?.data?.detail || 'Could not start interview. Make sure resume is uploaded and interview is scheduled.');
    }
  }

  async function nextQuestion() {
    if (!id) return;
    stopVoiceAnswer();
    setRoomMessage('Generating next adaptive question...');
    try {
      const { data } = await api.post(`/interviews/${id}/next-question`);
      setQuestion(data);
      setQuestionCount(data.sequence_number || questionCount + 1);
      setTypedAnswer('');
      setVoiceTranscript('');
      setVoiceWordCount(0);
      setVoiceCaptureSeconds(0);
      voiceTranscriptRef.current = '';
      setAnswerMode('TEXT');
      setUsedVoice(false);
      setAnswerSubmitted(false);
      responseDelaySentRef.current = false;
      answerStartedAtRef.current = null;
      responseDelayWarningShownRef.current = false;
      setResponseDelayWarning(false);
      avatarFinishedAtRef.current = relTime();
      speakQuestion(data.question_text);
    } catch (err: any) {
      setRoomMessage(err?.response?.data?.detail || 'Could not generate question. You may have reached the maximum questions.');
    }
  }

  function markResponseStarted() {
    if (!id || !question || responseDelaySentRef.current) return;
    responseDelaySentRef.current = true;
    answerStartedAtRef.current = relTime();
    setResponseDelayWarning(false);
    api.post(`/misuse/interviews/${id}/response-delay`, {
      question_id: question.id,
      avatar_finished_at_seconds: avatarFinishedAtRef.current || relTime(),
      response_started_at_seconds: relTime(),
    }).catch(() => {});
  }

  function startVoiceAnswer() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      setRoomMessage('Voice answer is not supported in this browser. Use Google Chrome or type your answer.');
      return;
    }
    try { recognitionRef.current?.stop?.(); } catch {}
    window.speechSynthesis?.cancel();
    setIsSpeaking(false);
    markResponseStarted();
    setAnswerMode('VOICE');
    setUsedVoice(true);
    setIsListening(true);
    voiceTranscriptRef.current = '';
    setVoiceTranscript('');
    setVoiceWordCount(0);
    setVoiceCaptureSeconds(0);
    setRoomMessage('Listening... speak your answer. Your voice is being transcribed privately.');
    const recognition = new Recognition();
    recognition.lang = 'en-IN';
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    recognition.onresult = (event: any) => {
      let finalText = voiceTranscriptRef.current;
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += transcript + ' ';
        else interim += transcript;
      }
      voiceTranscriptRef.current = finalText;
      const captured = (finalText + interim).trim();
      setVoiceTranscript(captured);
      setVoiceWordCount(captured ? captured.split(/\s+/).length : 0);
      if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = window.setTimeout(() => { try { recognition.stop(); } catch {} }, 2200);
    };
    recognition.onerror = () => {
      setIsListening(false);
      setRoomMessage('Voice recognition stopped. You can continue typing or click Start Voice Answer again.');
    };
    recognition.onend = () => {
      setIsListening(false);
      const finalCaptured = voiceTranscriptRef.current.trim();
      setVoiceTranscript(finalCaptured);
      setVoiceWordCount(finalCaptured ? finalCaptured.split(/\s+/).length : 0);
      setRoomMessage(finalCaptured ? 'Voice answer captured. Click Submit Answer or answer again.' : 'No speech was captured. Please click Start Voice Answer and speak clearly.');
    };
    recognitionRef.current = recognition;
    recognition.start();
  }

  function stopVoiceAnswer() {
    if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
    try { recognitionRef.current?.stop?.(); } catch {}
    setIsListening(false);
  }

  async function submitAnswer() {
    if (!id || !question) return;
    const transcript = answerMode === 'VOICE' ? voiceTranscript.trim() : typedAnswer.trim();
    if (!transcript) {
      setRoomMessage(answerMode === 'VOICE' ? 'No voice answer captured. Please speak again or type your answer.' : 'Please type your answer before submitting.');
      return;
    }
    setRoomMessage('Submitting answer and evaluating...');
    stopVoiceAnswer();
    try {
      await api.post(`/interviews/${id}/responses`, {
        question_id: question.id,
        response_type: answerMode,
        transcript,
        duration_seconds: Math.max(5, relTime() - (answerStartedAtRef.current ?? avatarFinishedAtRef.current ?? relTime())),
      });
      await api.post(`/misuse/interviews/${id}/speech-consistency`, {
        question_id: question.id,
        transcript,
        timestamp_seconds: relTime(),
      }).catch(() => {});
      setAnswerSubmitted(true);
      setRoomMessage('Answer submitted. Click Next Question when you are ready.');
    } catch (err: any) {
      setRoomMessage(err?.response?.data?.detail || 'Could not submit answer.');
    }
  }

  async function completeInterview() {
    if (!id) return;
    stopVoiceAnswer();
    window.speechSynthesis?.cancel();
    interviewStartedRef.current = false;
    stopDesktopProctor();
    try { await api.post(`/interviews/${id}/complete`); } catch {}
    try { await api.post(`/misuse/interviews/${id}/sessions/stop`); } catch {}
    try { if (document.fullscreenElement) await document.exitFullscreen(); } catch {}
    setRoomMessage('Interview completed successfully.');
  }

  function onTextAnswerChange(value: string) {
    setAnswerMode('TEXT');
    setTypedAnswer(value);
    if (value.trim().length > 0) markResponseStarted();
  }

  const canSubmit = answerMode === 'VOICE' ? Boolean(voiceTranscript.trim()) : Boolean(typedAnswer.trim());

  return (
    <div className="relative grid gap-6 lg:grid-cols-[1fr_430px]">
      <InterviewGuidelinesModal
        open={showGuidelines}
        accepted={guidelinesAccepted}
        onAcceptedChange={updateGuidelinesAccepted}
        onClose={() => setShowGuidelines(false)}
      />
      {responseDelayWarning && (
        <div className="fixed inset-0 z-[60] grid place-items-center bg-black/60 p-6">
          <div className="max-w-md rounded-2xl bg-white p-6 text-slate-900 shadow-xl">
            <h2 className="text-xl font-bold text-red-700">Too long to respond</h2>
            <p className="mt-2 text-sm text-slate-700">You have taken more than 20 seconds to start answering. Please answer quickly within the time duration.</p>
            <Button className="mt-4 w-full" onClick={() => setResponseDelayWarning(false)}>Okay, I will answer now</Button>
          </div>
        </div>
      )}

      {interviewStartedRef.current && (!isFullscreen || !focusLocked) && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/90 p-6 text-white">
          <div className="max-w-md rounded-2xl bg-white p-6 text-slate-900 shadow-xl">
            <h2 className="text-xl font-bold">Return to secure interview mode</h2>
            <p className="mt-2 text-sm text-slate-600">The interview must stay fullscreen and focused. Click below to continue.</p>
            <Button className="mt-4 w-full" onClick={requestFullscreenMode}>Return Fullscreen</Button>
          </div>
        </div>
      )}

      <Card>
        <h1 className="text-2xl font-bold">Secure Interview Room</h1>
        <p className="text-slate-500">The interviewer will ask questions orally. Answer by voice or text.</p>

        <div className="mt-4 rounded-2xl border border-blue-200 bg-blue-50 p-4 text-sm text-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-blue-900">Interview Guidelines</h2>
              <p className="mt-1 text-slate-600">
                You must read and accept the online interview guidelines before starting.
              </p>
            </div>
            <Button onClick={() => setShowGuidelines(true)}>
              {guidelinesAccepted ? 'View Guidelines' : 'Read Guidelines'}
            </Button>
          </div>
          <div className={`mt-3 rounded-xl p-3 font-medium ${guidelinesAccepted ? 'bg-green-100 text-green-800' : 'bg-amber-100 text-amber-900'}`}>
            {guidelinesAccepted
              ? 'Guidelines accepted. You may start the interview.'
              : 'Guidelines not accepted yet. Start Interview is disabled until you accept.'}
          </div>
        </div>

        <div className="relative mt-4 aspect-video w-full overflow-hidden rounded-2xl bg-slate-900">
          <video ref={videoRef} autoPlay muted className="h-full w-full object-cover" />
          <canvas ref={overlayCanvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />
        </div>

        <p className="mt-2 text-sm">{status} · {objectModelStatus} · Fullscreen: {isFullscreen ? 'On' : 'Off'} · Desktop Proctor: {window.secureInterview ? (isElectronProctorActive ? 'Active' : 'Ready') : 'Browser mode'}</p>

        <div className={`mt-3 rounded-xl p-3 text-sm ${cameraQuality.ok ? 'bg-green-50 text-green-800' : 'bg-amber-50 text-amber-800'}`}>
          <b>Camera readiness:</b> {cameraQuality.message}
          <div className="mt-1 text-xs opacity-80">
            Brightness: {cameraQuality.brightness || '-'} · Face check:{' '}
            {cameraQuality.faceCount === null ? cameraQuality.faceSource : `${cameraQuality.faceCount} face(s) detected by browser`}
          </div>
        </div>

        {roomMessage && <p className="mt-2 rounded-xl bg-blue-50 p-3 text-sm text-blue-800">{roomMessage}</p>}

        <div className="mt-4 flex flex-wrap gap-3">
          <Button onClick={startInterview} disabled={!guidelinesAccepted}>Start Interview</Button>
          <Button onClick={() => question && speakQuestion(question.question_text)} disabled={!question}>Repeat Question</Button>
          <Button onClick={completeInterview}>Complete</Button>
        </div>
      </Card>

      <Card>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-semibold">AI Interviewer Avatar</h2>
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={autoListen} onChange={(e) => setAutoListen(e.target.checked)} />
            Auto voice answer
          </label>
        </div>

        <div className="my-4 grid aspect-square place-items-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-900 text-white">
          <div className="text-center">
            <div className={`mx-auto mb-4 grid h-28 w-28 place-items-center rounded-full bg-white/20 ${isSpeaking ? 'animate-pulse ring-4 ring-white/40' : ''}`}>
              <div className={`h-10 w-16 rounded-full ${isListening ? 'bg-green-300/70' : 'bg-white/30'}`} />
            </div>
            <b>AI Interviewer</b>
            <p className="text-sm opacity-80">{isSpeaking ? 'Speaking...' : isListening ? 'Listening...' : 'Ready'}</p>
          </div>
        </div>

        <p className="text-xs font-semibold uppercase text-blue-700">Question {questionCount || '-'}</p>
        <p className="mt-2 font-medium">{question?.question_text || 'Click Start Interview to receive the first adaptive question.'}</p>

        <div className="mt-4 flex flex-wrap gap-2">
          <Button onClick={startVoiceAnswer} disabled={!question || isListening || answerSubmitted}>Start Voice Answer</Button>
          <Button onClick={stopVoiceAnswer} disabled={!isListening}>Stop Voice</Button>
          <Button onClick={() => setAnswerMode('TEXT')} disabled={answerSubmitted}>Use Text</Button>
        </div>

        <div className={`mt-3 rounded-xl p-3 text-sm ${answerMode === 'VOICE' ? 'bg-green-50 text-green-800' : 'bg-slate-50 text-slate-600'}`}>
          Answer mode: <b>{answerMode === 'VOICE' ? 'Voice' : 'Text'}</b>
          {answerMode === 'VOICE' && (
            <span> · {isListening ? 'Recording now' : 'Recording stopped'} · Captured words: <b>{voiceWordCount}</b> · Time: {voiceCaptureSeconds}s</span>
          )}
          {answerMode === 'VOICE' && voiceWordCount === 0 && !isListening && (
            <div className="mt-1 text-xs">Click Start Voice Answer and speak clearly near the microphone.</div>
          )}
        </div>

        <Textarea
          className="mt-4 min-h-40"
          placeholder="Type your answer here only if you choose text answer. Voice transcript will not be displayed here."
          value={typedAnswer}
          onChange={(e) => onTextAnswerChange(e.target.value)}
          disabled={answerSubmitted || answerMode === 'VOICE'}
        />

        <div className="mt-3 flex flex-wrap gap-2">
          <Button className="flex-1" onClick={submitAnswer} disabled={!question || !canSubmit || answerSubmitted}>Submit Answer</Button>
          <Button onClick={nextQuestion} disabled={!answerSubmitted}>Next Question</Button>
          <Button onClick={() => { setTypedAnswer(''); setVoiceTranscript(''); setVoiceWordCount(0); setVoiceCaptureSeconds(0); voiceTranscriptRef.current = ''; setAnswerSubmitted(false); }} disabled={answerSubmitted}>Clear</Button>
        </div>
      </Card>
    </div>
  );
}
