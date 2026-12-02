class TranscriptionService:
    name = "whisper_transcription"
    version = "1.0.0"

    def health(self) -> dict:
        return {"status": "ok", "engine": "OpenAI Whisper with text fallback"}

    def transcribe(self, audio_path: str) -> str:
        try:
            import whisper
            model = whisper.load_model("base")
            result = model.transcribe(audio_path)
            return result.get("text", "").strip()
        except Exception:
            return ""
