import os
import sys
import shutil
import subprocess
import json
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

logger = logging.getLogger("indoclip.utils")

def ensure_ffmpeg() -> Tuple[str, str]:
    """
    Memastikan binary ffmpeg dan ffprobe tersedia.
    Jika belum ada di PATH Windows, lakukan auto-detect pada direktori WinGet Gyan.FFmpeg
    dan tambahkan ke PATH runtime.
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    
    if ffmpeg_bin and ffprobe_bin:
        return ffmpeg_bin, ffprobe_bin

    # Cari di direktori WinGet Gyan.FFmpeg umum di Windows
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    user_profile = os.environ.get("USERPROFILE", "")
    
    search_dirs = [
        Path(local_app_data) / "Microsoft" / "WinGet" / "Packages",
        Path("C:/ProgramData/chocolatey/bin"),
        Path("C:/ffmpeg/bin"),
        Path(user_profile) / "AppData" / "Local" / "Microsoft" / "WinGet" / "Links",
    ]
    
    for search_dir in search_dirs:
        if search_dir.exists():
            for ffmpeg_candidate in search_dir.glob("**/ffmpeg.exe"):
                bin_dir = ffmpeg_candidate.parent
                ffprobe_candidate = bin_dir / "ffprobe.exe"
                if ffprobe_candidate.exists():
                    os.environ["PATH"] = f"{bin_dir};{os.environ['PATH']}"
                    logger.info(f"Auto-configured FFmpeg PATH: {bin_dir}")
                    return str(ffmpeg_candidate), str(ffprobe_candidate)

    # Fallback to names in PATH
    return "ffmpeg", "ffprobe"

FFMPEG_CMD, FFPROBE_CMD = ensure_ffmpeg()

def run_subprocess(cmd: list, check: bool = True, capture_output: bool = True) -> subprocess.CompletedProcess:
    """Jalankan command subprocess dengan logging yang aman dan pesan error detail."""
    logger.debug(f"Running subprocess: {' '.join(str(c) for c in cmd)}")
    try:
        result = subprocess.run(
            cmd,
            check=check,
            capture_output=capture_output,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        return result
    except subprocess.CalledProcessError as e:
        stderr_msg = e.stderr.strip() if e.stderr else ""
        stdout_msg = e.stdout.strip() if e.stdout else ""
        err_detail = stderr_msg or stdout_msg or f"Exit status {e.returncode}"
        logger.error(f"Subprocess failed with code {e.returncode}: {err_detail}")
        raise RuntimeError(f"FFmpeg/Subprocess error ({e.returncode}): {err_detail}") from e

def get_video_duration(video_path: str) -> float:
    """Mengambil durasi video via ffprobe."""
    try:
        cmd = [
            FFPROBE_CMD,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path
        ]
        result = run_subprocess(cmd)
        return float(result.stdout.strip())
    except Exception as e:
        logger.warning(f"Failed to get video duration: {e}")
        return 0.0

def get_video_dimensions(video_path: str) -> Tuple[int, int]:
    """Mengambil resolusi (width, height) video via ffprobe."""
    try:
        cmd = [
            FFPROBE_CMD,
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=s=x:p=0",
            video_path
        ]
        result = run_subprocess(cmd)
        parts = result.stdout.strip().split("x")
        return int(parts[0]), int(parts[1])
    except Exception as e:
        logger.warning(f"Failed to get video dimensions: {e}")
        return 1920, 1080

def clean_directory(dir_path: Path):
    """Menghapus isi direktori tanpa menghapus foldernya."""
    if not dir_path.exists():
        return
    for item in dir_path.iterdir():
        try:
            if item.is_file() or item.is_symlink():
                item.unlink()
            elif item.is_dir():
                shutil.rmtree(item)
        except Exception as e:
            logger.warning(f"Could not delete {item}: {e}")


def resolve_cookies_file() -> Optional[Path]:
    """
    Mencari file cookies.txt yang valid di backend/, root project, atau /kaggle/.
    Jika ditemukan di lokasi read-only (/kaggle/input), salin ke backend/cookies.txt
    agar yt-dlp dapat menggunakannya dengan aman.
    """
    from app.config import settings

    candidates = [
        settings.COOKIES_FILE,
        settings.BASE_DIR.parent / "cookies.txt",
        Path("/kaggle/working/cookies.txt"),
    ]

    for candidate in candidates:
        try:
            if candidate.exists() and candidate.is_file() and candidate.stat().st_size > 20:
                return candidate
        except Exception:
            continue

    kaggle_input = Path("/kaggle/input")
    if kaggle_input.exists():
        for found in kaggle_input.glob("**/cookies.txt"):
            try:
                if found.is_file() and found.stat().st_size > 20:
                    settings.COOKIES_FILE.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(str(found), str(settings.COOKIES_FILE))
                    logger.info(f"Copied cookies.txt from Kaggle input: {found}")
                    return settings.COOKIES_FILE
            except Exception as e:
                logger.warning(f"Could not copy cookies from {found}: {e}")

    return None


def format_ytdlp_error(err: Exception, cookies_path: Optional[Path]) -> Exception:
    """
    Mengubah error anti-bot YouTube dari yt-dlp menjadi pesan yang jelas dan actionable.
    """
    err_str = str(err)
    lower_err = err_str.lower()
    if "not a bot" in lower_err or "sign in to confirm" in lower_err:
        if cookies_path and cookies_path.exists():
            return RuntimeError(
                "YouTube menolak autentikasi cookies saat ini (kemungkinan cookies.txt sudah kedaluwarsa atau terblokir IP server). "
                "Silakan ekspor ulang cookies.txt terbaru dari browser yang login YouTube, lalu upload melalui tombol 'YouTube Cookies' di Navbar atas."
            )
        return RuntimeError(
            "YouTube meminta verifikasi akun (Anti-Bot) dan file cookies.txt belum terpasang di server backend. "
            "Klik tombol 'YouTube Cookies' di Navbar atas untuk mengupload/paste cookies.txt dari browser Anda."
        )
    return err
