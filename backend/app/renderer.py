import os
import shutil
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from app.models import CuratedClip, WordTiming
from app.utils import (
    FFMPEG_CMD,
    FFPROBE_CMD,
    run_subprocess,
    get_video_duration,
    get_video_dimensions
)
from app.subtitle_generator import generate_ass_subtitle_file
from app.config import settings

logger = logging.getLogger("indoclip.renderer")


def _has_audio_stream(video_path: Path) -> bool:
    """Memeriksa apakah file video memiliki stream audio."""
    try:
        cmd = [
            FFPROBE_CMD,
            "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_type",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path)
        ]
        res = run_subprocess(cmd)
        return bool(res.stdout.strip())
    except Exception:
        return False


def build_punch_in_zoom_filter(peaks: List[float], clip_duration: float) -> str:
    """
    Tahap 6.1: Efek Dynamic Punch-In Zoom
    Pada titik timestamp yang bertepatan dengan audio_peaks (tawa pecah/teriakan/penekanan kalimat),
    terapkan efek zoom halus 1.08x selama 1.5 detik menggunakan filter FFmpeg.
    """
    if not peaks:
        return ""

    valid_peaks = [p for p in peaks if 0.5 <= p <= (clip_duration - 1.5)]
    if not valid_peaks:
        return ""

    selected_peaks = valid_peaks[:3]
    conditions = []

    for p in selected_peaks:
        start_p = p
        end_p = p + 1.5
        conditions.append(f"between(t,{start_p:.2f},{end_p:.2f})")

    _ = "+".join(conditions)
    filter_str = "scale=w=1080*1.08:h=1920*1.08,crop=1080:1920:(iw-ow)/2:(ih-oh)/2"
    return filter_str


def apply_teaser_hook_concat(
    reframed_video_path: Path,
    composed_output_path: Path,
    teaser_rel_start: float,
    teaser_rel_end: float,
    aspect_ratio: str = "9:16"
) -> Tuple[Path, float]:
    """
    Mengeksekusi Non-Linear Teaser Hook ala OpusClip:
    1. Memotong segmen teaser [teaser_rel_start, teaser_rel_end] dari video reframed.
    2. Memberikan zoom-in 1.06x, flash putih tipis di akhir, dan efek audio whoosh/crossfade halus.
    3. Menggabungkan (concat) segmen teaser di paling awal sebelum klip utama diputar.
    Mengembalikan: (composed_output_path, actual_teaser_duration_sec)
    """
    teaser_dur = max(0.5, teaser_rel_end - teaser_rel_start)
    temp_dir = reframed_video_path.parent
    teaser_seg_path = temp_dir / f"{reframed_video_path.stem}_teaser_seg.mp4"

    vid_w, vid_h = get_video_dimensions(str(reframed_video_path))
    if vid_w <= 0 or vid_h <= 0:
        vid_w, vid_h = (1920, 1080) if aspect_ratio == "16:9" else (1080, 1920)

    zoom_w = int(vid_w * 1.06)
    zoom_w -= zoom_w % 2
    zoom_h = int(vid_h * 1.06)
    zoom_h -= zoom_h % 2

    has_audio = _has_audio_stream(reframed_video_path)
    flash_start = max(0.0, teaser_dur - 0.12)
    audio_fade_start = max(0.0, teaser_dur - 0.08)

    v_filter = (
        f"scale={zoom_w}:{zoom_h},crop={vid_w}:{vid_h}:(iw-{vid_w})/2:(ih-{vid_h})/2,"
        f"setsar=1,fade=t=out:st={flash_start:.2f}:d=0.12:color=white"
    )

    if has_audio:
        whoosh_delay_ms = max(0, int((teaser_dur - 0.22) * 1000))
        filter_complex = (
            f"[0:v]{v_filter}[tv];"
            f"[0:a]afade=t=out:st={audio_fade_start:.2f}:d=0.08,aresample=44100[ta];"
            f"anoisesrc=d=0.24:c=pink:r=44100:a=0.16,"
            f"highpass=f=350,lowpass=f=2200,"
            f"afade=t=in:st=0:d=0.09,afade=t=out:st=0.09:d=0.15,"
            f"adelay={whoosh_delay_ms}|{whoosh_delay_ms}[whoosh];"
            f"[ta][whoosh]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
        )
        cut_cmd = [
            FFMPEG_CMD, "-y",
            "-ss", f"{teaser_rel_start:.2f}",
            "-t", f"{teaser_dur:.2f}",
            "-i", str(reframed_video_path),
            "-filter_complex", filter_complex,
            "-map", "[tv]",
            "-map", "[aout]",
            "-c:v", "libx264",
            "-preset", settings.FFMPEG_PRESET,
            "-threads", str(settings.FFMPEG_THREADS),
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            str(teaser_seg_path)
        ]
        try:
            run_subprocess(cut_cmd)
        except Exception as e:
            logger.warning(f"Filter whoosh teaser gagal ({e}), fallback ke potongan zoom langsung...")
            fallback_cut = [
                FFMPEG_CMD, "-y",
                "-ss", f"{teaser_rel_start:.2f}",
                "-t", f"{teaser_dur:.2f}",
                "-i", str(reframed_video_path),
                "-vf", v_filter,
                "-af", f"afade=t=out:st={audio_fade_start:.2f}:d=0.08,aresample=44100",
                "-c:v", "libx264",
                "-preset", settings.FFMPEG_PRESET,
                "-threads", str(settings.FFMPEG_THREADS),
                "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "44100",
                str(teaser_seg_path)
            ]
            run_subprocess(fallback_cut)
    else:
        cut_cmd = [
            FFMPEG_CMD, "-y",
            "-ss", f"{teaser_rel_start:.2f}",
            "-t", f"{teaser_dur:.2f}",
            "-i", str(reframed_video_path),
            "-vf", v_filter,
            "-c:v", "libx264",
            "-preset", settings.FFMPEG_PRESET,
            "-threads", str(settings.FFMPEG_THREADS),
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            str(teaser_seg_path)
        ]
        run_subprocess(cut_cmd)

    actual_teaser_dur = get_video_duration(str(teaser_seg_path))
    if actual_teaser_dur <= 0.0:
        actual_teaser_dur = teaser_dur

    # Gabungkan teaser di depan + klip utama menggunakan FFmpeg concat filter
    if has_audio:
        concat_filter = (
            "[0:v]setsar=1[v0];"
            "[0:a]aresample=44100,aformat=channel_layouts=stereo[a0];"
            "[1:v]setsar=1,fade=t=in:st=0:d=0.10:color=white[v1];"
            "[1:a]afade=t=in:st=0:d=0.05,aresample=44100,aformat=channel_layouts=stereo[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[outv][outa]"
        )
        concat_cmd = [
            FFMPEG_CMD, "-y",
            "-i", str(teaser_seg_path),
            "-i", str(reframed_video_path),
            "-filter_complex", concat_filter,
            "-map", "[outv]",
            "-map", "[outa]",
            "-c:v", "libx264",
            "-preset", settings.FFMPEG_PRESET,
            "-threads", str(settings.FFMPEG_THREADS),
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            str(composed_output_path)
        ]
    else:
        concat_filter = (
            "[0:v]setsar=1[v0];"
            "[1:v]setsar=1,fade=t=in:st=0:d=0.10:color=white[v1];"
            "[v0][v1]concat=n=2:v=1:a=0[outv]"
        )
        concat_cmd = [
            FFMPEG_CMD, "-y",
            "-i", str(teaser_seg_path),
            "-i", str(reframed_video_path),
            "-filter_complex", concat_filter,
            "-map", "[outv]",
            "-c:v", "libx264",
            "-preset", settings.FFMPEG_PRESET,
            "-threads", str(settings.FFMPEG_THREADS),
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            str(composed_output_path)
        ]

    logger.info(
        f"Concatenating non-linear teaser ({actual_teaser_dur:.2f}s) before main clip {reframed_video_path.name}..."
    )
    run_subprocess(concat_cmd)

    if teaser_seg_path.exists():
        teaser_seg_path.unlink(missing_ok=True)

    return composed_output_path, round(actual_teaser_dur, 3)


def trim_reframed_video(
    source_path: Path,
    output_path: Path,
    rel_start: float,
    duration: float
) -> Path:
    """Memotong ulang segmen waktu dari video reframed dengan cepat via FFmpeg."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    has_audio = _has_audio_stream(source_path)

    cmd = [
        FFMPEG_CMD, "-y",
        "-ss", f"{max(0.0, rel_start):.2f}",
        "-t", f"{max(0.5, duration):.2f}",
        "-i", str(source_path),
        "-c:v", "libx264",
        "-preset", settings.FFMPEG_PRESET,
        "-threads", str(settings.FFMPEG_THREADS),
        "-crf", "20",
        "-pix_fmt", "yuv420p",
    ]
    if has_audio:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    cmd.append(str(output_path))

    run_subprocess(cmd)
    return output_path


def _generate_thumbnail(video_path: Path, thumbnail_path: Path):
    """Membuat thumbnail preview di detik 1.5 (atau 0.2 jika klip pendek)."""
    dur = get_video_duration(str(video_path))
    ss_pos = "00:00:01.500" if dur > 2.0 else "00:00:00.200"
    thumb_cmd = [
        FFMPEG_CMD,
        "-y",
        "-ss", ss_pos,
        "-i", str(video_path),
        "-vframes", "1",
        "-q:v", "2",
        str(thumbnail_path)
    ]
    try:
        run_subprocess(thumb_cmd)
    except Exception as e:
        logger.warning(f"Thumbnail generation warning: {e}")


def render_final_clip(
    reframed_video_path: Path,
    output_video_path: Path,
    thumbnail_path: Path,
    words: List[WordTiming],
    hook_banner: str,
    subtitle_color: str = "OPUS_GREEN",
    clip_start_offset: float = 0.0,
    peaks: Optional[List[float]] = None,
    aspect_ratio: str = "9:16",
    subtitle_style: str = "hormozi",
    teaser_hook_start: Optional[float] = None,
    teaser_hook_end: Optional[float] = None,
    teaser_duration: float = 0.0
) -> Path:
    """
    Tahap 6: Merender klip final 9:16 atau 16:9 dengan:
    1. Preset gaya subtitle ('hormozi', 'minimal', atau 'none' tanpa burn-in)
    2. Sinkronisasi Non-Linear Teaser Hook jika aktif
    3. Thumbnail preview generator
    """
    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = reframed_video_path.parent
    style_mode = (subtitle_style or "hormozi").strip().lower()

    if style_mode == "none":
        logger.info(f"Rendering final clip WITHOUT burn-in subtitles: {output_video_path.name}...")
        shutil.copy2(str(reframed_video_path), str(output_video_path))
        _generate_thumbnail(output_video_path, thumbnail_path)
        return output_video_path

    # 1. Hasilkan file subtitle ASS
    ass_path = temp_dir / f"{output_video_path.stem}.ass"
    generate_ass_subtitle_file(
        words=words,
        output_path=ass_path,
        hook_banner=hook_banner,
        color_scheme=subtitle_color,
        clip_start_offset=clip_start_offset,
        aspect_ratio=aspect_ratio,
        subtitle_style=style_mode,
        teaser_hook_start=teaser_hook_start,
        teaser_hook_end=teaser_hook_end,
        teaser_duration=teaser_duration
    )

    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    filter_graph = f"ass='{ass_escaped}'"

    has_audio = _has_audio_stream(reframed_video_path)
    cmd = [
        FFMPEG_CMD,
        "-y",
        "-i", str(reframed_video_path),
        "-vf", filter_graph,
        "-c:v", "libx264",
        "-preset", settings.FFMPEG_PRESET,
        "-threads", str(settings.FFMPEG_THREADS),
        "-crf", "20",
        "-pix_fmt", "yuv420p",
    ]
    if has_audio:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    cmd.append(str(output_video_path))

    logger.info(f"Rendering final clip with '{style_mode}' subtitles: {output_video_path.name}...")
    run_subprocess(cmd)

    _generate_thumbnail(output_video_path, thumbnail_path)
    return output_video_path


def rerender_clip_subtitles_only(
    reframed_video_path: Path,
    output_video_path: Path,
    words: List[WordTiming],
    hook_banner: Optional[str] = None,
    subtitle_color: str = "OPUS_GREEN",
    clip_start_offset: float = 0.0,
    aspect_ratio: str = "9:16",
    subtitle_style: str = "hormozi",
    thumbnail_path: Optional[Path] = None,
    teaser_hook_start: Optional[float] = None,
    teaser_hook_end: Optional[float] = None,
    teaser_duration: float = 0.0
) -> Path:
    """
    Fungsi super cepat untuk re-render subtitle inline dari editor frontend
    tanpa perlu mengunduh ulang atau reframing ulang video.
    """
    style_mode = (subtitle_style or "hormozi").strip().lower()

    if style_mode == "none":
        logger.info(f"Re-rendering clip without burn-in subtitles: {output_video_path.name}...")
        shutil.copy2(str(reframed_video_path), str(output_video_path))
        if thumbnail_path:
            _generate_thumbnail(output_video_path, thumbnail_path)
        return output_video_path

    temp_dir = reframed_video_path.parent
    ass_path = temp_dir / f"{output_video_path.stem}_edited.ass"

    generate_ass_subtitle_file(
        words=words,
        output_path=ass_path,
        hook_banner=hook_banner,
        color_scheme=subtitle_color,
        clip_start_offset=clip_start_offset,
        aspect_ratio=aspect_ratio,
        subtitle_style=style_mode,
        teaser_hook_start=teaser_hook_start,
        teaser_hook_end=teaser_hook_end,
        teaser_duration=teaser_duration
    )

    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    has_audio = _has_audio_stream(reframed_video_path)

    cmd = [
        FFMPEG_CMD,
        "-y",
        "-i", str(reframed_video_path),
        "-vf", f"ass='{ass_escaped}'",
        "-c:v", "libx264",
        "-preset", settings.FFMPEG_PRESET,
        "-threads", str(settings.FFMPEG_THREADS),
        "-crf", "20",
        "-pix_fmt", "yuv420p",
    ]
    if has_audio:
        cmd.extend(["-c:a", "copy"])
    cmd.append(str(output_video_path))

    logger.info(f"Re-rendering subtitles inline ({style_mode}) for: {output_video_path.name}...")
    run_subprocess(cmd)

    if thumbnail_path:
        _generate_thumbnail(output_video_path, thumbnail_path)
    return output_video_path
