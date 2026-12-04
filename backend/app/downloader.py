import os
import shutil
import logging
from pathlib import Path
from typing import Tuple
import cv2
import yt_dlp

from app.models import CuratedClip
from app.utils import FFMPEG_CMD, run_subprocess, resolve_cookies_file, format_ytdlp_error
from app.config import settings

logger = logging.getLogger("indoclip.downloader")

def download_partial_video(
    youtube_url: str,
    clip: CuratedClip,
    clip_index: int,
    output_dir: Path
) -> Tuple[Path, float, float]:
    """
    Tahap 4: Unduh hanya bagian video pada rentang (start_time - 1.5s) hingga (end_time + 1.5s)
    resolusi 1080p menggunakan yt-dlp --download-sections.
    
    Mengembalikan: (path_raw_video, relative_start_sec, relative_end_sec)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_video_path = output_dir / f"clip_{clip_index}_raw.mp4"
    
    # Tambahkan padding 1.5 detik sebelum dan sesudah agar tidak terpotong
    start_pad = max(0.0, clip.start_time - 1.5)
    end_pad = clip.end_time + 1.5
    
    # Hitung posisi relatif klip di dalam file yang sudah diunduh
    relative_start = clip.start_time - start_pad
    relative_end = relative_start + (clip.end_time - clip.start_time)
    
    section_arg = f"*{start_pad:.2f}-{end_pad:.2f}"
    logger.info(f"Downloading partial video section {section_arg} for clip #{clip_index}...")
    
    # Utamakan AVC1 (H.264) agar 100% kompatibel didecode OpenCV tanpa crash codec AV1/VP9
    format_selector = (
        'bestvideo[vcodec^=avc1][height<=1080]+bestaudio[ext=m4a]/'
        'bestvideo[vcodec^=avc1][height<=1080]+bestaudio/'
        'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/'
        'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best'
    )
    
    ydl_opts = {
        'format': format_selector,
        'outtmpl': str(raw_video_path),
        'download_ranges': yt_dlp.utils.download_range_func(None, [(start_pad, end_pad)]),
        'force_keyframes_at_cuts': True,
        'merge_output_format': 'mp4',
        'noplaylist': True,
        'quiet': False,
        'no_warnings': True,
        'overwrites': True,
        'concurrent_fragment_downloads': 5,
        'buffersize': 1024 * 1024
    }
    
    cookies_path = resolve_cookies_file()
    if cookies_path:
        ydl_opts['cookiefile'] = str(cookies_path)
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([youtube_url])
        if not raw_video_path.exists() or raw_video_path.stat().st_size == 0:
            raise FileNotFoundError("File hasil download_ranges kosong.")
    except Exception as e:
        formatted_err = format_ytdlp_error(e, cookies_path)
        if formatted_err is not e:
            raise formatted_err from e
        logger.warning(f"Direct download_ranges failed ({e}). Trying CLI fallback...")
        cmd = [
            "yt-dlp",
            "--download-sections", section_arg,
            "--force-keyframes-at-cuts",
            "-f", format_selector,
            "--merge-output-format", "mp4",
            "-o", str(raw_video_path),
            "--no-playlist",
            "--force-overwrites"
        ]
        if cookies_path:
            cmd.extend(["--cookies", str(cookies_path)])
        cmd.append(youtube_url)
        try:
            run_subprocess(cmd)
        except Exception as cli_err:
            raise format_ytdlp_error(cli_err, cookies_path) from cli_err
        
    if not raw_video_path.exists() or raw_video_path.stat().st_size == 0:
        raise FileNotFoundError(f"Gagal mengunduh bagian video untuk klip #{clip_index}")
        
    # Verifikasi kompatibilitas decoding OpenCV (Cegah error AV1 / corrupted video)
    test_cap = cv2.VideoCapture(str(raw_video_path))
    can_decode, _ = test_cap.read()
    test_cap.release()
    
    if not can_decode:
        logger.warning(f"OpenCV gagal membaca frame dari {raw_video_path.name} (codec AV1/VP9 terdeteksi). Melakukan transcode H.264 via FFmpeg...")
        transcoded_path = output_dir / f"{raw_video_path.stem}_h264.mp4"
        transcode_cmd = [
            FFMPEG_CMD,
            "-y",
            "-i", str(raw_video_path),
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            str(transcoded_path)
        ]
        run_subprocess(transcode_cmd)
        
        if transcoded_path.exists() and transcoded_path.stat().st_size > 0:
            raw_video_path.unlink(missing_ok=True)
            shutil.move(str(transcoded_path), str(raw_video_path))
            logger.info(f"Berhasil men-transcode {raw_video_path.name} ke H.264 bersih.")
        
    logger.info(f"Partial video downloaded: {raw_video_path.name} ({relative_end - relative_start:.1f}s effective)")
    return raw_video_path, relative_start, relative_end
