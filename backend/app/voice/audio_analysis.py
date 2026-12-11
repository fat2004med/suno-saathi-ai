"""Audio decoding, validation, quality analysis and preparation.

Uses PyAV (bundled FFmpeg wheels, works on Windows without installing FFmpeg) to
decode WAV/MP3/M4A/AAC/OGG/OPUS/FLAC/WEBM/3GP. Voice activity detection is a
light energy-based detector so no PyTorch download is needed; a Silero VAD
adapter can be plugged in later via `detect_speech_segments`.
"""
from __future__ import annotations

import io
import math
import wave
from dataclasses import dataclass, field

import numpy as np

ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "aac", "ogg", "oga", "opus", "flac", "webm", "3gp", "mp4", "amr"}
TARGET_SR = 16000


class AudioValidationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class AudioReport:
    duration_s: float
    sample_rate: int
    rms_db: float
    peak: float
    clipping_ratio: float
    speech_ratio: float
    speech_seconds: float
    quality_score: float
    issues: list[str] = field(default_factory=list)
    segments: list[tuple[float, float]] = field(default_factory=list)


def extension_of(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def decode_to_mono(data: bytes, target_sr: int = TARGET_SR, max_seconds: float | None = None) -> tuple[np.ndarray, int, int]:
    """Decode any supported container to mono float32 at target_sr.
    Returns (samples, target_sr, original_sr)."""
    import av  # local import keeps module import cheap

    if not data:
        raise AudioValidationError("empty_file", "The file is empty.")
    try:
        container = av.open(io.BytesIO(data))
    except Exception as e:  # noqa: BLE001
        raise AudioValidationError("unreadable", "This file could not be read. It may be corrupted or not an audio file.") from e
    try:
        streams = [s for s in container.streams if s.type == "audio"]
        if not streams:
            raise AudioValidationError("no_audio", "No audio track was found in this file.")
        stream = streams[0]
        orig_sr = stream.rate or target_sr
        resampler = av.AudioResampler(format="flt", layout="mono", rate=target_sr)
        chunks: list[np.ndarray] = []
        total = 0
        limit = int(max_seconds * target_sr) if max_seconds else None
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                arr = out.to_ndarray().reshape(-1).astype(np.float32)
                chunks.append(arr)
                total += arr.size
            if limit and total > limit:
                raise AudioValidationError("too_long", f"Recording is longer than the allowed {int(max_seconds)} seconds.")
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1).astype(np.float32))
    except AudioValidationError:
        raise
    except Exception as e:  # noqa: BLE001
        raise AudioValidationError("corrupted", "The audio data appears to be corrupted.") from e
    finally:
        container.close()
    if not chunks:
        raise AudioValidationError("empty_audio", "The recording contains no audio.")
    return np.concatenate(chunks), target_sr, int(orig_sr)


def detect_speech_segments(x: np.ndarray, sr: int, frame_ms: int = 30) -> tuple[np.ndarray, list[tuple[float, float]]]:
    """Energy-based VAD with an adaptive noise floor. Returns per-frame mask and segments (s)."""
    hop = int(sr * frame_ms / 1000)
    if x.size < hop:
        return np.zeros(0, dtype=bool), []
    n = x.size // hop
    frames = x[: n * hop].reshape(n, hop)
    energy_db = 10 * np.log10(np.mean(frames**2, axis=1) + 1e-10)
    noise_floor = np.percentile(energy_db, 15)
    threshold = max(noise_floor + 10.0, -50.0)
    mask = energy_db > threshold
    # smooth: fill gaps shorter than 300 ms, drop blips shorter than 150 ms
    gap = int(300 / frame_ms)
    blip = int(150 / frame_ms)
    m = mask.copy()
    i = 0
    while i < n:
        if not m[i]:
            j = i
            while j < n and not m[j]:
                j += 1
            if 0 < i and j < n and (j - i) <= gap:
                m[i:j] = True
            i = j
        else:
            i += 1
    segs: list[tuple[float, float]] = []
    i = 0
    while i < n:
        if m[i]:
            j = i
            while j < n and m[j]:
                j += 1
            if (j - i) >= blip:
                segs.append((i * hop / sr, j * hop / sr))
            else:
                m[i:j] = False
            i = j
        else:
            i += 1
    return m, segs


def analyze(data: bytes, max_seconds: float = 600, min_seconds: float = 1.0) -> tuple[AudioReport, np.ndarray]:
    x, sr, orig_sr = decode_to_mono(data, max_seconds=max_seconds)
    duration = x.size / sr
    if duration < 0.3:
        raise AudioValidationError("too_short", "The recording is too short.")
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    rms = float(np.sqrt(np.mean(x**2))) if x.size else 0.0
    rms_db = 20 * math.log10(rms + 1e-10)
    if peak < 1e-4 or rms_db < -65:
        raise AudioValidationError("silent", "The recording appears to be silent. Please check your microphone.")
    clipping = float(np.mean(np.abs(x) > 0.99))
    mask, segs = detect_speech_segments(x, sr)
    speech_ratio = float(mask.mean()) if mask.size else 0.0
    speech_seconds = sum(e - s for s, e in segs)

    issues: list[str] = []
    score = 100.0
    if duration < min_seconds:
        issues.append(f"Recording is shorter than {min_seconds:.0f} seconds; longer clean speech gives better results.")
        score -= 30
    if speech_seconds < 2:
        issues.append("Very little speech was detected.")
        score -= 35
    if rms_db < -35:
        issues.append("Volume is low. Hold the phone closer (about 20 cm) and speak clearly.")
        score -= 15
    if clipping > 0.005:
        issues.append("Audio is distorted (clipping). Move the phone slightly further away.")
        score -= 20
    if speech_ratio < 0.35:
        issues.append("Long silent or noisy parts were found. Unusable parts will be trimmed.")
        score -= 10
    if orig_sr and orig_sr < 16000:
        issues.append(f"Low sample rate ({orig_sr} Hz). Use a higher-quality recording if possible.")
        score -= 10
    # crude noise estimate: energy of non-speech frames
    if mask.size and (~mask).any() and mask.any():
        hop = int(sr * 0.03)
        frames = x[: mask.size * hop].reshape(mask.size, hop)
        e = np.mean(frames**2, axis=1)
        snr = 10 * math.log10((e[mask].mean() + 1e-10) / (e[~mask].mean() + 1e-10))
        if snr < 12:
            issues.append("Background noise is high. Record in a quiet room.")
            score -= 15
    report = AudioReport(
        duration_s=round(duration, 2),
        sample_rate=orig_sr,
        rms_db=round(rms_db, 1),
        peak=round(peak, 3),
        clipping_ratio=round(clipping, 4),
        speech_ratio=round(speech_ratio, 3),
        speech_seconds=round(speech_seconds, 2),
        quality_score=max(0.0, min(100.0, round(score, 1))),
        issues=issues,
        segments=segs,
    )
    return report, x


def prepare_reference(x: np.ndarray, sr: int, segments: list[tuple[float, float]], max_seconds: float = 15.0) -> np.ndarray:
    """Keep speech segments (with small padding), normalize loudness, cap length.
    Most zero-shot cloning engines work best with 5-15 s of clean reference audio."""
    pad = int(0.15 * sr)
    parts = []
    total = 0
    for s, e in segments:
        a = max(0, int(s * sr) - pad)
        b = min(x.size, int(e * sr) + pad)
        parts.append(x[a:b])
        total += b - a
        if total >= max_seconds * sr:
            break
    y = np.concatenate(parts) if parts else x
    y = y[: int(max_seconds * sr)]
    rms = float(np.sqrt(np.mean(y**2))) + 1e-9
    gain = min(10 ** (-20 / 20) / rms, 20.0)  # target about -20 dBFS RMS
    y = np.clip(y * gain, -0.98, 0.98)
    return y.astype(np.float32)


def to_wav_bytes(x: np.ndarray, sr: int) -> bytes:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    return buf.getvalue()


def duration_of(data: bytes) -> float:
    try:
        x, sr, _ = decode_to_mono(data, target_sr=8000)
        return round(x.size / sr, 2)
    except AudioValidationError:
        return 0.0
