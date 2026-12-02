from dataclasses import dataclass


@dataclass
class AudioAnalysisResult:
    score: float
    confidence: float
    tone: float
    speech_rate: float
    features: dict


class AudioAnalysisService:
    name = "audio_analysis"
    version = "1.0.0"

    def health(self) -> dict:
        return {"status": "ok", "formula": "Confidence*.40 + Tone*.30 + SpeechRate*.30"}

    def analyze(self, audio_path: str | None, transcript: str, duration_seconds: float) -> AudioAnalysisResult:
        syllables = self._estimate_syllables(transcript)
        syllables_per_second = syllables / max(duration_seconds, 1)
        rms = 0.04
        pitch_std = 35.0
        pause_count = 0
        if audio_path:
            try:
                import librosa, numpy as np
                y, sr = librosa.load(audio_path, sr=None)
                rms = float(librosa.feature.rms(y=y).mean())
                pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
                pitch_vals = pitches[magnitudes > magnitudes.mean()]
                pitch_std = float(np.std(pitch_vals)) if pitch_vals.size else 0.0
                intervals = librosa.effects.split(y, top_db=30)
                pause_count = max(0, len(intervals) - 1)
            except Exception:
                pass
        speech_rate_score = 100 if 3 <= syllables_per_second <= 5 else max(20, 100 - abs(syllables_per_second - 4) * 25)
        tone = 100 if 20 <= pitch_std <= 60 else max(35, 100 - abs(pitch_std - 40) * 1.2)
        confidence = min(100, max(10, rms * 1200))
        if pause_count > 8:
            confidence -= min(30, pause_count * 2)
        confidence = max(0, confidence)
        score = round(confidence * 0.40 + tone * 0.30 + speech_rate_score * 0.30, 2)
        return AudioAnalysisResult(score, round(confidence,2), round(tone,2), round(speech_rate_score,2), {
            "syllables_per_second": round(syllables_per_second, 2),
            "pitch_std_hz": round(pitch_std, 2),
            "rms_energy": round(rms, 5),
            "pause_count": pause_count,
            "optimal_syllables_per_second": [3, 5],
            "optimal_pitch_std_hz": [20, 60],
        })

    def _estimate_syllables(self, text: str) -> int:
        vowels = "aeiouy"
        count = 0
        for word in text.lower().split():
            prev = False
            for ch in word:
                is_vowel = ch in vowels
                if is_vowel and not prev:
                    count += 1
                prev = is_vowel
        return max(count, len(text.split()))
