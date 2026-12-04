import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.models import WordTiming

logger = logging.getLogger("indoclip.subtitles")

# Definisi Warna Highlight Subtitle (Format BGR dalam sintaks ASS: &H00BBGGRR&)
SUBTITLE_COLORS = {
    "OPUS_GREEN": "&H0066FF00&",    # RGB #00FF66 -> BGR: 66, FF, 00
    "SALMON_PINK": "&H007280FA&",   # RGB #FA8072 -> BGR: 72, 80, FA
    "CYBER_YELLOW": "&H0000E6FF&",  # RGB #FFE600 -> BGR: 00, E6, FF
}


def format_ass_time(seconds: float) -> str:
    """Format float seconds menjadi format timestamp ASS (H:MM:SS.cs)."""
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 99
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


def _build_dialogue_events(
    normalized_words: List[Dict[str, Any]],
    style_mode: str,
    highlight_color: str,
    chunk_size: int = 3
) -> List[str]:
    """Menghasilkan baris Dialogue ASS untuk kumpulan kata yang sudah dinormalisasi waktunya."""
    dialogue_lines: List[str] = []
    chunks = [
        normalized_words[i: i + chunk_size]
        for i in range(0, len(normalized_words), chunk_size)
    ]

    for chunk in chunks:
        if not chunk:
            continue

        for active_idx, active_word in enumerate(chunk):
            w_start = format_ass_time(active_word["start"])
            w_end = format_ass_time(active_word["end"])

            formatted_words = []
            for idx, item in enumerate(chunk):
                w_str = item["word"]
                if style_mode == "minimal":
                    if idx == active_idx:
                        formatted_words.append(f"{{\\c&H00FFFFFF&\\b1}}{w_str}{{\\r}}")
                    else:
                        formatted_words.append(f"{{\\c&H00DCDCDC&\\b0}}{w_str}{{\\r}}")
                else:
                    # Preset Hormozi Pop: Kapital tebal + pop-bounce + highlight warna
                    if idx == active_idx:
                        formatted_words.append(
                            f"{{\\c{highlight_color}\\fscx100\\fscy100"
                            f"\\t(0,65,\\fscx122\\fscy122)\\t(65,140,\\fscx115\\fscy115)"
                            f"\\bord7\\3c&H00000000&}}{w_str}{{\\r}}"
                        )
                    else:
                        formatted_words.append(
                            f"{{\\c&H00FFFFFF&\\fscx100\\fscy100\\bord6\\3c&H00000000&}}{w_str}{{\\r}}"
                        )

            line_content = " ".join(formatted_words)
            dialogue_lines.append(f"Dialogue: 0,{w_start},{w_end},Default,,0,0,0,,{line_content}")

    return dialogue_lines


def generate_ass_subtitle_file(
    words: List[WordTiming],
    output_path: Path,
    hook_banner: Optional[str] = None,
    color_scheme: str = "OPUS_GREEN",
    clip_start_offset: float = 0.0,
    aspect_ratio: str = "9:16",
    subtitle_style: str = "hormozi",
    teaser_hook_start: Optional[float] = None,
    teaser_hook_end: Optional[float] = None,
    teaser_duration: float = 0.0
) -> Path:
    """
    Menghasilkan file subtitle .ass dengan dukungan preset gaya:
    - "hormozi": Kuning/Hijau pop-bounce kapital besar ala Hormozi / OpusClip.
    - "minimal": Putih bersih modern dengan bayangan halus dan case natural.
    - "none": Tanpa subtitle burn-in.
    Mendukung sinkronisasi otomatis untuk segmen Non-Linear Teaser Hook di awal klip.
    """
    style_mode = (subtitle_style or "hormozi").strip().lower()
    highlight_color = SUBTITLE_COLORS.get(color_scheme.upper(), "&H0066FF00&")
    is_landscape = (aspect_ratio == "16:9")

    play_res_x = 1920 if is_landscape else 1080
    play_res_y = 1080 if is_landscape else 1920

    if style_mode == "minimal":
        font_name = "Arial"
        font_size = 38 if is_landscape else 44
        margin_v = 95 if is_landscape else 255
        bold_flag = 0
        outline_val = 2
        shadow_val = 2
        outline_color = "&H90000000"
        back_color = "&H60000000"
    else:
        font_name = "Arial Black"
        font_size = 46 if is_landscape else 56
        margin_v = 110 if is_landscape else 260
        bold_flag = -1
        outline_val = 6
        shadow_val = 3
        outline_color = "&H00000000"
        back_color = "&H90000000"

    ass_header = f"""[Script Info]
Title: IndoClip Pro Animated Subtitles
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {play_res_x}
PlayResY: {play_res_y}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H00FFFFFF,{outline_color},{back_color},{bold_flag},0,0,0,100,100,0,0,1,{outline_val},{shadow_val},2,40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    dialogue_lines: List[str] = []

    if style_mode != "none":
        # 1. Jika ada segmen Non-Linear Teaser Hook di [0, teaser_duration], tampilkan subtitlenya juga
        if (
            teaser_duration > 0.0
            and teaser_hook_start is not None
            and teaser_hook_end is not None
        ):
            shifted_t_start = teaser_hook_start + teaser_duration
            shifted_t_end = teaser_hook_end + teaser_duration
            teaser_words: List[Dict[str, Any]] = []
            for w in words:
                if (shifted_t_start - 0.15) <= w.start and w.end <= (shifted_t_end + 0.25):
                    rel_s = max(0.0, w.start - shifted_t_start)
                    rel_e = min(teaser_duration, max(rel_s + 0.08, w.end - shifted_t_start))
                    if rel_s < teaser_duration:
                        word_txt = w.word.strip()
                        if style_mode != "minimal":
                            word_txt = word_txt.upper()
                        if word_txt:
                            teaser_words.append({
                                "word": word_txt,
                                "start": rel_s,
                                "end": rel_e
                            })
            if teaser_words:
                dialogue_lines.extend(
                    _build_dialogue_events(
                        teaser_words,
                        style_mode=style_mode,
                        highlight_color=highlight_color,
                        chunk_size=3
                    )
                )

        # 2. Kata-kata klip utama (sudah digeser +teaser_duration bila ada teaser)
        normalized_words: List[Dict[str, Any]] = []
        for w in words:
            start_rel = max(0.0, w.start - clip_start_offset)
            end_rel = max(start_rel + 0.1, w.end - clip_start_offset)
            word_txt = w.word.strip()
            if style_mode != "minimal":
                word_txt = word_txt.upper()
            if word_txt:
                normalized_words.append({
                    "word": word_txt,
                    "start": start_rel,
                    "end": end_rel
                })

        dialogue_lines.extend(
            _build_dialogue_events(
                normalized_words,
                style_mode=style_mode,
                highlight_color=highlight_color,
                chunk_size=3
            )
        )

    full_content = ass_header + "\n".join(dialogue_lines) + "\n"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(full_content)

    logger.info(
        f"Generated ASS subtitle file ({style_mode}): {output_path.name} with {len(dialogue_lines)} events."
    )
    return output_path
