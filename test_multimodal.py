"""Optional local media integration tests; skipped when native tools are absent."""
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from multimodal import process_uploaded_file, process_pdf, process_image, process_audio, process_video


class ImageOCRTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("PIL") and shutil.which("tesseract"),
                         "Pillow/Tesseract not available")
    def test_image_ocr_executes_when_configured(self):
        from PIL import Image, ImageDraw, ImageFont
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"evidence.png"
            img=Image.new("RGB",(1200,240),"white")
            draw=ImageDraw.Draw(img)
            draw.text((30,70),"SCANNED INCIDENT REPORT - CASE 12345",fill="black")
            img.save(path)
            text,meta=process_image(path.read_bytes(),path.name)
            self.assertEqual(meta["ocr_status"],"completed")
            self.assertIn("SCANNED",text.upper())


class PDFTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("fitz") and importlib.util.find_spec("pypdf"),
                         "PyMuPDF/pypdf not available")
    def test_pdf_page_text_extraction(self):
        import fitz
        doc=fitz.open()
        page=doc.new_page()
        page.insert_text((72,72),"Incident response evidence page one")
        data=doc.tobytes()
        doc.close()
        text,meta=process_pdf(data,"evidence.pdf")
        self.assertIn("[PDF PAGE 1]",text)
        self.assertIn("Incident response evidence",text)
        self.assertEqual(meta["pages"],1)

    @unittest.skipUnless(importlib.util.find_spec("fitz") and shutil.which("tesseract"),
                         "PyMuPDF/Tesseract not available")
    def test_scanned_pdf_ocr_fallback(self):
        import fitz
        from PIL import Image, ImageDraw, ImageFont
        with tempfile.TemporaryDirectory() as td:
            image_path=Path(td)/"scan.png"
            image=Image.new("RGB",(1400,300),"white")
            font_path="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            try: font=ImageFont.truetype(font_path,64)
            except Exception: font=ImageFont.load_default()
            ImageDraw.Draw(image).text((40,100),"SCANNED INCIDENT REPORT CASE ALPHA",fill="black",font=font)
            image.save(image_path)
            doc=fitz.open()
            page=doc.new_page()
            page.insert_image(page.rect,filename=str(image_path))
            data=doc.tobytes()
            doc.close()
            text,meta=process_pdf(data,"scan.pdf")
            self.assertIn(1,meta["ocr_pages"])
            self.assertIn("SCANNED",text.upper())


class AudioVideoTests(unittest.TestCase):
    def test_audio_metadata_and_transcription_status_are_honest(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"tone.wav"
            with wave.open(str(path),"wb") as wav:
                wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000)
                wav.writeframes(b"\\x00\\x00"*16000)
            text,meta=process_audio(path.read_bytes(),path.name)
            self.assertIn(meta["processing_status"],("metadata_only","transcription_completed","transcription_partial"))
            if importlib.util.find_spec("faster_whisper") is None:
                self.assertEqual(meta["transcription_status"],"unavailable_faster_whisper_not_installed")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and importlib.util.find_spec("PIL"),
                         "FFmpeg/FFprobe/Pillow not available")
    def test_video_frame_sampling_executes(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as td:
            image=Image.new("RGB",(640,360),"white")
            ImageDraw.Draw(image).text((30,100),"FRAME SAMPLE TEST",fill="black")
            image_path=Path(td)/"frame.png"
            video_path=Path(td)/"sample.mp4"
            image.save(image_path)
            subprocess.run(["ffmpeg","-v","error","-loop","1","-i",str(image_path),
                            "-t","2","-r","1","-pix_fmt","yuv420p","-c:v","libx264",
                            str(video_path)],check=True,timeout=30)
            text,meta=process_video(video_path.read_bytes(),video_path.name)
            self.assertGreaterEqual(meta.get("frame_count",0),1)
            self.assertIn("sampled_frames",meta)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and importlib.util.find_spec("PIL"),
                         "FFmpeg/FFprobe/Pillow not available")
    def test_video_audio_track_is_extracted(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            image_path=Path(td)/"frame.png"
            video_path=Path(td)/"av.mp4"
            Image.new("RGB",(320,240),"white").save(image_path)
            subprocess.run(["ffmpeg","-v","error","-loop","1","-i",str(image_path),
                            "-f","lavfi","-i","sine=frequency=440:sample_rate=16000",
                            "-t","2","-shortest","-pix_fmt","yuv420p","-c:v","libx264",
                            "-c:a","aac",str(video_path)],check=True,timeout=30)
            _,meta=process_video(video_path.read_bytes(),video_path.name)
            self.assertTrue(meta.get("audio_extracted"))
            self.assertIn("audio",meta)


if __name__=="__main__":
    unittest.main(verbosity=2)
