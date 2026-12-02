from dataclasses import dataclass
from app.core.config import get_settings


@dataclass
class AvatarQuestionAsset:
    avatar_asset_url: str | None
    tts_audio_url: str | None
    provider: str


class AvatarService:
    name = "avatar_tts"
    version = "1.0.0"

    def health(self) -> dict:
        return {"status": "ok", "provider": get_settings().avatar_provider}

    def render_question(self, question_text: str) -> AvatarQuestionAsset:
        settings = get_settings()
        provider = settings.avatar_provider.lower()
        # Production adapters should call Azure AI Avatar, HeyGen, D-ID, Azure Speech, or ElevenLabs here.
        # Return signed URLs to generated avatar video/audio assets.
        if provider in {"azure", "heygen", "did", "elevenlabs"}:
            return AvatarQuestionAsset(None, None, provider)
        return AvatarQuestionAsset(
            avatar_asset_url=None,
            tts_audio_url=f"data:text/plain;charset=utf-8,{question_text[:500]}",
            provider="local-fallback",
        )
