"""
Sightline — Broadcast Esports Showreel Motion Graphics Generator (1080p, < 3:00)
Sky's The Limit 2026: Cloud9 x JetBrains Hackathon

Combines:
  - Real 1920x1080 live footage captured from the working Sightline web app
  - Animated kinetic typography, Ken Burns camera motion, slash transitions,
    lower-third broadcast ribbons, and an animated architecture schematic
  - Crisp English voiceover narration (edge-tts)
  - 100% original synthesized tactical esports soundtrack (numpy DSP)
  - H.264 High Profile 1080p30 + AAC 48kHz stereo output via FFmpeg
"""

from __future__ import annotations

import asyncio
import json
import math
import pathlib
import subprocess
import sys
import wave
from typing import Any

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD_DIR = REPO_ROOT / "video_build"
CAP_DIR = BUILD_DIR / "captures"
AUDIO_DIR = BUILD_DIR / "audio"
FONT_DIR = BUILD_DIR / "fonts"
MANIFEST_PATH = REPO_ROOT / "public" / "data" / "manifest.json"
OUT_VIDEO = BUILD_DIR / "sightline_showreel_1080p.mp4"

W, H = 1920, 1080
FPS = 24
LIVE_URL = "sightline.wood-vertebra-d37.workers.dev"

# Palette matching Sightline Web App
BG_DARK = (10, 16, 26)
BG_PANEL = (16, 25, 40)
C9_AZURE = (0, 174, 239)
VAL_CRIMSON = (255, 70, 85)
SIG_AMBER = (245, 184, 65)
SIG_MINT = (44, 232, 162)
INK_WHITE = (241, 246, 252)
INK_MUTED = (145, 172, 204)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def ffprobe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


async def generate_voiceovers(scenes: list[dict[str, Any]]) -> list[float]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    voices = ["en-US-BrianNeural", "en-US-GuyNeural", "en-US-ChristopherNeural"]
    durations = []
    for i, sc in enumerate(scenes):
        out_mp3 = AUDIO_DIR / f"vo_{i:02d}.mp3"
        if out_mp3.exists() and out_mp3.stat().st_size > 1000:
            dur = ffprobe_duration(out_mp3)
            durations.append(dur)
            print(f"  [vo] Reusing Scene {i+1} ({sc['id']}): {dur:.2f}s", flush=True)
            continue
        text = sc["narration"].replace("—", ", ")
        last_err = None
        for v in voices:
            try:
                comm = edge_tts.Communicate(text, voice=v, rate="+5%")
                await comm.save(str(out_mp3))
                last_err = None
                break
            except Exception as e:
                last_err = e
        if last_err is not None:
            raise last_err
        dur = ffprobe_duration(out_mp3)
        durations.append(dur)
        print(f"  [vo] Scene {i+1} ({sc['id']}): {dur:.2f}s", flush=True)
    return durations


def synthesize_soundtrack(total_sec: float, cut_times: list[float], vo_windows: list[tuple[float, float]]) -> pathlib.Path:
    """Generate a 100% original 118 BPM tactical esports synth pulse + risers + sub-hits."""
    sr = 48000
    n = int(total_sec * sr)
    t = np.linspace(0, total_sec, n, endpoint=False, dtype=np.float32)

    bpm = 118.0
    beat_sec = 60.0 / bpm
    beat_phase = (t % beat_sec) / beat_sec
    eighth_phase = (t % (beat_sec / 2.0)) / (beat_sec / 2.0)

    # 4-bar minor esports chord progression: E1 (41.2Hz), C1 (32.7Hz), D1 (36.7Hz), B0 (30.87Hz)
    bar_idx = ((t / (beat_sec * 4.0)).astype(np.int32)) % 4
    bass_freqs = np.array([41.203, 32.703, 36.708, 30.868], dtype=np.float32)[bar_idx]
    pad_roots = np.array([164.81, 130.81, 146.83, 123.47], dtype=np.float32)[bar_idx]

    # Phase integration for click-free frequency transitions
    bass_ph = np.cumsum(2.0 * np.pi * bass_freqs / sr)
    # Punchy sidechained sub-bass + harmonic warmth
    sidechain = np.clip((beat_phase - 0.06) / 0.25, 0.12, 1.0)
    eighth_gate = np.exp(-eighth_phase * 4.2)
    bass = (0.55 * np.sin(bass_ph) + 0.22 * np.sin(2.0 * bass_ph) + 0.1 * np.sin(3.0 * bass_ph)) * (0.45 + 0.55 * eighth_gate) * sidechain

    # Atmospheric tactical pad (minor triad fifth + octave)
    p1 = np.cumsum(2.0 * np.pi * pad_roots / sr)
    p2 = np.cumsum(2.0 * np.pi * (pad_roots * 1.1892) / sr)  # minor 3rd
    p3 = np.cumsum(2.0 * np.pi * (pad_roots * 1.4983) / sr)  # perfect 5th
    shimmer = 0.75 + 0.25 * np.sin(2.0 * np.pi * 0.22 * t)
    pad = 0.14 * (np.sin(p1) + 0.7 * np.sin(p2) + 0.65 * np.sin(p3)) * shimmer * sidechain

    # Subtle pulsing arpeggio sparkle
    arp_step = ((t / (beat_sec / 4.0)).astype(np.int32)) % 4
    arp_mult = np.array([1.0, 1.4983, 2.0, 1.1892], dtype=np.float32)[arp_step]
    arp_ph = np.cumsum(2.0 * np.pi * (pad_roots * 2.0 * arp_mult) / sr)
    arp_env = np.exp(-((t % (beat_sec / 4.0)) / (beat_sec / 4.0)) * 7.5)
    arp = 0.07 * np.sin(arp_ph) * arp_env

    # Soft tight kick on beats 1 and 3 + crisp subtle hi-hat on 8ths
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(n).astype(np.float32)
    kick_env = np.exp(-beat_phase * 14.0)
    kick_freq = 42.0 + 95.0 * np.exp(-beat_phase * 28.0)
    kick = 0.32 * np.sin(np.cumsum(2.0 * np.pi * kick_freq / sr)) * kick_env

    hat_env = np.exp(-eighth_phase * 38.0)
    # High-pass noise via simple first difference
    hp_noise = np.diff(noise, prepend=0.0)
    hat = 0.045 * hp_noise * hat_env

    mix = bass + pad + arp + kick + hat

    # Add cinematic sub-impact hits + subtle air whoosh at every scene transition
    for ct in cut_times:
        c_idx = int(ct * sr)
        # 0.45s riser before cut
        r_len = int(0.45 * sr)
        r0 = max(0, c_idx - r_len)
        r1 = min(n, c_idx)
        if r1 > r0:
            rt = np.linspace(0.0, 1.0, r1 - r0, dtype=np.float32)
            mix[r0:r1] += 0.11 * hp_noise[r0:r1] * (rt ** 2.4)
        # 0.55s sub hit on cut
        h_len = int(0.55 * sr)
        h0 = max(0, c_idx)
        h1 = min(n, c_idx + h_len)
        if h1 > h0:
            ht = np.linspace(0.0, (h1 - h0) / sr, h1 - h0, dtype=np.float32)
            h_f = 38.0 + 75.0 * np.exp(-ht * 16.0)
            mix[h0:h1] += 0.42 * np.sin(np.cumsum(2.0 * np.pi * h_f / sr)) * np.exp(-ht * 6.5)

    # Smooth ducking envelope: 0.22 under voiceover, 0.58 on intro/outro & gaps
    duck = np.full(n, 0.52, dtype=np.float32)
    for vs, ve in vo_windows:
        i0 = max(0, int((vs - 0.18) * sr))
        i1 = min(n, int((ve + 0.22) * sr))
        duck[i0:i1] = 0.18
    # Smooth duck curve with moving average (~0.18s)
    k = int(0.18 * sr)
    kernel = np.ones(k, dtype=np.float32) / k
    duck = np.convolve(duck, kernel, mode="same")

    # Global fade in/out
    fade_in = np.minimum(1.0, t / 1.2)
    fade_out = np.minimum(1.0, np.maximum(0.0, (total_sec - t) / 2.2))
    mix = mix * duck * fade_in * fade_out

    # Gentle stereo width + soft limiter
    left = np.tanh(mix * 0.92)
    right = np.tanh((mix + 0.04 * np.roll(pad, 480) - 0.03 * np.roll(arp, 320)) * 0.92)
    stereo = np.stack([left, right], axis=1)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    out_wav = AUDIO_DIR / "soundtrack.wav"
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def mix_audio(soundtrack_wav: pathlib.Path, vo_paths: list[tuple[pathlib.Path, float]], total_sec: float) -> pathlib.Path:
    out_m4a = AUDIO_DIR / "final_mix.m4a"
    cmd = ["ffmpeg", "-y", "-i", str(soundtrack_wav)]
    for p, _ in vo_paths:
        cmd.extend(["-i", str(p)])
    filters = ["[0:a]volume=0.85[bg]"]
    labels = ["[bg]"]
    for idx, (_, start_s) in enumerate(vo_paths, 1):
        delay_ms = int(start_s * 1000)
        filters.append(
            f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.22,adelay={delay_ms}|{delay_ms}[vo{idx}]"
        )
        labels.append(f"[vo{idx}]")
    filters.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[outa]"
    )
    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", "[outa]",
        "-t", f"{total_sec:.3f}",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        str(out_m4a),
    ])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_m4a


# ---------------------------------------------------------------------------
# Showreel Visual Frame Compositor (1920x1080 Broadcast Motion Graphics)
# ---------------------------------------------------------------------------
class ShowreelRenderer:
    def __init__(self, manifest: dict[str, Any]):
        self.manifest = manifest
        self.prov = manifest["provenance"]

        self.f_hero = load_font("ChakraPetch-Bold.ttf", 112)
        self.f_h1 = load_font("ChakraPetch-Bold.ttf", 58)
        self.f_h2 = load_font("ChakraPetch-SemiBold.ttf", 36)
        self.f_h3 = load_font("ChakraPetch-SemiBold.ttf", 26)
        self.f_body = load_font("PlusJakartaSans-Medium.ttf", 26)
        self.f_small = load_font("PlusJakartaSans-Medium.ttf", 21)
        self.f_mono = load_font("JetBrainsMono-Medium.ttf", 21)
        self.f_mono_sm = load_font("JetBrainsMono-Medium.ttf", 17)
        self.f_stat = load_font("ChakraPetch-Bold.ttf", 64)

        # Pre-render static midnight broadcast backdrop with subtle blueprint grid & radial glow
        self.backdrop = self._make_backdrop()

        # Preload real live app captures
        self.caps: dict[str, Image.Image] = {}
        for p in sorted(CAP_DIR.glob("*.png")):
            self.caps[p.stem] = Image.open(p).convert("RGB")

    def _make_backdrop(self) -> Image.Image:
        img = Image.new("RGB", (W, H), BG_DARK)
        arr = np.zeros((H, W, 3), dtype=np.float32)
        arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = BG_DARK
        yy, xx = np.mgrid[0:H, 0:W]
        # Top-center Cloud9 Azure glow
        d1 = ((xx - W * 0.5) / 860.0) ** 2 + ((yy - H * 0.05) / 520.0) ** 2
        g1 = np.exp(-d1 * 1.4)
        # Bottom-right VALORANT Crimson glow
        d2 = ((xx - W * 0.88) / 680.0) ** 2 + ((yy - H * 0.95) / 480.0) ** 2
        g2 = np.exp(-d2 * 1.6)
        arr[:, :, 0] += g1 * 4 + g2 * 36
        arr[:, :, 1] += g1 * 34 + g2 * 8
        arr[:, :, 2] += g1 * 56 + g2 * 16
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

        dr = ImageDraw.Draw(img, "RGBA")
        # Blueprint telemetry grid
        for x in range(0, W, 64):
            dr.line([(x, 0), (x, H)], fill=(135, 195, 255, 10), width=1)
        for y in range(0, H, 64):
            dr.line([(0, y), (W, y)], fill=(135, 195, 255, 10), width=1)
        return img

    def draw_hud_chrome(self, img: Image.Image, global_progress: float, scene_idx: int, total_scenes: int, tag: str) -> None:
        dr = ImageDraw.Draw(img, "RGBA")
        # Top thin broadcast bar
        dr.rectangle([(0, 0), (W, 5)], fill=(20, 34, 54, 220))
        bar_w = int(W * global_progress)
        if bar_w > 0:
            dr.rectangle([(0, 0), (bar_w, 5)], fill=(*C9_AZURE, 255))
            dr.rectangle([(max(0, bar_w - 40), 0), (bar_w, 5)], fill=(*VAL_CRIMSON, 255))

        # Top-right subtle broadcast stamp
        stamp = f"SKY'S THE LIMIT 2026  |  {tag}"
        tb = dr.textbbox((0, 0), stamp, font=self.f_mono_sm)
        tw = tb[2] - tb[0]
        dr.rounded_rectangle([(W - tw - 54, 22), (W - 28, 52)], radius=4, fill=(10, 16, 26, 200), outline=(0, 174, 239, 95), width=1)
        dr.text((W - tw - 41, 27), stamp, font=self.f_mono_sm, fill=(*INK_MUTED, 235))

        # Bottom-right chapter dots
        for i in range(total_scenes):
            cx = W - 36 - (total_scenes - 1 - i) * 20
            cy = H - 26
            r = 5 if i == scene_idx else 3
            col = (*C9_AZURE, 255) if i == scene_idx else (120, 150, 185, 120)
            dr.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=col)

    def draw_lower_third(self, img: Image.Image, local_t: float, badge: str, title: str, subtitle: str, accent=C9_AZURE) -> None:
        p = ease_out_cubic(local_t / 0.55)
        offset_x = int((1.0 - p) * -120)
        alpha = int(245 * p)
        if alpha <= 5:
            return
        dr = ImageDraw.Draw(img, "RGBA")
        x0, y0 = 44 + offset_x, H - 156
        bw, bh = 860, 114
        # Slanted broadcast panel
        poly = [(x0, y0), (x0 + bw, y0), (x0 + bw - 26, y0 + bh), (x0, y0 + bh)]
        dr.polygon(poly, fill=(10, 17, 29, int(alpha * 0.92)), outline=(*accent, int(alpha * 0.72)))
        # Bold left vertical accent bar
        dr.rectangle([(x0, y0), (x0 + 7, y0 + bh)], fill=(*accent, alpha))
        # Badge pill
        dr.text((x0 + 26, y0 + 13), badge, font=self.f_mono_sm, fill=(*accent, alpha))
        dr.text((x0 + 26, y0 + 38), title, font=self.f_h2, fill=(*INK_WHITE, alpha))
        dr.text((x0 + 26, y0 + 81), subtitle, font=self.f_small, fill=(*INK_MUTED, alpha))

    def draw_slash_wipe(self, img: Image.Image, t_norm: float) -> None:
        """Crisp diagonal broadcast slash transition across the screen (0..1)."""
        if t_norm <= 0.0 or t_norm >= 1.0:
            return
        dr = ImageDraw.Draw(img, "RGBA")
        cx = int(-400 + (W + 1000) * ease_in_out_cubic(t_norm))
        slant = 280
        # Azure lead blade + Crimson core blade
        dr.polygon([(cx - 120, 0), (cx + 90, 0), (cx + 90 - slant, H), (cx - 120 - slant, H)], fill=(*C9_AZURE, 210))
        dr.polygon([(cx - 60, 0), (cx + 25, 0), (cx + 25 - slant, H), (cx - 60 - slant, H)], fill=(*VAL_CRIMSON, 235))

    def composite_live_viewport(
        self,
        base: Image.Image,
        cap_img: Image.Image,
        zoom_start: float,
        zoom_end: float,
        focus_xy: tuple[float, float],
        progress: float,
        accent=C9_AZURE,
        inset_pad: int = 44,
    ) -> None:
        """Smooth Ken Burns camera glide over real 1920x1080 live Sightline footage inside a crisp broadcast frame."""
        z = zoom_start + (zoom_end - zoom_start) * ease_in_out_cubic(progress)
        cw, ch = cap_img.size
        crop_w = cw / z
        crop_h = ch / z
        fx, fy = focus_xy
        cx = fx * cw
        cy = fy * ch
        x0 = max(0.0, min(cw - crop_w, cx - crop_w / 2.0))
        y0 = max(0.0, min(ch - crop_h, cy - crop_h / 2.0))
        cropped = cap_img.crop((int(x0), int(y0), int(x0 + crop_w), int(y0 + crop_h)))

        frame_w = W - inset_pad * 2
        frame_h = H - inset_pad * 2 - 22
        resized = cropped.resize((frame_w, frame_h), Image.Resampling.BILINEAR)

        px, py = inset_pad, inset_pad + 14
        # Crisp glowing viewport border + corner brackets
        dr = ImageDraw.Draw(base, "RGBA")
        dr.rounded_rectangle(
            [(px - 4, py - 4), (px + frame_w + 4, py + frame_h + 4)],
            radius=10,
            fill=(0, 0, 0, 140),
            outline=(*accent, 145),
            width=2,
        )
        base.paste(resized, (px, py))

        # Tactical corner brackets
        dr = ImageDraw.Draw(base, "RGBA")
        bl = 28
        for (bx, by, dx, dy) in [
            (px - 2, py - 2, 1, 1),
            (px + frame_w + 2, py - 2, -1, 1),
            (px - 2, py + frame_h + 2, 1, -1),
            (px + frame_w + 2, py + frame_h + 2, -1, -1),
        ]:
            dr.line([(bx, by), (bx + dx * bl, by)], fill=(*accent, 255), width=4)
            dr.line([(bx, by), (bx, by + dy * bl)], fill=(*accent, 255), width=4)

    # ---- Scene Renderers ----

    def render_intro(self, local_t: float, dur: float) -> Image.Image:
        img = self.backdrop.copy()
        dr = ImageDraw.Draw(img, "RGBA")

        # Animated spinning tactical reticle behind title
        cx, cy = W // 2, 390
        ang = local_t * 38.0
        r_outer = int(210 + 18 * math.sin(local_t * 2.2))
        dr.arc([(cx - r_outer, cy - r_outer), (cx + r_outer, cy + r_outer)], ang, ang + 75, fill=(*C9_AZURE, 110), width=3)
        dr.arc([(cx - r_outer, cy - r_outer), (cx + r_outer, cy + r_outer)], ang + 180, ang + 255, fill=(*VAL_CRIMSON, 110), width=3)
        r_in = 148
        dr.arc([(cx - r_in, cy - r_in), (cx + r_in, cy + r_in)], -ang * 1.4, -ang * 1.4 + 120, fill=(*SIG_AMBER, 85), width=2)

        # Kinetic title entrance
        p1 = ease_out_cubic(local_t / 0.85)
        y_off = int((1.0 - p1) * 44)
        a1 = int(255 * p1)

        # Top pill
        pill = "CLOUD9 x JETBRAINS  //  CATEGORY 1: VALORANT TACTICAL SCOUTING"
        pb = dr.textbbox((0, 0), pill, font=self.f_mono)
        pw = pb[2] - pb[0]
        dr.rounded_rectangle([(cx - pw // 2 - 22, 175 + y_off), (cx + pw // 2 + 22, 217 + y_off)], radius=6, fill=(0, 174, 239, int(a1 * 0.16)), outline=(*C9_AZURE, int(a1 * 0.7)), width=2)
        dr.text((cx - pw // 2, 183 + y_off), pill, font=self.f_mono, fill=(*C9_AZURE, a1))

        # Hero Wordmark
        title = "SIGHTLINE"
        tb = dr.textbbox((0, 0), title, font=self.f_hero)
        tw = tb[2] - tb[0]
        dr.text((cx - tw // 2, 245 + y_off), title, font=self.f_hero, fill=(*INK_WHITE, a1))

        # Accent underline expanding outward
        bar_half = int(260 * ease_out_cubic((local_t - 0.35) / 0.7))
        if bar_half > 2:
            dr.rectangle([(cx - bar_half, 382), (cx + bar_half, 388)], fill=(*C9_AZURE, 255))
            dr.rectangle([(cx - bar_half // 3, 382), (cx + bar_half // 3, 388)], fill=(*VAL_CRIMSON, 255))

        sub = "Automated Utility Heatmaps, Aim Vectors & Operator Profiling for Cloud9 Coaches"
        sb = dr.textbbox((0, 0), sub, font=self.f_h2)
        sw = sb[2] - sb[0]
        a2 = int(255 * ease_out_cubic((local_t - 0.5) / 0.7))
        dr.text((cx - sw // 2, 412), sub, font=self.f_h2, fill=(*INK_MUTED, a2))

        # 4 Animated Rolling Corpus Counters from REAL manifest.json
        p_cnt = ease_out_cubic((local_t - 1.2) / 1.8)
        stats = [
            (int(self.prov["gamesAnalyzed"] * p_cnt), "OFFICIAL PRO MAPS", C9_AZURE),
            (int(self.prov["utilityCastsAnalyzed"] * p_cnt), "UTILITY CASTS MAPPED", SIG_AMBER),
            (int(self.prov["buyPhaseSetupsCaptured"] * p_cnt), "BUY-PHASE SETUPS", SIG_MINT),
            (int(self.prov["operatorRoundsTracked"] * p_cnt), "OPERATOR ROUNDS", VAL_CRIMSON),
        ]
        card_w, card_h, gap = 365, 165, 30
        total_w = 4 * card_w + 3 * gap
        sx = (W - total_w) // 2
        sy = 560
        for idx, (val, label, col) in enumerate(stats):
            cp = ease_out_cubic((local_t - (1.0 + idx * 0.16)) / 0.65)
            cy_off = int((1.0 - cp) * 35)
            ca = int(255 * cp)
            x0 = sx + idx * (card_w + gap)
            y0 = sy + cy_off
            dr.rounded_rectangle([(x0, y0), (x0 + card_w, y0 + card_h)], radius=8, fill=(16, 25, 40, int(ca * 0.9)), outline=(*col, int(ca * 0.55)), width=2)
            dr.rectangle([(x0, y0), (x0 + card_w, y0 + 5)], fill=(*col, ca))
            val_s = f"{val:,}"
            dr.text((x0 + 26, y0 + 28), val_s, font=self.f_stat, fill=(*col, ca))
            dr.text((x0 + 26, y0 + 114), label, font=self.f_mono_sm, fill=(*INK_MUTED, ca))

        # Bottom source strip
        src = "VCT AMERICAS 2025  |  MASTERS TORONTO  |  GAME CHANGERS 2025–2026  |  POWERED BY GRID"
        fb = dr.textbbox((0, 0), src, font=self.f_mono_sm)
        dr.text(((W - (fb[2] - fb[0])) // 2, 840), src, font=self.f_mono_sm, fill=(*INK_MUTED, int(200 * ease_out_cubic((local_t - 1.6) / 0.8))))
        return img

    def render_dual_capture(
        self,
        local_t: float,
        dur: float,
        cap_a: str,
        cap_b: str,
        zoom_a: tuple[float, float, tuple[float, float]],
        zoom_b: tuple[float, float, tuple[float, float]],
        badge: str,
        title: str,
        subtitle: str,
        accent=C9_AZURE,
    ) -> Image.Image:
        img = self.backdrop.copy()
        split_t = dur * 0.48
        if local_t < split_t:
            p = local_t / max(0.01, split_t)
            self.composite_live_viewport(img, self.caps[cap_a], zoom_a[0], zoom_a[1], zoom_a[2], p, accent=accent)
        else:
            p = (local_t - split_t) / max(0.01, dur - split_t)
            self.composite_live_viewport(img, self.caps[cap_b], zoom_b[0], zoom_b[1], zoom_b[2], p, accent=accent)

        # Quick slash transition right at split_t
        wipe_w = 0.42
        if abs(local_t - split_t) < wipe_w / 2:
            self.draw_slash_wipe(img, (local_t - (split_t - wipe_w / 2)) / wipe_w)

        self.draw_lower_third(img, local_t, badge, title, subtitle, accent=accent)
        return img

    def render_architecture(self, local_t: float, dur: float) -> Image.Image:
        img = self.backdrop.copy()
        split_t = dur * 0.44
        if local_t < split_t:
            p = local_t / max(0.01, split_t)
            self.composite_live_viewport(img, self.caps["09_evidence_ledger"], 1.0, 1.12, (0.55, 0.55), p, accent=SIG_MINT)
            self.draw_lower_third(
                img,
                local_t,
                "05 // DATA HYGIENE & EVIDENCE LEDGER",
                "Verified GRID Telemetry Provenance",
                "Zero raw GRID files committed — 5 Hz precision audit & rollback filtering",
                accent=SIG_MINT,
            )
            return img

        # Animated 4-Stage Architecture Flow Schematic + JetBrains WebStorm Spotlight
        st = local_t - split_t
        dr = ImageDraw.Draw(img, "RGBA")
        hdr = "ENGINEERING ARCHITECTURE & JETBRAINS WORKFLOW"
        hb = dr.textbbox((0, 0), hdr, font=self.f_h1)
        dr.text(((W - (hb[2] - hb[0])) // 2, 86), hdr, font=self.f_h1, fill=(*INK_WHITE, 255))

        sub = "Streaming Zstandard ETL  +  JetBrains WebStorm 2026.3.2 Static Inspections  +  Cloudflare Edge"
        sb = dr.textbbox((0, 0), sub, font=self.f_body)
        dr.text(((W - (sb[2] - sb[0])) // 2, 162), sub, font=self.f_body, fill=(*INK_MUTED, 235))

        nodes = [
            ("GRID DATA LAYER", "External $STL_DATA_DIR", ["155 Official VAL Series", "val-ability-supplements", "Never committed to Git"], C9_AZURE),
            ("STREAMING PYTHON ETL", "pipeline/build_scouting_data.py", ["C-speed .jsonl.zst stream", "in_grid:false Buy-Phase fix", "Verified (u,v) calibration"], SIG_AMBER),
            ("JETBRAINS WEBSTORM", "2026.3.2 + .idea/ Config", ["TypeScript + ARIA inspect", "Shared Run Configurations", "AI_SHOWCASE.md workflow"], VAL_CRIMSON),
            ("CLOUDFLARE EDGE SPA", "React 19 + High-DPI Canvas", ["Gaussian KDE Heatmaps", "SVG Sightline Rays", "Instant Global Judging URL"], SIG_MINT),
        ]

        nw, nh, gap = 385, 360, 56
        total_w = 4 * nw + 3 * gap
        sx = (W - total_w) // 2
        ny = 290

        # Draw animated glowing connectors with moving data pulses
        for i in range(3):
            x1 = sx + i * (nw + gap) + nw
            x2 = x1 + gap
            ym = ny + nh // 2
            dr.line([(x1, ym), (x2, ym)], fill=(*C9_AZURE, 130), width=4)
            pulse = (st * 1.4 - i * 0.25) % 1.0
            px = int(x1 + pulse * gap)
            dr.ellipse([(px - 7, ym - 7), (px + 7, ym + 7)], fill=(*SIG_MINT, 255))

        for i, (tag, subtitle_n, bullets, col) in enumerate(nodes):
            np_ = ease_out_cubic((st - i * 0.22) / 0.55)
            y_off = int((1.0 - np_) * 45)
            a = int(255 * np_)
            x0 = sx + i * (nw + gap)
            y0 = ny + y_off
            dr.rounded_rectangle([(x0, y0), (x0 + nw, y0 + nh)], radius=10, fill=(16, 25, 40, int(a * 0.94)), outline=(*col, int(a * 0.8)), width=2)
            dr.rectangle([(x0, y0), (x0 + nw, y0 + 7)], fill=(*col, a))
            dr.text((x0 + 24, y0 + 28), f"STAGE 0{i+1}", font=self.f_mono_sm, fill=(*col, a))
            dr.text((x0 + 24, y0 + 58), tag, font=self.f_h3, fill=(*INK_WHITE, a))
            dr.text((x0 + 24, y0 + 100), subtitle_n, font=self.f_mono_sm, fill=(*INK_MUTED, a))
            dr.line([(x0 + 24, y0 + 140), (x0 + nw - 24, y0 + 140)], fill=(145, 194, 255, int(a * 0.2)), width=1)
            for bi, b in enumerate(bullets):
                dr.ellipse([(x0 + 26, y0 + 168 + bi * 52), (x0 + 35, y0 + 177 + bi * 52)], fill=(*col, a))
                dr.text((x0 + 48, y0 + 160 + bi * 52), b, font=self.f_small, fill=(*INK_WHITE, a))

        # License compliance footer bar
        foot = "MIT OPEN-SOURCE REPOSITORY   |   ZERO RAW GRID DATA REDISTRIBUTED   |   PRE-AGGREGATED COACHING BENCHMARK"
        fb = dr.textbbox((0, 0), foot, font=self.f_mono_sm)
        dr.rounded_rectangle([(W // 2 - (fb[2] - fb[0]) // 2 - 28, 760), (W // 2 + (fb[2] - fb[0]) // 2 + 28, 814)], radius=6, fill=(16, 25, 40, 220), outline=(*SIG_MINT, 140), width=1)
        dr.text(((W - (fb[2] - fb[0])) // 2, 777), foot, font=self.f_mono_sm, fill=(*SIG_MINT, 240))
        return img

    def render_outro(self, local_t: float, dur: float) -> Image.Image:
        img = self.backdrop.copy()
        dr = ImageDraw.Draw(img, "RGBA")
        cx, cy = W // 2, H // 2 - 50
        p = ease_out_cubic(local_t / 0.8)
        a = int(255 * p)

        # Animated subtle target rings
        ang = local_t * 24.0
        dr.arc([(cx - 260, cy - 260), (cx + 260, cy + 260)], ang, ang + 110, fill=(*C9_AZURE, 95), width=3)
        dr.arc([(cx - 260, cy - 260), (cx + 260, cy + 260)], ang + 180, ang + 290, fill=(*VAL_CRIMSON, 95), width=3)

        title = "SIGHTLINE"
        tb = dr.textbbox((0, 0), title, font=self.f_hero)
        dr.text((cx - (tb[2] - tb[0]) // 2, cy - 135), title, font=self.f_hero, fill=(*INK_WHITE, a))

        sub = "Built for Cloud9 VALORANT & Game Changers Coaches"
        sb = dr.textbbox((0, 0), sub, font=self.f_h2)
        dr.text((cx - (sb[2] - sb[0]) // 2, cy + 12), sub, font=self.f_h2, fill=(*C9_AZURE, a))

        # Live URL Pill
        url_txt = f"LIVE DEMO:  https://{LIVE_URL}"
        ub = dr.textbbox((0, 0), url_txt, font=self.f_h3)
        uw = ub[2] - ub[0]
        dr.rounded_rectangle([(cx - uw // 2 - 34, cy + 88), (cx + uw // 2 + 34, cy + 148)], radius=8, fill=(0, 174, 239, int(a * 0.2)), outline=(*C9_AZURE, a), width=2)
        dr.text((cx - uw // 2, cy + 102), url_txt, font=self.f_h3, fill=(*INK_WHITE, a))

        badges = "CATEGORY 1: VALORANT TACTICAL SCOUTING   •   BONUS: AI_SHOWCASE.MD   •   JETBRAINS WEBSTORM"
        bb = dr.textbbox((0, 0), badges, font=self.f_mono_sm)
        dr.text((cx - (bb[2] - bb[0]) // 2, cy + 195), badges, font=self.f_mono_sm, fill=(*SIG_AMBER, a))

        disc = "VALORANT is a trademark of Riot Games, Inc. Match data provided by GRID. Not endorsed by Riot Games."
        db = dr.textbbox((0, 0), disc, font=self.f_mono_sm)
        dr.text((cx - (db[2] - db[0]) // 2, H - 72), disc, font=self.f_mono_sm, fill=(*INK_MUTED, int(a * 0.7)))

        # Fade to black on final 1.2s
        rem = dur - local_t
        if rem < 1.2:
            fade = max(0.0, min(1.0, 1.0 - rem / 1.2))
            overlay = Image.new("RGBA", (W, H), (0, 0, 0, int(255 * fade)))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        return img


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    prov = manifest["provenance"]

    scenes = [
        {
            "id": "intro",
            "tag": "INTRO",
            "pad_before": 0.8,
            "pad_after": 0.9,
            "narration": (
                f"Meet Sightline — an automated VALORANT and Game Changers tactical scouting workbench built for Cloud9 coaches. "
                f"Powered by {prov['gamesAnalyzed']} official GRID pro maps and over {prov['utilityCastsAnalyzed'] // 1000} thousand spatial ability casts, "
                f"Sightline turns hours of manual VOD review into instant, evidence-backed decisions."
            ),
        },
        {
            "id": "utility",
            "tag": "UTILITY & PLACEABLES",
            "pad_before": 0.45,
            "pad_after": 0.65,
            "narration": (
                "Coaches don't want a chatbot — they want hard numbers on a calibrated tactical map. "
                "Sightline prioritizes placeable sentinel utility like Cypher trapwires, Killjoy alarmbots, and Vyse walls. "
                "Using Cloud9's 3D ability supplements, every glowing density cluster projects directional aim vectors, "
                "and clicking any callout reveals exact round ratios and sample sizes."
            ),
        },
        {
            "id": "buyphase_overlay",
            "tag": "BUY-PHASE & OVERLAY",
            "pad_before": 0.4,
            "pad_after": 0.65,
            "narration": (
                "Most parsers miss pre-round sentinel traps because off-grid freezetime casts have in-grid set to false. "
                "Sightline recovers those Buy-Phase setups automatically — letting coaches filter pre-barrier placements separately from live-round utility, "
                "and toggle an instant Cloud9 ghost overlay right on top of any opponent's minimap."
            ),
        },
        {
            "id": "operator",
            "tag": "OPERATOR PROFILER",
            "pad_before": 0.4,
            "pad_after": 0.65,
            "narration": (
                "Switch to the Operator and Heavy Weapon Profiler to map sniper economy and defensive posture. "
                "Sightline tracks Operator and Odin possession across full-buy rounds, identifies primary holders and patch-by-patch shifts, "
                "and separates aggressive forward angles in solid crimson from passive pixel holds in dashed Cloud9 azure — complete with duel ranges in meters."
            ),
        },
        {
            "id": "antistrat",
            "tag": "ANTI-STRAT & DOSSIER",
            "pad_before": 0.4,
            "pad_after": 0.65,
            "narration": (
                "From that spatial telemetry, Sightline synthesizes actionable Cloud9 anti-strat playbooks — flagging high-frequency trap clusters to pre-clear "
                "and predictable habits in Cloud9's own self-scouting. One click exports a ready-to-share pre-match Markdown dossier for coaches."
            ),
        },
        {
            "id": "architecture",
            "tag": "ARCHITECTURE & JETBRAINS",
            "pad_before": 0.4,
            "pad_after": 0.65,
            "narration": (
                "Under the hood, a streaming Python pipeline processes compressed GRID feeds locally without ever committing raw data, "
                "audits 5-hertz precision and rolled-back games in the Evidence Ledger, and is engineered and statically verified inside JetBrains WebStorm 2026 "
                "before deploying globally to Cloudflare Edge."
            ),
        },
        {
            "id": "outro",
            "tag": "SIGHTLINE",
            "pad_before": 0.45,
            "pad_after": 1.6,
            "narration": (
                "Sightline — built for Cloud9 VALORANT and Game Changers. Explore the live demo today."
            ),
        },
    ]

    print("[showreel] Generating narrator voiceovers via edge-tts...", flush=True)
    vo_durs = asyncio.run(generate_voiceovers(scenes))

    # Build timeline
    timeline = []
    vo_entries: list[tuple[pathlib.Path, float]] = []
    vo_windows: list[tuple[float, float]] = []
    cut_times: list[float] = []
    cursor = 0.0
    for i, (sc, vd) in enumerate(zip(scenes, vo_durs)):
        dur = sc["pad_before"] + vd + sc["pad_after"]
        start_t = cursor
        vo_start = start_t + sc["pad_before"]
        vo_end = vo_start + vd
        vo_entries.append((AUDIO_DIR / f"vo_{i:02d}.mp3", vo_start))
        vo_windows.append((vo_start, vo_end))
        if i > 0:
            cut_times.append(start_t)
        timeline.append((sc, start_t, dur))
        cursor += dur

    total_sec = cursor
    print(f"[showreel] Total showreel duration: {total_sec:.2f}s ({int(total_sec//60)}:{total_sec%60:04.1f}) — strictly under 3:00!", flush=True)
    assert total_sec < 176.0, f"Video duration {total_sec:.1f}s exceeds 3:00 limit!"

    final_audio = AUDIO_DIR / "final_mix.m4a"
    if not (final_audio.exists() and final_audio.stat().st_size > 100000):
        print("[showreel] Synthesizing original 118 BPM tactical esports soundtrack...", flush=True)
        st_wav = synthesize_soundtrack(total_sec, cut_times, vo_windows)
        final_audio = mix_audio(st_wav, vo_entries, total_sec)
    else:
        print(f"[showreel] Reusing mixed studio audio: {final_audio}", flush=True)

    print(f"[showreel] Rendering 1920x1080@{FPS}fps motion graphics frames to FFmpeg...", flush=True)
    renderer = ShowreelRenderer(manifest)
    total_frames = int(math.ceil(total_sec * FPS))

    ff_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", str(final_audio),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
        "-c:a", "copy",
        "-shortest",
        str(OUT_VIDEO),
    ]
    ff_log = BUILD_DIR / "ffmpeg.log"
    ff_err_f = ff_log.open("wb")
    ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_err_f)
    assert ff.stdin is not None

    for f_idx in range(total_frames):
        t_sec = f_idx / FPS
        # Find active scene
        s_idx = len(timeline) - 1
        for i, (_, st, sd) in enumerate(timeline):
            if st <= t_sec < st + sd:
                s_idx = i
                break
        sc, st, sd = timeline[s_idx]
        local_t = t_sec - st
        sid = sc["id"]

        if sid == "intro":
            frame = renderer.render_intro(local_t, sd)
        elif sid == "utility":
            frame = renderer.render_dual_capture(
                local_t, sd,
                "01_utility_placeables", "02_zone_focus_hud",
                (1.0, 1.18, (0.48, 0.50)),
                (1.04, 1.20, (0.62, 0.36)),
                "01 // PLACEABLES & AIM VECTORS",
                "Utility Placement & Ability Analysis Engine",
                "Calibrated minimap Gaussian KDE heatmaps + GRID 3D aim vectors + hard round ratios",
                accent=SIG_AMBER,
            )
        elif sid == "buyphase_overlay":
            frame = renderer.render_dual_capture(
                local_t, sd,
                "03_buy_phase_setups", "04_cloud9_ghost_overlay",
                (1.02, 1.18, (0.50, 0.56)),
                (1.0, 1.15, (0.48, 0.48)),
                "02 // PRE-BARRIER RECOVERY & OVERLAY",
                "Buy-Phase Sentinel Setups + Cloud9 Ghost Overlay",
                "Recovers off-grid freezetime traps & compares Cloud9 space control live on one map",
                accent=C9_AZURE,
            )
        elif sid == "operator":
            frame = renderer.render_dual_capture(
                local_t, sd,
                "05_operator_profiler", "06_operator_zone_hud",
                (1.0, 1.18, (0.52, 0.48)),
                (1.04, 1.22, (0.72, 0.46)),
                "03 // OPERATOR & ODIN SNIPER PROFILER",
                "Aggressive Forward vs. Passive Pixel-Angles",
                "Full-buy economy rates, primary holders, duel distances & patch-to-patch shifts",
                accent=VAL_CRIMSON,
            )
        elif sid == "antistrat":
            frame = renderer.render_dual_capture(
                local_t, sd,
                "07_antistrat_playbook", "08_coach_brief_dialog",
                (1.0, 1.10, (0.56, 0.42)),
                (1.0, 1.06, (0.50, 0.50)),
                "04 // ANTI-STRAT & SELF-SCOUT",
                "Automated Cloud9 Playbooks & Printable Coach Brief",
                "Evidence-cited counter-utility + Cloud9 self-scouting + one-click Markdown export",
                accent=C9_AZURE,
            )
        elif sid == "architecture":
            frame = renderer.render_architecture(local_t, sd)
        else:
            frame = renderer.render_outro(local_t, sd)

        # Scene entry slash wipe on scenes 1..6
        if s_idx > 0 and local_t < 0.36:
            renderer.draw_slash_wipe(frame, local_t / 0.36)

        renderer.draw_hud_chrome(frame, t_sec / total_sec, s_idx, len(timeline), sc["tag"])
        ff.stdin.write(frame.tobytes())

        if (f_idx + 1) % 200 == 0 or f_idx == total_frames - 1:
            print(f"  [render] {f_idx + 1}/{total_frames} frames ({100*(f_idx+1)/total_frames:.0f}%)", flush=True)

    ff.stdin.close()
    rc = ff.wait()
    ff_err_f.close()
    if rc != 0:
        print("[showreel] FFmpeg ERROR:\n", ff_log.read_text(encoding="utf-8", errors="ignore"), flush=True)
        sys.exit(rc)

    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[showreel] SUCCESS! Exported {OUT_VIDEO} ({mb:.1f} MB, {total_sec:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
