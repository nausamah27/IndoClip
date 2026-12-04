from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class WordTiming(BaseModel):
    word: str = Field(description="Kata")
    start: float = Field(description="Waktu mulai dalam detik")
    end: float = Field(description="Waktu selesai dalam detik")
    probability: Optional[float] = Field(default=1.0, description="Confidence score")

class ViralityBreakdown(BaseModel):
    hook_score: int = Field(default=85, description="Skor daya pikat 3 detik pertama (1-100)")
    flow_score: int = Field(default=85, description="Skor kelancaran alur dan punchline (1-100)")
    engagement_score: int = Field(default=85, description="Skor potensi share, komentar, replay (1-100)")

class AudioPeak(BaseModel):
    timestamp: float
    intensity: float

class CuratedClip(BaseModel):
    title: str = Field(description="Judul deskriptif dan clickbait positif khas kreator Indonesia")
    hook_banner: str = Field(description="Teks pancingan maksimal 5 kata HURUF KAPITAL untuk 3 detik pertama")
    hook_text: Optional[str] = Field(default=None, description="Kalimat pembuka hook 0-3 detik")
    virality_score: int = Field(description="Skor total viralitas konten (1-100)")
    score_breakdown: ViralityBreakdown = Field(description="Rincian skor hook, alur cerita, dan potensi interaksi")
    category: str = Field(description="Kategori klip: 'Hot Take', 'Storytelling', 'Tips Daging', atau 'Komedi/Emosi'")
    reason: Optional[str] = Field(default=None, description="Alasan kurasi momen viral")
    start_time: float = Field(description="Detik mulai klip (tepat pada jeda napas, jangan potong kata)")
    end_time: float = Field(description="Detik selesai klip (durasi ideal 28-58 detik)")
    teaser_hook_start: Optional[float] = Field(default=None, description="Timestamp mulai segmen teaser klimaks (2.5-4.0 detik) dari pertengahan/akhir klip")
    teaser_hook_end: Optional[float] = Field(default=None, description="Timestamp selesai segmen teaser klimaks (di dalam rentang klip)")
    corrected_words: List[WordTiming] = Field(description="Kata-kata dengan perbaikan ejaan slang/gaul Indonesia tanpa mengubah timestamp")
    social_caption: str = Field(description="Caption siap posting dan hashtag viral TikTok/Shorts")

class CurationResponse(BaseModel):
    clips: List[CuratedClip] = Field(description="Daftar 3-6 klip viral terbaik")

class ProcessRequest(BaseModel):
    youtube_url: str = Field(description="URL video YouTube yang ingin diproses")
    topic_focus: Optional[str] = Field(default=None, description="Fokus topik atau kata kunci kustom dari user (opsional)")
    gemini_api_key: Optional[str] = Field(default=None, description="API Key Google Gemini (opsional)")
    mistral_api_key: Optional[str] = Field(default=None, description="API Key Mistral AI (opsional)")
    groq_api_key: Optional[str] = Field(default=None, description="API Key GroqCloud (opsional)")
    layout_mode: str = Field(default="AUTO", description="Mode layout: 'AUTO', 'PODCAST', 'GAMING', 'SOLO'")
    aspect_ratio: str = Field(default="9:16", description="Aspek rasio video klip: '9:16' (Vertikal Shorts/Reels/TikTok) atau '16:9' (Horizontal YouTube Landscape)")
    subtitle_color: str = Field(default="OPUS_GREEN", description="Warna highlight subtitle: 'OPUS_GREEN', 'SALMON_PINK', 'CYBER_YELLOW'")
    subtitle_style: str = Field(default="hormozi", description="Preset gaya subtitle: 'hormozi', 'minimal', atau 'none'")
    language: str = Field(default="id", description="Bahasa transkripsi ('id' atau 'auto')")
    min_clip_duration: int = Field(default=28, description="Durasi minimal klip dalam detik (default: 28)")
    max_clip_duration: int = Field(default=58, description="Durasi maksimal klip dalam detik (default: 58)")

class ReRenderSubtitleRequest(BaseModel):
    job_id: str
    clip_id: str
    subtitle_color: str = Field(default="OPUS_GREEN", description="Warna highlight subtitle")
    subtitle_style: str = Field(default="hormozi", description="Preset gaya subtitle: 'hormozi', 'minimal', atau 'none'")
    hook_banner: Optional[str] = Field(default=None, description="Teks hook banner jika ingin diperbarui")
    edited_words: Optional[List[WordTiming]] = Field(default=None, description="Daftar kata yang telah diedit")
    edited_text: Optional[str] = Field(default=None, description="Alternatif teks lengkap jika diedit per kalimat")

class ReRenderClipRequest(BaseModel):
    job_id: str = Field(description="ID job aktif atau tersimpan")
    clip_index: int = Field(description="Nomor urut klip (1-based index)")
    start_time: float = Field(description="Waktu mulai baru dalam detik")
    end_time: float = Field(description="Waktu selesai baru dalam detik")
    hook_banner: Optional[str] = Field(default=None, description="Teks hook banner atas")
    subtitle_style: str = Field(default="hormozi", description="Preset gaya subtitle: 'hormozi', 'minimal', 'none'")
    subtitle_color: Optional[str] = Field(default="OPUS_GREEN", description="Warna highlight subtitle untuk preset hormozi")
    corrected_words: List[WordTiming] = Field(description="Daftar kata transkrip yang telah diedit user")

class CookiesUploadRequest(BaseModel):
    cookies_content: str = Field(description="Isi file cookies.txt format Netscape HTTP Cookie File")

class ClipResultItem(BaseModel):
    clip_id: str
    index: int
    title: str
    hook_banner: str
    virality_score: int
    score_breakdown: ViralityBreakdown
    category: str
    start_time: float
    end_time: float
    duration: float
    teaser_hook_start: Optional[float] = None
    teaser_hook_end: Optional[float] = None
    teaser_duration: float = 0.0
    orig_start_time: Optional[float] = None
    orig_end_time: Optional[float] = None
    subtitle_style: str = "hormozi"
    subtitle_color: str = "OPUS_GREEN"
    aspect_ratio: str = "9:16"
    corrected_words: List[WordTiming]
    social_caption: str
    video_url: str
    thumbnail_url: Optional[str] = None
    reframed_video_path: Optional[str] = None
    composed_video_path: Optional[str] = None
    peaks_in_clip: List[float] = Field(default_factory=list)

class JobState(BaseModel):
    job_id: str
    status: str = "PENDING"  # PENDING, PROCESSING, COMPLETED, FAILED
    current_stage: str = "INIT"
    progress: int = 0
    message: str = "Inisialisasi antrean..."
    youtube_url: str = ""
    topic_focus: Optional[str] = None
    layout_mode: str = "AUTO"
    aspect_ratio: str = "9:16"
    subtitle_color: str = "OPUS_GREEN"
    subtitle_style: str = "hormozi"
    video_title: str = ""
    duration: float = 0.0
    clips: List[ClipResultItem] = Field(default_factory=list)
    audio_peaks_count: int = 0
    error: Optional[str] = None
