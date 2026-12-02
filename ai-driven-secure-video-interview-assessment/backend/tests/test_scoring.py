from app.services.text_analysis import TextAnalysisService
from app.services.audio_analysis import AudioAnalysisService
from app.services.video_analysis import VideoAnalysisService
from app.services.multimodal_inference import MultimodalInferenceService

def test_late_fusion_smoke():
    text = TextAnalysisService().analyze('Explain FastAPI', 'I implemented a FastAPI project for example with JWT authentication and PostgreSQL APIs.', duration_seconds=30)
    audio = AudioAnalysisService().analyze(None, 'hello world this is a clear response', 10)
    video = VideoAnalysisService().analyze(None)
    fused = MultimodalInferenceService().late_fusion(text, audio, video)
    assert 0 <= fused.performance_score <= 100
