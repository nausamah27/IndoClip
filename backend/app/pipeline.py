import os
import json
import time
import asyncio
import logging
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional, AsyncGenerator

from app.config import settings
from app.models import (
    ProcessRequest,
    JobState,
    ClipResultItem,
    WordTiming,
    AudioPeak,
    CuratedClip,
    ReRenderSubtitleRequest,
    ReRenderClipRequest
)
from app.audio_analyzer import analyze_audio_stage
from app.transcriber import transcribe_audio
from app.curator import curate_viral_clips, fallback_heuristic_curation
from app.downloader import download_partial_video
from app.reframer import reframer
from app.renderer import (
    render_final_clip,
    rerender_clip_subtitles_only,
    apply_teaser_hook_concat,
    trim_reframed_video
)
from app.utils import get_video_duration

logger = logging.getLogger("indoclip.pipeline")

# In-memory storage for jobs and active SSE queues
active_jobs: Dict[str, JobState] = {}
job_event_queues: Dict[str, asyncio.Queue] = {}


def _get_or_load_job(job_id: str) -> JobState:
    """Ambil JobState dari memory atau muat ulang dari outputs/{job_id}/results.json."""
    if job_id in active_jobs:
        return active_jobs[job_id]
    saved_file = settings.OUTPUT_DIR / job_id / "results.json"
    if saved_file.exists():
        with open(saved_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            job = JobState(**data)
            active_jobs[job_id] = job
            return job
    raise ValueError(f"Job {job_id} tidak ditemukan.")


def _save_job_results(job: JobState):
    """Simpan JobState ke outputs/{job_id}/results.json secara persisten."""
    job_output_dir = settings.OUTPUT_DIR / job.job_id
    job_output_dir.mkdir(parents=True, exist_ok=True)
    results_file = job_output_dir / "results.json"
    with open(results_file, "w", encoding="utf-8") as f:
        f.write(job.model_dump_json(indent=2))


async def broadcast_event(job_id: str, stage: str, stage_number: int, progress: int, message: str, data: Any = None):
    """Kirim update status via SSE ke client yang terhubung."""
    payload = {
        "job_id": job_id,
        "stage": stage,
        "stage_number": stage_number,
        "progress": progress,
        "message": message,
        "data": data
    }

    if job_id in active_jobs:
        job = active_jobs[job_id]
        job.current_stage = stage
        job.progress = progress
        job.message = message

    if job_id in job_event_queues:
        await job_event_queues[job_id].put(payload)


async def run_pipeline_orchestrator(job_id: str, request: ProcessRequest):
    """
    Eksekutor pipeline 6 tahap IndoClip Pro:
    Hemat Resource & Kualitas Tinggi untuk kreator Indonesia.
    """
    job_temp_dir = settings.TEMP_DIR / job_id
    job_output_dir = settings.OUTPUT_DIR / job_id
    job_temp_dir.mkdir(parents=True, exist_ok=True)
    job_output_dir.mkdir(parents=True, exist_ok=True)

    try:
        # ==========================================
        # TAHAP 1: Audio-First & Peak Detection
        # ==========================================
        await broadcast_event(
            job_id,
            stage="AUDIO_EXTRACTION",
            stage_number=1,
            progress=5,
            message="Tahap 1/6: Mengunduh trek audio terbaik dari YouTube..."
        )

        loop = asyncio.get_running_loop()
        audio_path, peaks, video_title, duration = await loop.run_in_executor(
            None,
            analyze_audio_stage,
            request.youtube_url,
            job_temp_dir,
            job_id
        )

        if job_id in active_jobs:
            active_jobs[job_id].video_title = video_title
            active_jobs[job_id].duration = duration
            active_jobs[job_id].audio_peaks_count = len(peaks)

        await broadcast_event(
            job_id,
            stage="AUDIO_PEAKS_DONE",
            stage_number=1,
            progress=20,
            message=f"Tahap 1/6 Selesai: {len(peaks)} titik Audio Peaks (teriakan/tawa/klimaks) terdeteksi!",
            data={"peaks_count": len(peaks), "title": video_title, "duration": duration}
        )

        # ==========================================
        # TAHAP 2: Transkripsi Akurat Bahasa Indo
        # ==========================================
        await broadcast_event(
            job_id,
            stage="TRANSCRIPTION_START",
            stage_number=2,
            progress=25,
            message="Tahap 2/6: Menjalankan faster-whisper dengan deteksi kata presisi (word timestamps)..."
        )

        wav_audio_path = job_temp_dir / "audio_16k.wav"
        transcribe_target = wav_audio_path if wav_audio_path.exists() else audio_path

        def on_transcribe_progress(current_sec, total_sec, text_snippet):
            fraction = min(1.0, current_sec / max(1.0, total_sec))
            current_pct = 25 + int(fraction * 15)  # Range 25% - 40%
            mins_curr = int(current_sec // 60)
            secs_curr = int(current_sec % 60)
            mins_tot = int(total_sec // 60)
            secs_tot = int(total_sec % 60)
            progress_msg = f"Tahap 2/6: Mentranskrip percakapan menit {mins_curr:02d}:{secs_curr:02d} / {mins_tot:02d}:{secs_tot:02d} ({int(fraction * 100)}%)..."

            if job_id in active_jobs:
                active_jobs[job_id].progress = current_pct
                active_jobs[job_id].message = progress_msg

            asyncio.run_coroutine_threadsafe(
                broadcast_event(job_id, "TRANSCRIPTION_PROGRESS", 2, current_pct, progress_msg),
                loop
            )

        transcript_data = await loop.run_in_executor(
            None,
            transcribe_audio,
            transcribe_target,
            request.language,
            "Transkripsi percakapan santai YouTuber Indonesia, podcast, gaming, bahasa gaul sehari-hari, dan istilah Inggris.",
            on_transcribe_progress
        )

        await broadcast_event(
            job_id,
            stage="TRANSCRIPTION_DONE",
            stage_number=2,
            progress=40,
            message=f"Tahap 2/6 Selesai: {len(transcript_data['all_words'])} kata berhasil ditranskrip!",
            data={"word_count": len(transcript_data['all_words']), "language": transcript_data['language']}
        )

        # ==========================================
        # TAHAP 3: Kurasi Viral & Copywriting Indo
        # ==========================================
        focus_label = f" (Fokus: {request.topic_focus.strip()})" if (request.topic_focus and request.topic_focus.strip()) else ""
        await broadcast_event(
            job_id,
            stage="CURATION_START",
            stage_number=3,
            progress=45,
            message=f"Tahap 3/6: AI mengurasi momen viral & hook judul{focus_label}..."
        )

        try:
            curation_result = await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    curate_viral_clips,
                    transcript_data,
                    peaks,
                    request.gemini_api_key,
                    request.mistral_api_key,
                    request.groq_api_key,
                    None,
                    request.min_clip_duration,
                    request.max_clip_duration,
                    request.topic_focus
                ),
                timeout=75.0
            )
        except asyncio.TimeoutError:
            logger.warning("Kurasi AI timeout (>75s). Mengaktifkan fallback heuristik audio peaks instan...")
            curation_result = fallback_heuristic_curation(
                transcript_data,
                peaks,
                request.min_clip_duration,
                request.max_clip_duration,
                topic_focus=request.topic_focus
            )

        curated_clips = curation_result.clips
        if not curated_clips:
            raise ValueError("Tidak ada klip viral yang memenuhi kriteria durasi.")

        await broadcast_event(
            job_id,
            stage="CURATION_DONE",
            stage_number=3,
            progress=55,
            message=f"Tahap 3/6 Selesai: {len(curated_clips)} klip viral kualitas tinggi (skor >= 80) berhasil dikurasi!",
            data={"clips_found": len(curated_clips)}
        )

        # ==========================================
        # TAHAP 4-6: Pemrosesan Per Klip
        # ==========================================
        processed_clip_items: List[ClipResultItem] = []
        total_clips = len(curated_clips)
        target_aspect = getattr(request, "aspect_ratio", "9:16") or "9:16"
        subtitle_style = getattr(request, "subtitle_style", "hormozi") or "hormozi"

        for idx, clip in enumerate(curated_clips, start=1):
            clip_id = f"clip_{idx}_{uuid.uuid4().hex[:6]}"
            base_progress = 55 + int((idx - 1) / total_clips * 40)

            # --- Tahap 4: Partial Video Download ---
            await broadcast_event(
                job_id,
                stage="PARTIAL_DOWNLOAD",
                stage_number=4,
                progress=base_progress + 3,
                message=f"Tahap 4/6 [Klip {idx}/{total_clips}]: Mengunduh potongan 1080p ({clip.start_time:.1f}s - {clip.end_time:.1f}s)..."
            )

            raw_video_path, rel_start, rel_end = await loop.run_in_executor(
                None,
                download_partial_video,
                request.youtube_url,
                clip,
                idx,
                job_temp_dir
            )

            # --- Tahap 5: Smart Multi-Mode Reframing (MediaPipe) ---
            await broadcast_event(
                job_id,
                stage="REFRAMING",
                stage_number=5,
                progress=base_progress + 7,
                message=f"Tahap 5/6 [Klip {idx}/{total_clips}]: Framing {target_aspect} (Mode: {request.layout_mode})..."
            )

            reframed_path = job_temp_dir / f"{clip_id}_reframed.mp4"
            await loop.run_in_executor(
                None,
                reframer.reframe_video,
                raw_video_path,
                reframed_path,
                request.layout_mode,
                rel_start,
                clip.end_time - clip.start_time,
                clip.start_time,
                target_aspect
            )

            # --- Tahap 5.5: Non-Linear Teaser Hook Concat (jika ada & valid) ---
            render_input_path = reframed_path
            composed_path: Optional[Path] = None
            teaser_duration = 0.0
            valid_teaser_start = clip.teaser_hook_start
            valid_teaser_end = clip.teaser_hook_end

            if valid_teaser_start is not None and valid_teaser_end is not None:
                t_diff = valid_teaser_end - valid_teaser_start
                if 2.0 <= t_diff <= 4.5 and clip.start_time <= valid_teaser_start < valid_teaser_end <= clip.end_time:
                    await broadcast_event(
                        job_id,
                        stage="TEASER_HOOK",
                        stage_number=5,
                        progress=base_progress + 9,
                        message=f"Tahap 5/6 [Klip {idx}/{total_clips}]: Menyusun Non-Linear Teaser Hook ({t_diff:.1f}s) di awal klip..."
                    )
                    teaser_rel_start = valid_teaser_start - clip.start_time
                    teaser_rel_end = valid_teaser_end - clip.start_time
                    composed_path = job_temp_dir / f"{clip_id}_composed.mp4"
                    _, teaser_duration = await loop.run_in_executor(
                        None,
                        apply_teaser_hook_concat,
                        reframed_path,
                        composed_path,
                        teaser_rel_start,
                        teaser_rel_end,
                        target_aspect
                    )
                    render_input_path = composed_path

                    # Geser seluruh timestamp corrected_words sebesar durasi teaser agar subtitle .ass sinkron 100%
                    clip.corrected_words = [
                        WordTiming(
                            word=w.word,
                            start=round(w.start + teaser_duration, 2),
                            end=round(w.end + teaser_duration, 2),
                            probability=w.probability
                        )
                        for w in clip.corrected_words
                    ]
                else:
                    valid_teaser_start = None
                    valid_teaser_end = None

            # --- Tahap 6: Editing & Animated Subtitle ---
            await broadcast_event(
                job_id,
                stage="RENDERING",
                stage_number=6,
                progress=base_progress + 12,
                message=f"Tahap 6/6 [Klip {idx}/{total_clips}]: Merender subtitle ({subtitle_style}) & ekspor final..."
            )

            final_video_path = job_output_dir / f"{clip_id}.mp4"
            thumb_path = job_output_dir / f"{clip_id}_thumb.jpg"

            peaks_in_clip = [
                round(p.timestamp - clip.start_time + teaser_duration, 2)
                for p in peaks
                if clip.start_time <= p.timestamp <= clip.end_time
            ]

            await loop.run_in_executor(
                None,
                render_final_clip,
                render_input_path,
                final_video_path,
                thumb_path,
                clip.corrected_words,
                clip.hook_banner,
                request.subtitle_color,
                clip.start_time,
                peaks_in_clip,
                target_aspect,
                subtitle_style,
                valid_teaser_start,
                valid_teaser_end,
                teaser_duration
            )

            video_url = f"/outputs/{job_id}/{clip_id}.mp4"
            thumb_url = f"/outputs/{job_id}/{clip_id}_thumb.jpg"

            clip_item = ClipResultItem(
                clip_id=clip_id,
                index=idx,
                title=clip.title,
                hook_banner=clip.hook_banner,
                virality_score=clip.virality_score,
                score_breakdown=clip.score_breakdown,
                category=clip.category,
                start_time=clip.start_time,
                end_time=clip.end_time,
                duration=round((clip.end_time - clip.start_time) + teaser_duration, 2),
                teaser_hook_start=valid_teaser_start,
                teaser_hook_end=valid_teaser_end,
                teaser_duration=teaser_duration,
                orig_start_time=clip.start_time,
                orig_end_time=clip.end_time,
                subtitle_style=subtitle_style,
                subtitle_color=request.subtitle_color,
                aspect_ratio=target_aspect,
                corrected_words=clip.corrected_words,
                social_caption=clip.social_caption,
                video_url=video_url,
                thumbnail_url=thumb_url,
                reframed_video_path=str(reframed_path),
                composed_video_path=str(composed_path) if composed_path else None,
                peaks_in_clip=peaks_in_clip
            )
            processed_clip_items.append(clip_item)

        # Selesai seluruh pipeline
        if job_id in active_jobs:
            active_jobs[job_id].status = "COMPLETED"
            active_jobs[job_id].progress = 100
            active_jobs[job_id].clips = processed_clip_items
            active_jobs[job_id].message = "Semua klip IndoClip Pro berhasil diproses dan siap didownload!"
            _save_job_results(active_jobs[job_id])

        await broadcast_event(
            job_id,
            stage="COMPLETED",
            stage_number=6,
            progress=100,
            message="Selesai! Seluruh klip telah siap.",
            data={"clips": [c.model_dump() for c in processed_clip_items]}
        )

    except Exception as e:
        logger.error(f"Pipeline error for job {job_id}: {e}", exc_info=True)
        if job_id in active_jobs:
            active_jobs[job_id].status = "FAILED"
            active_jobs[job_id].error = str(e)
            active_jobs[job_id].message = f"Terjadi kesalahan: {e}"
        await broadcast_event(
            job_id,
            stage="ERROR",
            stage_number=0,
            progress=0,
            message=f"Error: {e}",
            data={"error": str(e)}
        )


async def handle_rerender_subtitle(req: ReRenderSubtitleRequest) -> ClipResultItem:
    """
    Memproses permintaan re-render subtitle inline dari frontend tanpa download ulang.
    """
    job = _get_or_load_job(req.job_id)
    target_clip = next((c for c in job.clips if c.clip_id == req.clip_id), None)
    if not target_clip:
        raise ValueError(f"Klip {req.clip_id} tidak ditemukan di job {req.job_id}.")

    base_path_str = (
        target_clip.composed_video_path
        if target_clip.composed_video_path and Path(target_clip.composed_video_path).exists()
        else target_clip.reframed_video_path
    )
    if not base_path_str:
        raise FileNotFoundError("Path video reframed tidak tersedia.")
    base_video_path = Path(base_path_str)
    if not base_video_path.exists():
        raise FileNotFoundError(f"File video reframed tidak ditemukan: {base_video_path}")

    job_output_dir = settings.OUTPUT_DIR / req.job_id
    final_video_path = job_output_dir / f"{req.clip_id}.mp4"
    thumb_path = job_output_dir / f"{req.clip_id}_thumb.jpg"

    words_to_use = req.edited_words if req.edited_words is not None else target_clip.corrected_words
    hook_banner = req.hook_banner if req.hook_banner is not None else target_clip.hook_banner
    subtitle_style = req.subtitle_style or target_clip.subtitle_style or "hormozi"
    aspect_ratio = target_clip.aspect_ratio or job.aspect_ratio or "9:16"

    loop = asyncio.get_running_loop()
    await loop.run_in_executor(
        None,
        rerender_clip_subtitles_only,
        base_video_path,
        final_video_path,
        words_to_use,
        hook_banner,
        req.subtitle_color,
        target_clip.start_time,
        aspect_ratio,
        subtitle_style,
        thumb_path,
        target_clip.teaser_hook_start,
        target_clip.teaser_hook_end,
        target_clip.teaser_duration
    )

    ts = int(time.time())
    target_clip.corrected_words = words_to_use
    target_clip.hook_banner = hook_banner
    target_clip.subtitle_style = subtitle_style
    target_clip.subtitle_color = req.subtitle_color
    target_clip.video_url = f"/outputs/{req.job_id}/{target_clip.clip_id}.mp4?v={ts}"
    target_clip.thumbnail_url = f"/outputs/{req.job_id}/{target_clip.clip_id}_thumb.jpg?v={ts}"

    _save_job_results(job)
    return target_clip


async def handle_rerender_clip(req: ReRenderClipRequest) -> ClipResultItem:
    """
    Mini Editor Re-Render Single Clip:
    Memotong ulang klip dari file yang masih ada di temp/{job_id} (tanpa download ulang YouTube / Whisper)
    dengan dukungan trim start_time/end_time, edit hook_banner, edit typo corrected_words, dan preset subtitle_style.
    """
    job = _get_or_load_job(req.job_id)
    target_clip = next((c for c in job.clips if c.index == req.clip_index), None)
    if not target_clip:
        raise ValueError(f"Klip #{req.clip_index} tidak ditemukan di job {req.job_id}.")

    if req.end_time <= req.start_time + 0.5:
        raise ValueError("End Time harus lebih besar minimal 0.5 detik dari Start Time.")

    job_temp_dir = settings.TEMP_DIR / req.job_id
    job_output_dir = settings.OUTPUT_DIR / req.job_id
    job_output_dir.mkdir(parents=True, exist_ok=True)

    clip_id = target_clip.clip_id
    final_video_path = job_output_dir / f"{clip_id}.mp4"
    thumb_path = job_output_dir / f"{clip_id}_thumb.jpg"

    orig_start = target_clip.orig_start_time if target_clip.orig_start_time is not None else target_clip.start_time
    orig_end = target_clip.orig_end_time if target_clip.orig_end_time is not None else target_clip.end_time

    reframed_path = (
        Path(target_clip.reframed_video_path)
        if target_clip.reframed_video_path
        else (job_temp_dir / f"{clip_id}_reframed.mp4")
    )
    raw_video_path = job_temp_dir / f"clip_{req.clip_index}_raw.mp4"

    subtitle_style = (req.subtitle_style or target_clip.subtitle_style or "hormozi").strip().lower()
    subtitle_color = req.subtitle_color or target_clip.subtitle_color or job.subtitle_color or "OPUS_GREEN"
    hook_banner = (req.hook_banner if req.hook_banner is not None else target_clip.hook_banner).strip().upper()
    aspect_ratio = target_clip.aspect_ratio or job.aspect_ratio or "9:16"
    words_to_use = [WordTiming(**w.model_dump()) for w in req.corrected_words]

    time_changed = (
        abs(req.start_time - target_clip.start_time) >= 0.05
        or abs(req.end_time - target_clip.end_time) >= 0.05
    )

    loop = asyncio.get_running_loop()

    if not time_changed:
        # Hanya ubah subtitle / gaya / hook_banner -> render instan dari video yang sudah di-reframe
        base_path = (
            Path(target_clip.composed_video_path)
            if target_clip.composed_video_path and Path(target_clip.composed_video_path).exists()
            else reframed_path
        )
        if not base_path.exists():
            raise FileNotFoundError(
                f"File video sumber di temp/{req.job_id} sudah tidak ada (sesi server mungkin telah dibersihkan)."
            )

        await loop.run_in_executor(
            None,
            rerender_clip_subtitles_only,
            base_path,
            final_video_path,
            words_to_use,
            hook_banner,
            subtitle_color,
            target_clip.start_time,
            aspect_ratio,
            subtitle_style,
            thumb_path,
            target_clip.teaser_hook_start,
            target_clip.teaser_hook_end,
            target_clip.teaser_duration
        )
    else:
        # User melakukan trim Start Time / End Time
        new_start = round(float(req.start_time), 2)
        new_end = round(float(req.end_time), 2)
        trimmed_path = job_temp_dir / f"{clip_id}_trimmed.mp4"

        if reframed_path.exists() and new_start >= (orig_start - 0.05) and new_end <= (orig_end + 0.05):
            # Trim langsung dari reframed_path (~0.5 detik)
            clamped_start = max(orig_start, new_start)
            clamped_end = min(orig_end, new_end)
            rel_start = max(0.0, clamped_start - orig_start)
            new_dur = max(0.5, clamped_end - clamped_start)
            await loop.run_in_executor(
                None,
                trim_reframed_video,
                reframed_path,
                trimmed_path,
                rel_start,
                new_dur
            )
            new_start, new_end = round(clamped_start, 2), round(clamped_end, 2)
        elif raw_video_path.exists():
            # Rentang melebihi reframed_path (misal memanfaatkan padding +-1.5s) -> reframe ulang dari raw_video_path
            raw_pad_start = max(0.0, orig_start - 1.5)
            raw_dur = get_video_duration(str(raw_video_path))
            max_raw_end = raw_pad_start + raw_dur if raw_dur > 0 else (orig_end + 1.5)

            clamped_start = max(raw_pad_start, min(new_start, max_raw_end - 0.5))
            clamped_end = min(max_raw_end, max(clamped_start + 0.5, new_end))
            rel_start = max(0.0, clamped_start - raw_pad_start)
            new_dur = max(0.5, clamped_end - clamped_start)

            await loop.run_in_executor(
                None,
                reframer.reframe_video,
                raw_video_path,
                trimmed_path,
                job.layout_mode or "AUTO",
                rel_start,
                new_dur,
                clamped_start,
                aspect_ratio
            )
            new_start, new_end = round(clamped_start, 2), round(clamped_end, 2)
        elif reframed_path.exists():
            # Fallback jika raw_video_path tidak ada: clamp ke batas reframed_path
            clamped_start = max(orig_start, min(new_start, orig_end - 0.5))
            clamped_end = min(orig_end, max(clamped_start + 0.5, new_end))
            rel_start = max(0.0, clamped_start - orig_start)
            new_dur = max(0.5, clamped_end - clamped_start)
            await loop.run_in_executor(
                None,
                trim_reframed_video,
                reframed_path,
                trimmed_path,
                rel_start,
                new_dur
            )
            new_start, new_end = round(clamped_start, 2), round(clamped_end, 2)
        else:
            raise FileNotFoundError(
                f"File video mentah di temp/{req.job_id} tidak ditemukan. Tidak dapat trim ulang tanpa download ulang."
            )

        # Jika sebelumnya ada teaser_duration, kembalikan timestamp kata ke timeline asli
        if target_clip.teaser_duration > 0.0:
            shift = target_clip.teaser_duration
            words_to_use = [
                WordTiming(
                    word=w.word,
                    start=round(max(0.0, w.start - shift), 2),
                    end=round(max(0.1, w.end - shift), 2),
                    probability=w.probability
                )
                for w in words_to_use
            ]
            target_clip.teaser_duration = 0.0
            target_clip.teaser_hook_start = None
            target_clip.teaser_hook_end = None
            target_clip.composed_video_path = None

        # Filter kata yang berada di dalam rentang baru [new_start, new_end]
        filtered_words = [
            w for w in words_to_use
            if w.end >= (new_start - 0.1) and w.start <= (new_end + 0.35)
        ]
        if filtered_words:
            words_to_use = filtered_words

        await loop.run_in_executor(
            None,
            rerender_clip_subtitles_only,
            trimmed_path,
            final_video_path,
            words_to_use,
            hook_banner,
            subtitle_color,
            new_start,
            aspect_ratio,
            subtitle_style,
            thumb_path,
            None,
            None,
            0.0
        )

        target_clip.start_time = new_start
        target_clip.end_time = new_end
        target_clip.duration = round(new_end - new_start, 2)
        target_clip.reframed_video_path = str(trimmed_path)
        target_clip.orig_start_time = new_start
        target_clip.orig_end_time = new_end

    ts = int(time.time())
    target_clip.corrected_words = words_to_use
    target_clip.hook_banner = hook_banner
    target_clip.subtitle_style = subtitle_style
    target_clip.subtitle_color = subtitle_color
    target_clip.video_url = f"/outputs/{req.job_id}/{clip_id}.mp4?v={ts}"
    target_clip.thumbnail_url = f"/outputs/{req.job_id}/{clip_id}_thumb.jpg?v={ts}"

    _save_job_results(job)
    return target_clip
