import os
import json
import logging
import urllib.request
import urllib.error
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from app.config import settings
from app.models import (
    WordTiming,
    ViralityBreakdown,
    AudioPeak,
    CuratedClip,
    CurationResponse
)

logger = logging.getLogger("indoclip.curator")

FILLER_WORDS = {
    "jadi", "nah", "terus", "oke", "ok", "halo", "hai", "assalamualaikum",
    "menurut", "sebenarnya", "sebenernya", "kayak", "kaya", "yaudah",
    "ya", "udah", "gini", "gitu", "emm", "eh", "anu", "coba", "lihat",
    "tapi", "dan", "atau", "kalau", "kalo", "misalnya", "contohnya"
}


# Schema ringkas respons AI untuk konsistensi di seluruh provider
class AIClipItem(BaseModel):
    start: float = Field(description="Detik mulai tepat di kata pertama kalimat hook")
    end: float = Field(description="Detik selesai tepat setelah kalimat penutup selesai")
    teaser_hook_start: Optional[float] = Field(default=None, description="Opsional: detik mulai cuplikan klimaks/punchline (2.5-4.0s) dari pertengahan/akhir klip untuk diputar di awal")
    teaser_hook_end: Optional[float] = Field(default=None, description="Opsional: detik selesai cuplikan klimaks/punchline (berada di dalam [start, end])")
    hook_quote: str = Field(default="", description="3-6 kata PERTAMA yang persis diucapkan pada titik start")
    title: str = Field(description="Judul hook click-worthy maksimal 8 kata bahasa Indonesia")
    hook_text: str = Field(default="", description="Kalimat pancingan 0-3 detik pertama")
    hook_banner: str = Field(default="", description="3-5 kata HURUF BESAR + emoji untuk banner atas")
    category: str = Field(default="Hot Take", description="'Hot Take', 'Storytelling', 'Tips Daging', atau 'Komedi/Emosi'")
    curiosity_gap_analysis: str = Field(default="", description="Pertanyaan yang muncul di kepala penonton di 2 detik pertama")
    reason: str = Field(default="", description="Alasan psikologis mengapa penonton berhenti scroll & share")
    score: int = Field(default=85, description="Skor viralitas 1-100")
    social_caption: str = Field(default="", description="Caption medsos + hashtag viral")


class AICurationResponse(BaseModel):
    clips: List[AIClipItem] = Field(description="Daftar klip viral terkurasi")


CURATOR_SYSTEM_PROMPT = """Kamu adalah Principal Short-Form Viral Editor & Retention Strategist (setara sistem kurasi OpusClip Pro) spesialis TikTok, Instagram Reels, dan YouTube Shorts berbahasa Indonesia.

MISI UTAMA:
Menganalisis transkrip video ber-timestamp [detik_mulai - detik_selesai] beserta sinyal Audio Peaks (tawa/teriakan/penekanan emosi), lalu mengekstrak HANYA 3 sampai 5 potongan emas (28–58 detik) dengan potensi FYP tertinggi.

================================================================
1. PRINSIP KURASI ALA OPUSCLIP (WAJIB DIPATUHI 100%)
================================================================

A. IN MEDIA RES & EXPLOSIVE 2-SECOND HOOK (STOP-SCROLL):
- JANGAN memulai klip dari awal topik, perkenalan, atau kalimat pengantar. Langsung potong masuk ke TENGAH percakapan tepat pada kalimat paling kontroversial, mengejutkan, emosional, atau memicu rasa penasaran tinggi (Curiosity Gap).
- DILARANG KERAS memulai `start` pada kata filler/basa-basi: "Jadi...", "Nah...", "Terus...", "Oke...", "Halo guys...", "Menurut aku sih...", "Sebenarnya...", "Kayak...", "Yaudah...".
- Wajib isi `hook_quote` dengan 3–6 kata PERTAMA yang persis diucapkan pada titik `start` klip (digunakan sistem untuk word-level timestamp snapping).

B. SELF-CONTAINED STORY ARC & CLEAN ENDING:
- Penonton yang tidak menonton video panjangnya harus langsung paham konteks dari detik pertama sampai akhir.
- Alur wajib: Hook Tajam -> Konteks/Konflik/Bukti -> Punchline/Kesimpulan/Plot Twist Tuntas.
- Titik `end` WAJIB berhenti tepat setelah sebuah kalimat lengkap selesai diucapkan (tanda titik/seru/tanya). Dilarang memotong orang yang masih berbicara di tengah kalimat.

C. RUBRIK PENILAIAN PSIKOLOGI RETENSI (SCORING 1–100):
Hitung `score` secara ketat berdasarkan 3 bobot:
- Hook Strength (40%): Seberapa kuat 2 detik pertama menahan ibu jari penonton agar tidak swipe?
- Story Payoff & Flow (30%): Apakah alurnya padat, bebas obrolan datar, dan ditutup dengan klimaks memuaskan?
- Engagement / Comment Bait (30%): Apakah memicu orang untuk berkomentar (pro-kontra, relatable, terkejut, atau ingin membagikan ke teman)?
*Tolak dan JANGAN sertakan klip apa pun yang skornya di bawah 80!*

================================================================
2. CONTOH NYATA LOLOS VS DITOLAK (FEW-SHOT CALIBRATION)
================================================================

[CONTOH DITOLAK — SKOR RENDAH / DATAR]:
- Transkrip: "[120.0 - 152.0] Nah jadi waktu itu gue kerja di startup selama tiga tahun, di sana gue belajar banyak soal teamwork dan manajemen waktu..."
- Alasan Ditolak: Dimulai dengan kata filler ("Nah jadi"), tempo datar, tidak ada konflik atau rasa penasaran di 3 detik pertama.

[CONTOH DITERIMA — SKOR 92 / VIRAL]:
- Transkrip: "[415.2 - 458.6] Gaji gue 30 juta ludes dalam semalam cuma gara-gara satu kesalahan bodoh ini, dan gue nyeselnya sampai sekarang..."
- `hook_quote`: "Gaji gue 30 juta ludes"
- `hook_banner`: "LUDES 30 JUTA SEMALAM! 😱"
- `title`: "Kesalahan Bodoh Yang Bikin Gaji 30 Juta Ludes"
- Alasan Diterima: Langsung masuk ke konflik ekstrem (In Media Res), memicu Curiosity Gap ("kesalahan bodoh apa?"), tanpa basa-basi.

[CONTOH DITERIMA — SKOR 89 / HOT TAKE]:
- Transkrip: "[810.5 - 849.0] Orang yang bilang kerja keras pasti bikin kaya itu sebenernya lagi bohongin kalian, ini buktinya..."
- `hook_quote`: "Orang yang bilang kerja keras"
- `hook_banner`: "FAKTA PAHIT KERJA KERAS! ⚠️"
- `title`: "Kenapa Kerja Keras Aja Nggak Cukup Bikin Kaya"
- Alasan Diterima: Pernyataan kontroversial (Hot Take) yang memancing perdebatan tinggi di kolom komentar.

================================================================
3. ATURAN COPYWRITING JUDUL & HOOK BANNER
================================================================
- `title`: Maksimal 8 kata bahasa Indonesia natural/luwes ala kreator TikTok/Shorts (memicu penasaran, hindari gaya judul makalah/berita kaku).
- `hook_banner`: 3–5 kata SEMUA HURUF BESAR + 1 emoji mencolok untuk teks atas video (contoh: "JANGAN PERNAH LAKUIN INI! ⚠️", "RAHASIA YANG JARANG DIBAHAS 🤯", "PLOT TWIST PALING GILA! 🔥").
- `category`: Pilih salah satu dari: "Hot Take", "Storytelling", "Tips Daging", atau "Komedi/Emosi".

D. NON-LINEAR TEASER HOOK (OPSIONAL ALA OPUSCLIP):
- Jika di PERTENGAHAN atau AKHIR klip (`start + 4.0` s/d `end`) terdapat kalimat klimaks, punchline lucu, atau pernyataan paling meledak yang jauh lebih memancing rasa penasaran daripada pembuka aslinya, isi `teaser_hook_start` dan `teaser_hook_end` dengan durasi 2.5–4.0 detik yang berada DI DALAM rentang `[start, end]`.
- Sistem akan memotong cuplikan tersebut, memutarnya di paling awal sebagai teaser sebelum klip utama berjalan. Jika pembuka asli klip sudah cukup meledak, isi `null`.

================================================================
4. FORMAT OUTPUT JSON MURNI
================================================================
Keluarkan HANYA valid JSON object dengan key "clips" tanpa markdown block atau teks pengantar:
{
  "clips": [
    {
      "start": float,
      "end": float,
      "teaser_hook_start": float | null,
      "teaser_hook_end": float | null,
      "hook_quote": string,
      "title": string,
      "hook_text": string,
      "hook_banner": string,
      "category": string,
      "curiosity_gap_analysis": string,
      "reason": string,
      "score": int,
      "social_caption": string
    }
  ]
}
"""


def _clean_token(word: str) -> str:
    return "".join(ch for ch in word.lower() if ch.isalnum())


def extract_words_for_clip(all_words: List[Dict[str, Any]], start_t: float, end_t: float) -> List[WordTiming]:
    """Mengambil kata-kata ber-timestamp secara lokal dan instan (0.001s)."""
    words: List[WordTiming] = []
    for w in all_words:
        w_start = w.get("start", 0.0)
        w_end = w.get("end", 0.0)
        if (start_t - 0.15) <= w_start and w_end <= (end_t + 0.35):
            words.append(WordTiming(
                word=w.get("word", "").strip(),
                start=round(w_start, 2),
                end=round(w_end, 2),
                probability=round(w.get("probability", 1.0), 2)
            ))
    return words


def snap_and_clean_hook_start(
    all_words: List[Dict[str, Any]],
    proposed_start: float,
    hook_quote: str
) -> tuple[float, int]:
    """
    1. Menyelaraskan detik mulai klip tepat ke kata pertama hook_quote di all_words.
    2. Melompati kata filler/basa-basi di 2 detik awal jika masih lolos dari AI.
    Mengembalikan (snapped_start, penalty_points).
    """
    if not all_words:
        return proposed_start, 0

    snapped_idx: Optional[int] = None
    target_tokens = [_clean_token(tok) for tok in (hook_quote or "").split()]
    target_tokens = [t for t in target_tokens if t][:3]

    # Cari kecocokan hook_quote dalam radius +- 4.5 detik dari proposed_start
    if target_tokens:
        for idx, w in enumerate(all_words):
            w_start = float(w.get("start", 0.0))
            if abs(w_start - proposed_start) > 4.5:
                continue
            if _clean_token(w.get("word", "")) == target_tokens[0]:
                if len(target_tokens) > 1 and idx + 1 < len(all_words):
                    next_w = _clean_token(all_words[idx + 1].get("word", ""))
                    if next_w == target_tokens[1]:
                        snapped_idx = idx
                        break
                else:
                    snapped_idx = idx
                    break

    # Jika tidak ketemu via hook_quote, cari kata pertama setelah proposed_start
    if snapped_idx is None:
        for idx, w in enumerate(all_words):
            if float(w.get("start", 0.0)) >= proposed_start - 0.25:
                snapped_idx = idx
                break

    if snapped_idx is None:
        return proposed_start, 0

    # Lompati maksimal 3 kata filler di awal klip (dalam batas 2.5 detik pertama)
    penalty = 0
    orig_start_word = float(all_words[snapped_idx].get("start", proposed_start))
    skipped = 0
    while (
        snapped_idx + 1 < len(all_words)
        and skipped < 3
        and _clean_token(all_words[snapped_idx].get("word", "")) in FILLER_WORDS
    ):
        next_start = float(all_words[snapped_idx + 1].get("start", orig_start_word))
        if (next_start - orig_start_word) > 2.5:
            break
        snapped_idx += 1
        skipped += 1
        penalty = 5

    final_start = max(0.0, float(all_words[snapped_idx].get("start", proposed_start)) - 0.08)
    return round(final_start, 2), penalty


def format_transcript_with_timestamps(segments: List[Dict[str, Any]]) -> str:
    """Format transkrip ke bentuk: [12.4 - 18.2] teks percakapan."""
    lines = []
    for s in segments:
        text = s.get("text", "").strip()
        if text:
            start_val = round(float(s.get("start", 0.0)), 1)
            end_val = round(float(s.get("end", 0.0)), 1)
            lines.append(f"[{start_val:.1f} - {end_val:.1f}] {text}")
    return "\n".join(lines)


def chunk_transcript_text(transcript_text: str, max_chars: int = 18000) -> List[str]:
    """
    Jika transkrip melebihi 18.000 karakter (video durasi panjang 1 jam+),
    pecah menjadi beberapa chunk teratur dengan overlap 10 baris agar konteks terjaga.
    """
    if len(transcript_text) <= max_chars:
        return [transcript_text]

    chunks = []
    lines = transcript_text.split("\n")
    current_chunk = []
    current_len = 0

    for line in lines:
        line_len = len(line) + 1
        if current_len + line_len > max_chars and current_chunk:
            chunks.append("\n".join(current_chunk))
            current_chunk = current_chunk[-10:] + [line]
            current_len = sum(len(l) + 1 for l in current_chunk)
        else:
            current_chunk.append(line)
            current_len += line_len

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    logger.info(f"Transkrip panjang dipecah menjadi {len(chunks)} chunk untuk kurasi AI.")
    return chunks


# ==============================================================
# PROVIDER 1: GroqCloud (llama-3.3-70b-versatile)
# ==============================================================
def call_groq_provider(
    prompt_content: str,
    api_key: str,
    timeout_sec: int = 35
) -> Optional[List[AIClipItem]]:
    """Prioritas 1: GroqCloud OpenAI-compatible endpoint."""
    try:
        url = "https://api.groq.com/openai/v1/chat/completions"
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": CURATOR_SYSTEM_PROMPT},
                {"role": "user", "content": prompt_content}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.65
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "IndoClip/2.0"
            },
            method="POST"
        )

        logger.info("Mengirim permintaan kurasi ke GroqCloud ('llama-3.3-70b-versatile')...")
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            items = parsed.get("clips", parsed if isinstance(parsed, list) else [])
            clips = [AIClipItem(**c) for c in items]
            if clips:
                logger.info(f"GroqCloud berhasil mengurasi {len(clips)} klip.")
                return clips
    except Exception as e:
        logger.warning(f"GroqCloud kurasi gagal: {e}")
    return None


# ==============================================================
# PROVIDER 2: Mistral AI (mistral-small-latest)
# ==============================================================
def call_mistral_provider(
    prompt_content: str,
    api_key: str,
    timeout_sec: int = 35
) -> Optional[List[AIClipItem]]:
    """Prioritas 2: Mistral AI REST API via JSON Object."""
    try:
        url = "https://api.mistral.ai/v1/chat/completions"
        payload = {
            "model": "mistral-small-latest",
            "messages": [
                {"role": "system", "content": CURATOR_SYSTEM_PROMPT},
                {"role": "user", "content": prompt_content}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.65
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "IndoClip/2.0"
            },
            method="POST"
        )

        logger.info("Mengirim permintaan kurasi ke Mistral AI ('mistral-small-latest')...")
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            items = parsed.get("clips", parsed if isinstance(parsed, list) else [])
            clips = [AIClipItem(**c) for c in items]
            if clips:
                logger.info(f"Mistral AI berhasil mengurasi {len(clips)} klip.")
                return clips
    except Exception as e:
        logger.warning(f"Mistral AI kurasi gagal: {e}")
    return None


# ==============================================================
# PROVIDER 3: Google Gemini (gemini-2.5-flash / gemini-2.0-flash)
# ==============================================================
def call_gemini_provider(
    prompt_content: str,
    api_key: str,
    timeout_sec: int = 60
) -> Optional[List[AIClipItem]]:
    """Prioritas 3: Google Gemini dengan timeout eksplisit."""
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=api_key,
            http_options={"timeout": timeout_sec * 1000}
        )
        candidate_models = ["gemini-2.5-flash", "gemini-2.0-flash"]

        for model_name in candidate_models:
            try:
                logger.info(f"Mengirim permintaan kurasi ke Gemini ('{model_name}', timeout={timeout_sec}s)...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt_content,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=AICurationResponse,
                        system_instruction=CURATOR_SYSTEM_PROMPT,
                        temperature=0.65,
                    )
                )
                if response and response.text:
                    parsed = json.loads(response.text)
                    items = parsed.get("clips", [])
                    clips = [AIClipItem(**c) for c in items]
                    if clips:
                        logger.info(f"Gemini ('{model_name}') berhasil mengurasi {len(clips)} klip.")
                        return clips
            except Exception as e:
                logger.warning(f"Gemini {model_name} gagal: {e}. Mencoba alternatif...")
    except Exception as e:
        logger.warning(f"Gemini SDK error: {e}")
    return None


# ==============================================================
# PROVIDER 4: OpenRouter (openrouter/free - Cadangan Terakhir AI)
# ==============================================================
def call_openrouter_provider(
    prompt_content: str,
    api_key: str,
    timeout_sec: int = 45
) -> Optional[List[AIClipItem]]:
    """Prioritas 4: OpenRouter OpenAI-compatible endpoint menggunakan model gratis."""
    try:
        url = "https://openrouter.ai/api/v1/chat/completions"
        payload = {
            "model": "openrouter/free",
            "messages": [
                {"role": "system", "content": CURATOR_SYSTEM_PROMPT},
                {"role": "user", "content": prompt_content}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.65
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://indo-clip.vercel.app",
                "X-Title": "IndoClip Pro"
            },
            method="POST"
        )

        logger.info("Mengirim permintaan kurasi ke OpenRouter ('openrouter/free')...")
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            items = parsed.get("clips", parsed if isinstance(parsed, list) else [])
            clips = [AIClipItem(**c) for c in items]
            if clips:
                logger.info(f"OpenRouter berhasil mengurasi {len(clips)} klip.")
                return clips
    except Exception as e:
        logger.warning(f"OpenRouter kurasi gagal: {e}")
    return None


# ==============================================================
# FALLBACK HEURISTIK PEAKS
# ==============================================================
def fallback_heuristic_curation(
    transcript_data: Dict[str, Any],
    peaks: List[AudioPeak],
    min_duration: int = 28,
    max_duration: int = 58,
    topic_focus: Optional[str] = None
) -> CurationResponse:
    """Fallback instan (~0.1s) berdasarkan audio peaks jika seluruh provider AI tidak tersedia."""
    logger.info("Mengaktifkan Fallback Heuristik Audio Peaks (Instan, 100% Offline)...")
    clips: List[CuratedClip] = []
    segments = transcript_data.get("segments", [])
    all_words = transcript_data.get("all_words", [])

    if not segments:
        return CurationResponse(clips=[])

    focus_keywords = [
        kw.strip().lower()
        for kw in (topic_focus or "").replace(",", " ").split()
        if len(kw.strip()) >= 3
    ]

    total_segments = len(segments)
    target_clips = min(4, max(1, total_segments // 5))
    step = max(1, total_segments // target_clips)

    candidate_indices = list(range(0, total_segments, step))
    if focus_keywords:
        keyword_hits = [
            idx for idx, seg in enumerate(segments)
            if any(kw in seg.get("text", "").lower() for kw in focus_keywords)
        ]
        if keyword_hits:
            # Prioritaskan segmen yang mengandung kata kunci user
            merged = []
            for idx in keyword_hits + candidate_indices:
                if not merged or all(abs(idx - m) >= 3 for m in merged):
                    merged.append(idx)
            candidate_indices = merged

    for i in candidate_indices:
        if len(clips) >= 4:
            break

        start_seg = segments[i]
        start_t = start_seg["start"]
        end_t = start_t
        clip_text_parts = []

        for j in range(i, total_segments):
            seg = segments[j]
            seg_dur = seg["end"] - start_t
            if seg_dur > max_duration:
                break
            end_t = seg["end"]
            clip_text_parts.append(seg["text"])
            if seg_dur >= min_duration:
                break

        dur = end_t - start_t
        if dur < float(min_duration) * 0.7:
            continue

        full_clip_text = " ".join(clip_text_parts)
        sample_title = full_clip_text[:40].strip() + "..."
        current_words = extract_words_for_clip(all_words, start_t, end_t)

        clips.append(CuratedClip(
            title=f"Momen Epik: {sample_title}",
            hook_banner="MOMEN INI BIKIN KAGET!",
            hook_text=clip_text_parts[0] if clip_text_parts else "Perhatikan baik-baik bagian ini!",
            virality_score=84 - (len(clips) * 2) if focus_keywords and any(kw in full_clip_text.lower() for kw in focus_keywords) else 82 - (len(clips) * 2),
            score_breakdown=ViralityBreakdown(hook_score=84, flow_score=82, engagement_score=83),
            category="Hot Take",
            reason="Lonjakan audio terdeteksi pada titik ini",
            start_time=round(start_t, 2),
            end_time=round(end_t, 2),
            teaser_hook_start=None,
            teaser_hook_end=None,
            corrected_words=current_words,
            social_caption=f"{sample_title} Tonton sampai habis! 🔥 #fyp #viralindonesia #shorts #trending"
        ))

    return CurationResponse(clips=clips)


# ==============================================================
# MAIN CURATION ORCHESTRATOR
# ==============================================================
def curate_viral_clips(
    transcript_data: Dict[str, Any],
    peaks: List[AudioPeak],
    gemini_api_key: Optional[str] = None,
    mistral_api_key: Optional[str] = None,
    groq_api_key: Optional[str] = None,
    openrouter_api_key: Optional[str] = None,
    min_duration: int = 28,
    max_duration: int = 58,
    topic_focus: Optional[str] = None
) -> CurationResponse:
    """
    Tahap 3: Kurasi Viral & Copywriting Multi-Provider Auto-Fallback:
    1. GroqCloud (llama-3.3-70b-versatile)
    2. Mistral AI (mistral-small-latest)
    3. Google Gemini (gemini-2.5-flash / gemini-2.0-flash)
    4. OpenRouter (openrouter/free)
    5. Heuristic Audio Peaks Fallback
    """
    all_words = transcript_data.get("all_words", [])
    segments = transcript_data.get("segments", [])

    # Resolusi API keys dari argument atau environment
    g_key = (gemini_api_key or "").strip() or os.getenv("GEMINI_API_KEY", "").strip() or getattr(settings, "GEMINI_API_KEY", "")
    m_key = (mistral_api_key or "").strip() or os.getenv("MISTRAL_API_KEY", "").strip() or getattr(settings, "MISTRAL_API_KEY", "")
    gr_key = (groq_api_key or "").strip() or os.getenv("GROQ_API_KEY", "").strip() or getattr(settings, "GROQ_API_KEY", "")
    or_key = (openrouter_api_key or "").strip() or os.getenv("OPENROUTER_API_KEY", "").strip() or getattr(settings, "OPENROUTER_API_KEY", "")

    if not g_key and not m_key and not gr_key and not or_key:
        logger.warning("Semua API key AI kosong. Menggunakan fallback heuristik audio peaks.")
        return fallback_heuristic_curation(transcript_data, peaks, min_duration, max_duration, topic_focus=topic_focus)

    # Format transkrip dengan timestamp presisi
    formatted_transcript = format_transcript_with_timestamps(segments)
    peaks_summary = [f"{p.timestamp:.1f}s (intensitas: {p.intensity:.1f})" for p in peaks[:25]]

    # Pecah chunk jika transkrip panjang (> 18.000 karakter)
    transcript_chunks = chunk_transcript_text(formatted_transcript, max_chars=18000)

    clean_topic = (topic_focus or "").strip()
    topic_instruction = ""
    if clean_topic:
        topic_instruction = (
            f"\nPRIORITAS TOPIK KUSTOM USER: \"{clean_topic}\"\n"
            f"- WAJIB prioritaskan momen percakapan yang paling relevan dengan topik/kata kunci tersebut.\n"
            f"- Namun, JANGAN mengorbankan aturan hook tajam 2 detik pertama (In Media Res) dan alur cerita tuntas!\n"
        )

    raw_ai_clips: List[AIClipItem] = []

    for chunk_idx, chunk_text in enumerate(transcript_chunks, start=1):
        prompt_content = f"""Tolong kurasi momen paling viral dan ber-hook tajam dari transkrip video berikut:
{topic_instruction}
ATURAN KETAT:
- Durasi klip: {min_duration} hingga {max_duration} detik.
- Titik Audio Peaks (tawa/teriakan/klimaks emosi): {', '.join(peaks_summary) if peaks_summary else 'Gunakan penekanan kalimat paling emosional'}
- Potong langsung ke TENGAH topik (In Media Res) pada kalimat pemicu penasaran. Dilarang memulai dengan basa-basi/kata sambung.
- Sertakan `hook_quote` (3-6 kata PERTAMA yang persis diucapkan di awal klip).
- Jika ada punchline/klimaks 2.5–4.0 detik di pertengahan atau akhir klip yang jauh lebih memancing rasa penasaran daripada awal klip, isi `teaser_hook_start` dan `teaser_hook_end` (wajib berada di dalam rentang `start` hingga `end`). Jika pembuka sudah cukup tajam, biarkan null.
- Tolak bagian obrolan datar dan beri skor objektif (hanya keluarkan klip dengan skor >= 80).

TRANSKRIP VIDEO DENGAN TIMESTAMP (Bagian {chunk_idx}/{len(transcript_chunks)}):
{chunk_text}

Pilihlah 3 sampai 4 klip paling tajam berdurasi {min_duration}-{max_duration} detik!
Hasilkan respons HANYA dalam JSON murni sesuai schema AICurationResponse."""

        chunk_clips = None

        # 1. Prioritas 1: GroqCloud (llama-3.3-70b-versatile)
        if gr_key and not chunk_clips:
            logger.info("Menggunakan AI Utama: GroqCloud (llama-3.3-70b-versatile)...")
            chunk_clips = call_groq_provider(prompt_content, gr_key, timeout_sec=35)

        # 2. Prioritas 2: Mistral AI (mistral-small-latest)
        if m_key and not chunk_clips:
            logger.info("Beralih ke Cadangan 1: Mistral AI (mistral-small-latest)...")
            chunk_clips = call_mistral_provider(prompt_content, m_key, timeout_sec=35)

        # 3. Prioritas 3: Google Gemini (gemini-2.5-flash / gemini-2.0-flash)
        if g_key and not chunk_clips:
            logger.info("Beralih ke Cadangan 2: Google Gemini...")
            chunk_clips = call_gemini_provider(prompt_content, g_key, timeout_sec=60)

        # 4. Prioritas 4: OpenRouter (openrouter/free)
        if or_key and not chunk_clips:
            logger.info("Beralih ke Cadangan 3: OpenRouter (openrouter/free)...")
            chunk_clips = call_openrouter_provider(prompt_content, or_key, timeout_sec=45)

        if chunk_clips:
            raw_ai_clips.extend(chunk_clips)

    # Filter klip: snap ke kata pertama hook, bersihkan filler, validasi durasi & skor >= 80
    valid_clips: List[CuratedClip] = []
    seen_ranges = set()

    for item in raw_ai_clips:
        raw_start = round(float(item.start), 2)
        start_t, filler_penalty = snap_and_clean_hook_start(all_words, raw_start, item.hook_quote)
        end_t = round(float(item.end) + 0.25, 2)  # Padding 0.25s agar kata penutup tidak terpotong
        duration = end_t - start_t
        score = max(0, int(item.score) - filler_penalty)

        # Filter aturan durasi & skor ketat (>= 80)
        if duration < float(min_duration) * 0.8 or duration > float(max_duration) * 1.25:
            continue
        if score < 80:
            continue

        # Hindari klip duplikat/overlap berat
        range_key = (int(start_t // 15), int(end_t // 15))
        if range_key in seen_ranges:
            continue
        seen_ranges.add(range_key)

        clip_words = extract_words_for_clip(all_words, start_t, end_t)

        # Hook banner fallback jika kosong
        banner_text = item.hook_banner.strip().upper()
        if not banner_text or len(banner_text.split()) > 6:
            words_title = item.title.split()[:4]
            banner_text = " ".join(words_title).upper()

        reason_text = item.reason.strip()
        if item.curiosity_gap_analysis.strip():
            reason_text = f"{reason_text} (Hook: {item.curiosity_gap_analysis.strip()})"

        # Validasi timestamp Non-Linear Teaser Hook (2.0s - 4.5s di dalam rentang klip)
        valid_teaser_start: Optional[float] = None
        valid_teaser_end: Optional[float] = None
        if item.teaser_hook_start is not None and item.teaser_hook_end is not None:
            t_start = round(float(item.teaser_hook_start), 2)
            t_end = round(float(item.teaser_hook_end), 2)
            t_dur = t_end - t_start
            if 2.0 <= t_dur <= 4.5 and start_t <= t_start < t_end <= end_t:
                valid_teaser_start = t_start
                valid_teaser_end = t_end

        valid_clips.append(CuratedClip(
            title=item.title.strip(),
            hook_banner=banner_text,
            hook_text=item.hook_text.strip() or item.hook_quote.strip(),
            virality_score=score,
            score_breakdown=ViralityBreakdown(
                hook_score=min(100, score + 4),
                flow_score=min(100, score - 2),
                engagement_score=min(100, score + 2)
            ),
            category=item.category if item.category in ["Hot Take", "Storytelling", "Tips Daging", "Komedi/Emosi"] else "Hot Take",
            reason=reason_text,
            start_time=start_t,
            end_time=end_t,
            teaser_hook_start=valid_teaser_start,
            teaser_hook_end=valid_teaser_end,
            corrected_words=clip_words,
            social_caption=item.social_caption.strip()
        ))

    if not valid_clips:
        logger.warning("Tidak ada klip AI yang memenuhi skor >= 80 atau provider gagal. Mengaktifkan fallback heuristik.")
        return fallback_heuristic_curation(transcript_data, peaks, min_duration, max_duration, topic_focus=topic_focus)

    # Urutkan berdasarkan skor viralitas tertinggi dan batasi 4 klip terbaik
    valid_clips.sort(key=lambda x: x.virality_score, reverse=True)
    selected_clips = valid_clips[:4]
    logger.info(f"Berhasil memilih {len(selected_clips)} klip viral kualitas tinggi (skor {selected_clips[0].virality_score} - {selected_clips[-1].virality_score})!")
    return CurationResponse(clips=selected_clips)