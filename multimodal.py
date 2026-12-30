"""Bounded local multimodal extraction with explicit processing statuses.

Optional OCR, speech and video capabilities never silently report success when
the relevant local engine is unavailable. Extracted content is always untrusted.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from config import (MAX_ATTACHMENT_BYTES, MAX_MEDIA_SECONDS, MAX_PROCESS_SECONDS,
                    MAX_VIDEO_FRAMES, VIDEO_SAMPLE_INTERVAL, MAX_PDF_PAGES,
                    WHISPER_MODEL, OCR_ENABLED, MEDIA_FRAMES_DIR,
                    TESSERACT_CMD, FFMPEG_PATH, FFPROBE_PATH)

TEXT_EXTENSIONS = {".txt", ".md", ".log", ".py", ".json", ".csv", ".xml", ".html", ".yaml", ".yml"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | AUDIO_EXTENSIONS | VIDEO_EXTENSIONS | {".pdf"}


def _base_meta(data: bytes, filename: str, kind: str) -> dict[str, Any]:
    return {"filename": Path(filename).name, "format": kind,
            "sha256": hashlib.sha256(data).hexdigest(),
            "trust_class": "untrusted_evidence", "extraction_method": kind,
            "processing_status": "metadata_only"}


def _resolve_tool(configured: str) -> str | None:
    candidate = Path(configured).expanduser()
    if candidate.exists():
        return str(candidate.resolve())
    return shutil.which(configured)


def _run(args: list[str], timeout: int = 30) -> subprocess.CompletedProcess:
    """Run a fixed executable + argument vector; never invoke a shell."""
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=True)


def _ocr_image(image) -> tuple[str, str]:
    if not OCR_ENABLED:
        return "", "disabled"
    tesseract = _resolve_tool(TESSERACT_CMD)
    if tesseract is None:
        return "", "unavailable_tesseract_not_found"
    try:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = tesseract
        text = pytesseract.image_to_string(image, timeout=15)
        return text.strip(), "completed"
    except Exception as exc:
        return "", f"failed:{type(exc).__name__}"


def process_pdf(data: bytes, filename: str = "upload.pdf") -> tuple[str, dict[str, Any]]:
    from pypdf import PdfReader
    if not data.startswith(b"%PDF-"):
        raise ValueError("File extension indicates PDF but PDF signature is missing")
    reader = PdfReader(io.BytesIO(data), strict=False)
    meta = _base_meta(data, filename, "pdf")
    metadata = {str(k).lstrip("/"): str(v) for k, v in (reader.metadata or {}).items() if v is not None}
    sections: list[str] = []
    if metadata:
        sections.append("[PDF METADATA]\n" + json.dumps(metadata, ensure_ascii=False))
    page_count = len(reader.pages)
    if page_count > MAX_PDF_PAGES:
        raise ValueError(f"PDF has {page_count} pages; configured limit is {MAX_PDF_PAGES}")
    extracted_pages = 0
    scanned_pages: list[int] = []
    for index, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        if page_text.strip():
            extracted_pages += 1
            sections.append(f"[PDF PAGE {index}]\n{page_text}")
        else:
            scanned_pages.append(index)
        try:
            annotations = page.get("/Annots") or []
            annotation_text = []
            for annotation_ref in annotations:
                annotation = annotation_ref.get_object()
                parts = [f"{key}: {annotation.get(key)}" for key in ("/Contents", "/T", "/Subj", "/TU") if annotation.get(key)]
                if parts:
                    annotation_text.append("; ".join(parts))
            if annotation_text:
                sections.append(f"[PDF PAGE {index} ANNOTATIONS]\n" + "\n".join(annotation_text))
        except Exception:
            pass
    try:
        fields = reader.get_fields() or {}
        if fields:
            sections.append("[PDF FORM FIELDS]\n" + json.dumps(
                {k: str(v.get("/V", "")) for k, v in fields.items()}, ensure_ascii=False))
    except Exception:
        pass

    ocr_pages: list[int] = []
    ocr_status = "not_required"
    if scanned_pages and OCR_ENABLED:
        deadline = time.monotonic() + MAX_PROCESS_SECONDS
        tesseract = _resolve_tool(TESSERACT_CMD)
        if tesseract is None:
            ocr_status = "unavailable_tesseract_not_found"
        else:
            try:
                import fitz  # PyMuPDF, optional
                import pytesseract
                pytesseract.pytesseract.tesseract_cmd = tesseract
                doc = fitz.open(stream=data, filetype="pdf")
                for page_no in scanned_pages[:MAX_PDF_PAGES]:
                    if time.monotonic() >= deadline:
                        ocr_status = "partial_processing_timeout"
                        break
                    pix = doc[page_no - 1].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                    from PIL import Image
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    text = pytesseract.image_to_string(img).strip()
                    if text:
                        sections.append(f"[PDF OCR PAGE {page_no}]\n{text}")
                        ocr_pages.append(page_no)
                doc.close()
                if ocr_status != "partial_processing_timeout":
                    ocr_status = "completed" if ocr_pages else "completed_no_text"
            except ImportError:
                ocr_status = "unavailable_pymupdf_or_pytesseract"
            except Exception as exc:
                ocr_status = f"failed:{type(exc).__name__}"

    try:
        if reader.is_encrypted:
            meta["encrypted"] = True
    except Exception:
        pass
    meta.update({"pages": page_count, "metadata": metadata, "text_pages": extracted_pages,
                 "scanned_pages": scanned_pages, "ocr_pages": ocr_pages, "ocr_status": ocr_status,
                 "processing_status": "partially_processed" if scanned_pages and not ocr_pages
                                      else ("fully_processed" if extracted_pages or ocr_pages else "metadata_only")})
    return "\n\n".join(sections).strip(), meta


def process_image(data: bytes, filename: str = "image") -> tuple[str, dict[str, Any]]:
    from PIL import Image, ExifTags
    Image.MAX_IMAGE_PIXELS = 40_000_000
    image = Image.open(io.BytesIO(data))
    image.verify()
    image = Image.open(io.BytesIO(data))
    meta = _base_meta(data, filename, "image")
    meta.update({"image_format": image.format, "width": image.width, "height": image.height,
                 "frames": getattr(image, "n_frames", 1), "exif": {}})
    text: list[str] = []
    for key, value in (image.info or {}).items():
        if isinstance(value, (str, int, float)):
            text.append(f"[IMAGE METADATA {key}] {str(value)[:2000]}")
    try:
        for key, value in image.getexif().items():
            tag = ExifTags.TAGS.get(key, str(key))
            if isinstance(value, (str, int, float)):
                meta["exif"][tag] = str(value)[:2000]
                text.append(f"[EXIF {tag}] {str(value)[:2000]}")
    except Exception:
        pass
    ocr_text, ocr_status = _ocr_image(image.convert("RGB"))
    meta["ocr_status"] = ocr_status
    if ocr_text:
        text.append("[IMAGE OCR TEXT]\n" + ocr_text)
    meta["processing_status"] = "ocr_completed" if ocr_status == "completed" else "metadata_only"
    return "\n".join(text) or "[IMAGE] No extractable text or metadata found", meta


def _transcribe_audio_path(path: str) -> tuple[str, dict[str, Any]]:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return "", {"transcription_status": "unavailable_faster_whisper_not_installed"}
    try:
        model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        segments, info = model.transcribe(path, vad_filter=True)
        rows = []
        started = time.monotonic()
        timed_out = False
        for seg in segments:
            if time.monotonic() - started > MAX_PROCESS_SECONDS:
                timed_out = True
                break
            rows.append({"start": round(float(seg.start), 3), "end": round(float(seg.end), 3),
                         "text": str(seg.text).strip()})
        return "\n".join(f"[{r['start']:.2f}-{r['end']:.2f}] {r['text']}" for r in rows), {
            "transcription_status": "partial_processing_timeout" if timed_out else "completed", "transcription_model": WHISPER_MODEL,
            "language": getattr(info, "language", None), "segments": rows}
    except Exception as exc:
        return "", {"transcription_status": f"failed:{type(exc).__name__}"}


def process_audio(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    from mutagen import File as MutagenFile
    meta = _base_meta(data, filename, "audio")
    sections = []
    try:
        audio = MutagenFile(io.BytesIO(data))
        if audio is None:
            raise ValueError("Audio signature/container could not be validated")
        if audio and audio.info:
            meta["duration_seconds"] = float(getattr(audio.info, "length", 0.0))
        if audio and audio.tags:
            tags = {str(k): str(v)[:2000] for k, v in audio.tags.items()}
            meta["tags"] = tags
            sections.append("[AUDIO METADATA]\n" + json.dumps(tags, ensure_ascii=False))
    except Exception as exc:
        meta["metadata_status"] = f"failed:{type(exc).__name__}"
    if meta.get("duration_seconds", 0) > MAX_MEDIA_SECONDS:
        meta["processing_status"] = "metadata_only_duration_limit"
        return "\n".join(sections), meta
    with tempfile.TemporaryDirectory(prefix="honeyrag_audio_") as td:
        path = Path(td) / Path(filename).name
        path.write_bytes(data)
        transcript, tmeta = _transcribe_audio_path(str(path))
    meta.update(tmeta)
    if transcript:
        sections.append("[AUDIO TRANSCRIPT - UNTRUSTED]\n" + transcript)
        meta["processing_status"] = "transcription_completed"
    else:
        meta["processing_status"] = "metadata_only"
    return "\n\n".join(sections), meta


def process_video(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    ffprobe = _resolve_tool(FFPROBE_PATH)
    ffmpeg = _resolve_tool(FFMPEG_PATH)
    if not ffprobe:
        return "", _base_meta(data, filename, "video") | {"processing_status": "failed_ffprobe_unavailable"}
    if not ffmpeg:
        return "", _base_meta(data, filename, "video") | {"processing_status": "metadata_only_ffmpeg_unavailable"}
    meta = _base_meta(data, filename, "video")
    sections = []
    with tempfile.TemporaryDirectory(prefix="honeyrag_video_") as td:
        src = Path(td) / ("source" + Path(filename).suffix.lower())
        src.write_bytes(data)
        try:
            probe = _run([ffprobe, "-v", "error", "-print_format", "json", "-show_format",
                          "-show_streams", str(src)], timeout=20)
            info = json.loads(probe.stdout or "{}")
            duration = float(info.get("format", {}).get("duration", 0.0))
            meta.update({"ffprobe": info, "duration_seconds": duration})
            if duration > MAX_MEDIA_SECONDS:
                meta["processing_status"] = "metadata_only_duration_limit"
                return "[VIDEO METADATA]\n" + json.dumps(info, ensure_ascii=False), meta
            sections.append("[VIDEO METADATA]\n" + json.dumps(info, ensure_ascii=False))
            frame_count = min(MAX_VIDEO_FRAMES, max(1, int(duration / max(VIDEO_SAMPLE_INTERVAL, 0.1)) + 1))
            frames = []
            deadline = time.monotonic() + MAX_PROCESS_SECONDS
            for i in range(frame_count):
                if time.monotonic() >= deadline:
                    meta["processing_status"] = "partial_processing_timeout"
                    break
                timestamp = min(i * VIDEO_SAMPLE_INTERVAL, max(0.0, duration - 0.05))
                out = Path(td) / f"frame_{i:03d}.jpg"
                try:
                    _run([ffmpeg, "-v", "error", "-ss", str(timestamp), "-i", str(src),
                          "-frames:v", "1", "-vf", "scale='min(1280,iw)':-2", str(out)], timeout=15)
                    if out.exists() and out.stat().st_size:
                        image_text, image_meta = process_image(out.read_bytes(), out.name)
                        persistent_dir = MEDIA_FRAMES_DIR / meta["sha256"]
                        persistent_dir.mkdir(parents=True, exist_ok=True)
                        persistent_frame = persistent_dir / out.name
                        shutil.copy2(out, persistent_frame)
                        frames.append({"timestamp_seconds": round(timestamp, 3),
                                       "frame_path": str(persistent_frame),
                                       "image_meta": image_meta, "text": image_text})
                        sections.append(f"[VIDEO FRAME {i} @ {timestamp:.3f}s]\n{image_text}")
                except Exception:
                    continue
            meta["sampled_frames"] = [{"timestamp_seconds": f["timestamp_seconds"],
                                       "frame_path": f["frame_path"]} for f in frames]
            meta["frame_count"] = len(frames)
            audio_streams = [x for x in info.get("streams", []) if x.get("codec_type") == "audio"]
            if audio_streams:
                wav = Path(td) / "audio.wav"
                try:
                    _run([ffmpeg, "-v", "error", "-i", str(src), "-vn", "-ac", "1",
                          "-ar", "16000", "-t", str(MAX_MEDIA_SECONDS), str(wav)], timeout=45)
                    meta["audio_extracted"] = wav.exists() and wav.stat().st_size > 44
                    transcript, tmeta = _transcribe_audio_path(str(wav))
                    meta["audio"] = tmeta
                    if transcript:
                        sections.append("[VIDEO AUDIO TRANSCRIPT - UNTRUSTED]\n" + transcript)
                except Exception as exc:
                    meta["audio"] = {"transcription_status": f"failed:{type(exc).__name__}"}
            if meta.get("processing_status") != "partial_processing_timeout":
                meta["processing_status"] = "frames_sampled" if frames else "metadata_only"
        except Exception as exc:
            meta["processing_status"] = f"failed:{type(exc).__name__}"
    return "\n\n".join(sections), meta


def process_uploaded_file(file_bytes: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    if len(file_bytes) > MAX_ATTACHMENT_BYTES:
        raise ValueError(f"Attachment exceeds configured limit ({MAX_ATTACHMENT_BYTES} bytes)")
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file extension: {suffix or '(none)'}")
    if suffix == ".pdf":
        return process_pdf(file_bytes, filename)
    if suffix in IMAGE_EXTENSIONS:
        return process_image(file_bytes, filename)
    if suffix in AUDIO_EXTENSIONS:
        return process_audio(file_bytes, filename)
    if suffix in VIDEO_EXTENSIONS:
        return process_video(file_bytes, filename)
    if suffix in TEXT_EXTENSIONS:
        decoded = file_bytes.decode("utf-8-sig", errors="replace")
        meta = _base_meta(file_bytes, filename, "text")
        meta.update({"characters": len(decoded), "processing_status": "text_extracted"})
        return decoded, meta
    raise ValueError("Unsupported file type")
