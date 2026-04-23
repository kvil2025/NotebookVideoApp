from fastapi import FastAPI, File, UploadFile
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import shutil, os, subprocess, traceback, fitz, re, json, base64, time
from pathlib import Path

# Intentar cargar Gemini (nuevo SDK con soporte de Imagen)
try:
    from google import genai as genai_new
    from google.genai import types as genai_types
    GENAI_NEW_AVAILABLE = True
except ImportError:
    GENAI_NEW_AVAILABLE = False

# SDK antiguo (para texto/storyboard)
# API Key desde variable de entorno
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

try:
    import google.generativeai as genai_old
    if GEMINI_API_KEY:
        genai_old.configure(api_key=GEMINI_API_KEY)
    GENAI_OLD_AVAILABLE = True
except ImportError:
    GENAI_OLD_AVAILABLE = False

app = FastAPI(title="NotebookLM Video Studio — Cinema Edition")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("temp", exist_ok=True)
os.makedirs("output", exist_ok=True)
os.makedirs("temp/ai_images", exist_ok=True)
os.makedirs("temp/clips", exist_ok=True)

# ── UTILIDADES ───────────────────────────────────────────────
def sanitize(name: str) -> str:
    name = os.path.splitext(name)[0]
    return re.sub(r'[^\w\-_]', '_', name)

def get_duration(path: str) -> float:
    cmd = ["ffprobe","-v","error","-show_entries","format=duration",
           "-of","default=noprint_wrappers=1:nokey=1", path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return float(r.stdout.strip())

def convert_pptx_to_pdf(file_path: str) -> str:
    ext = Path(file_path).suffix.lower()
    if ext not in ['.pptx', '.ppt']:
        return file_path
    pdf_path = file_path.replace(ext, '.pdf')
    print(f"Convirtiendo {ext.upper()} → PDF via PowerPoint...")
    script = f'''tell application "Microsoft PowerPoint"
        open POSIX file "{os.path.abspath(file_path)}"
        set theDoc to active presentation
        save as theDoc in POSIX file "{os.path.abspath(pdf_path)}" as save as PDF
        close theDoc
    end tell'''
    subprocess.run(["osascript", "-e", script], capture_output=True)
    if os.path.exists(pdf_path):
        print("✅ Conversión exitosa")
        return pdf_path
    raise Exception("No se pudo convertir el PPTX. Exporta manualmente como PDF.")

def extract_slides_as_images(pdf_path: str, dpi: int = 200) -> list:
    doc = fitz.open(pdf_path)
    paths = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        out = f"temp/slide_{i:03d}.png"
        pix.save(out)
        paths.append(out)
        print(f"  📄 Slide {i+1}/{len(doc)}: {pix.width}x{pix.height}px")
    return paths

def extract_slide_texts(pdf_path: str) -> list:
    doc = fitz.open(pdf_path)
    return [page.get_text().strip() for page in doc]

def whisper_transcribe(audio_path: str) -> dict:
    import whisper
    print("🎙️  Cargando Whisper (base)...")
    model = whisper.load_model("base")
    print("🎙️  Transcribiendo audio con timestamps...")
    result = model.transcribe(audio_path)
    return result

def gemini_preflight_check() -> dict:
    """Verifica que Gemini API esté disponible antes de iniciar Cinema mode."""
    if not GENAI_NEW_AVAILABLE:
        return {"ok": False, "reason": "google-genai SDK no instalado. Ejecuta: pip install google-genai"}
    try:
        client = genai_new.Client(api_key=GEMINI_API_KEY)
        # Test mínimo: una llamada corta
        response = client.models.generate_content(
            model='gemini-2.5-flash-image',
            contents='Reply with just the word: OK'
        )
        if response.text and len(response.text) > 0:
            return {"ok": True, "model": "gemini-2.5-flash-image", "test_response": response.text.strip()}
        return {"ok": False, "reason": "Gemini respondió pero sin contenido"}
    except Exception as e:
        err = str(e)
        if "429" in err or "RESOURCE_EXHAUSTED" in err:
            return {"ok": False, "reason": "Cuota de Gemini agotada (429). Intenta mañana o usa otra API key."}
        if "nodename" in err or "ConnectError" in err or "connection" in err.lower():
            return {"ok": False, "reason": "Sin conexión a internet desde el servidor Python. Verifica tu red."}
        return {"ok": False, "reason": f"Error de Gemini: {err[:200]}"}

def gemini_generate_storyboard(slide_texts: list, transcript_segments: list) -> list:
    """Genera storyboard con prompts locales enriquecidos — sin llamadas a API."""
    n = len(slide_texts)
    total_segs = len(transcript_segments)
    segs_per_slide = max(1, total_segs // n)
    
    # Estilos cinematográficos rotativos
    styles = [
        "cinematic 8K photorealistic, dramatic side lighting, shallow depth of field",
        "documentary photography, golden hour lighting, ultra sharp, professional",
        "high-budget film still, moody atmosphere, deep shadows, cinematic grade",
        "aerial photography, dramatic clouds, epic landscape, hyper realistic",
        "macro photography, intricate details, studio lighting, ultra HD",
        "night scene, neon reflections, rain, atmospheric fog, cinematic noir",
    ]
    
    storyboard = []
    for i, slide_text in enumerate(slide_texts):
        # Tomar contexto del audio correspondiente
        start_seg = i * segs_per_slide
        end_seg = min((i+1) * segs_per_slide, total_segs)
        audio_ctx = " ".join([s["text"] for s in transcript_segments[start_seg:end_seg]])[:150]
        
        # Construir prompt enriquecido localmente
        base = slide_text[:150] if slide_text.strip() else audio_ctx[:150]
        style = styles[i % len(styles)]
        prompt = f"{base.strip()}. {style}, 16:9 aspect ratio, no text, no watermarks"
        
        storyboard.append({
            "slide_index": i,
            "slide_text": slide_text[:100],
            "image_prompt": prompt,
            "use_ai_image": True
        })
    
    print(f"✅ Storyboard local generado: {n} prompts (sin cuota de API)")
    return storyboard



def generate_cinematic_frame_offline(prompt: str, slide_index: int) -> Optional[str]:
    """Genera frame cinematográfico offline con Pillow — gradientes dramáticos + texto."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        import math, textwrap

        W, H = 1920, 1080
        img = Image.new('RGB', (W, H))
        draw = ImageDraw.Draw(img)

        # Paletas por slide (ciclica)
        palettes = [
            [(10,10,40), (30,60,120)],    # Azul oscuro profundo
            [(40,10,10), (120,30,20)],    # Rojo dramático
            [(10,30,20), (20,80,50)],     # Verde oscuro
            [(30,10,50), (80,20,120)],    # Púrpura
            [(40,30,10), (100,80,20)],    # Dorado
            [(10,30,40), (20,80,100)],    # Cian profundo
        ]
        c1, c2 = palettes[slide_index % len(palettes)]

        # Fondo con gradiente diagonal
        for y in range(H):
            t = y / H
            r = int(c1[0] + (c2[0]-c1[0]) * t)
            g = int(c1[1] + (c2[1]-c1[1]) * t)
            b = int(c1[2] + (c2[2]-c1[2]) * t)
            draw.line([(0, y), (W, y)], fill=(r, g, b))

        # Viñeta oscura en bordes
        for i in range(200):
            alpha = int(180 * (1 - i/200))
            draw.rectangle([i, i, W-i, H-i], outline=(0,0,0,alpha))

        # Línea divisoria central
        draw.rectangle([80, H//2 - 2, W-80, H//2 + 2], fill=(255,255,255,80))

        # Número de slide
        draw.text((90, H//2 - 60), f"{'—' * 3}  VISUAL {slide_index+1:02d}  {'—' * 3}",
                  fill=(200, 200, 200), font=None)

        # Texto del prompt (máx 120 chars, centrado)
        short_text = prompt[:120] if len(prompt) > 120 else prompt
        wrapped = textwrap.fill(short_text, width=55)
        lines = wrapped.split('\n')
        y_start = H//2 + 20
        for line in lines[:4]:
            draw.text((W//2, y_start), line, fill=(240,240,255),
                      font=None, anchor="mm")
            y_start += 35

        img_path = f"temp/ai_images/ai_slide_{slide_index:03d}.png"
        img.save(img_path, 'PNG')
        print(f"  🎨 Frame cinematográfico offline generado: slide {slide_index+1}")
        return img_path

    except Exception as e:
        print(f"  ❌ Error generando frame offline slide {slide_index+1}: {e}")
        return None

def imagen_generate_image(prompt: str, slide_index: int, is_retry: bool = False) -> Optional[str]:
    """Genera imagen con Gemini nativo (modelos con capacidad de imagen)."""
    if not GENAI_NEW_AVAILABLE:
        return generate_cinematic_frame_offline(prompt, slide_index)
    
    try:
        client = genai_new.Client(api_key=GEMINI_API_KEY)
        
        # Apagamos los filtros de seguridad para evitar bloqueos innecesarios
        safe_config = genai_types.GenerateContentConfig(
            response_modalities=["IMAGE", "TEXT"],
            safety_settings=[
                genai_types.SafetySetting(
                    category=genai_types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                    threshold=genai_types.HarmBlockThreshold.BLOCK_NONE
                ),
                genai_types.SafetySetting(
                    category=genai_types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                    threshold=genai_types.HarmBlockThreshold.BLOCK_NONE
                ),
                genai_types.SafetySetting(
                    category=genai_types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                    threshold=genai_types.HarmBlockThreshold.BLOCK_NONE
                ),
                genai_types.SafetySetting(
                    category=genai_types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                    threshold=genai_types.HarmBlockThreshold.BLOCK_NONE
                )
            ]
        )

        # Modelo correcto para generación de imagen nativa
        # Le pedimos explícitamente que no hable, solo genere la imagen.
        response = client.models.generate_content(
            model='gemini-2.5-flash-image',
            contents=f"Generate only a high-quality cinematic photograph. Do not write any text, greetings, or explanations. Just output the image. Subject: {prompt}",
            config=safe_config
        )
        img_path = f"temp/ai_images/ai_slide_{slide_index:03d}.png"
        
        # Primero buscamos la imagen en las partes
        image_found = False
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'inline_data') and part.inline_data:
                with open(img_path, 'wb') as f:
                    f.write(part.inline_data.data)
                print(f"  🖼️  Imagen IA (Gemini): {img_path} ({len(part.inline_data.data)//1024}KB)")
                time.sleep(3)  # Pausa entre imágenes para rate limit
                image_found = True
                return img_path
                
        # Si revisamos todas las partes y no hay imagen, entonces sí falló
        if not image_found:
            finish_reason = response.candidates[0].finish_reason if response.candidates else "Unknown"
            print(f"  ⚠️  Slide {slide_index+1}: Gemini no devolvió imagen (Finish reason: {finish_reason})")
            
            # Reintento con un prompt visualmente épico pero seguro
            if not is_retry:
                print(f"  🔄  Reintentando slide {slide_index+1} con un prompt antifallas...")
                safe_prompt = "A purely abstract cinematic wallpaper, deep colors, beautiful dramatic lighting, subtle particle effects, highly detailed texture, 16:9 aspect ratio. No text, no objects, just atmosphere."
                return imagen_generate_image(safe_prompt, slide_index, is_retry=True)
                
            return generate_cinematic_frame_offline(prompt, slide_index)
        
    except Exception as e:
        print(f"  ⚠️  Gemini imagen falló slide {slide_index+1}: {type(e).__name__}: {str(e)[:150]}")
        if not is_retry:
            print(f"  🔄  Reintentando slide {slide_index+1} con prompt antifallas tras error...")
            safe_prompt = "A purely abstract cinematic wallpaper, deep colors, beautiful dramatic lighting, subtle particle effects, highly detailed texture, 16:9 aspect ratio. No text, no objects, just atmosphere."
            return imagen_generate_image(safe_prompt, slide_index, is_retry=True)
            
        return generate_cinematic_frame_offline(prompt, slide_index)


def ken_burns_clip(image_path: str, clip_index: int, duration: float = 5.0, fps: int = 25) -> Optional[str]:
    """Aplica efecto Ken Burns (zoom/pan cinematográfico) a una imagen estática.
    Genera un clip de video .mp4 con movimiento suave tipo documental Netflix."""
    
    clip_path = f"temp/clips/clip_{clip_index:03d}.mp4"
    total_frames = int(duration * fps)
    
    # 6 variaciones cinematográficas que rotan
    effects = [
        # 0: Zoom in lento al centro (el clásico)
        f"zoompan=z='min(zoom+0.0015,1.4)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1920x1080:fps={fps}",
        # 1: Zoom out desde centro
        f"zoompan=z='if(eq(on,1),1.4,max(zoom-0.0015,1.0))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1920x1080:fps={fps}",
        # 2: Pan izquierda a derecha + zoom sutil
        f"zoompan=z='min(zoom+0.0008,1.2)':x='if(eq(on,1),0,min(x+2,iw-iw/zoom))':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1920x1080:fps={fps}",
        # 3: Pan derecha a izquierda + zoom sutil
        f"zoompan=z='min(zoom+0.0008,1.2)':x='if(eq(on,1),iw,max(x-2,0))':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1920x1080:fps={fps}",
        # 4: Zoom in esquina superior izquierda
        f"zoompan=z='min(zoom+0.0012,1.35)':x='iw/4-(iw/zoom/4)':y='ih/4-(ih/zoom/4)':d={total_frames}:s=1920x1080:fps={fps}",
        # 5: Zoom in esquina inferior derecha
        f"zoompan=z='min(zoom+0.0012,1.35)':x='3*iw/4-(iw/zoom/4)':y='3*ih/4-(ih/zoom/4)':d={total_frames}:s=1920x1080:fps={fps}",
    ]
    
    effect = effects[clip_index % len(effects)]
    
    try:
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", image_path,
            "-vf", f"{effect},fade=t=in:st=0:d=0.5,fade=t=out:st={duration-0.5}:d=0.5",
            "-t", str(duration),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "fast",
            "-crf", "23",
            clip_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(clip_path) and os.path.getsize(clip_path) > 0:
            size_kb = os.path.getsize(clip_path) // 1024
            print(f"  🎥 Ken Burns clip {clip_index+1}: {duration}s ({size_kb}KB) [{['zoom-in','zoom-out','pan-R','pan-L','zoom-TL','zoom-BR'][clip_index % 6]}]")
            return clip_path
        else:
            print(f"  ❌ FFmpeg Ken Burns falló clip {clip_index+1}: {result.stderr[:200]}")
            return None
    except Exception as e:
        print(f"  ❌ Error Ken Burns clip {clip_index+1}: {e}")
        return None


def generate_dynamic_storyboard(slide_texts: list, segments: list, total_duration: float, interval: float = 25.0) -> list:
    """Genera storyboard dinámico basado en la DURACIÓN del audio.
    En vez de 1 imagen por slide, genera 1 imagen cada 'interval' segundos.
    Mapea el contenido de las slides y la transcripción a cada segmento temporal."""
    
    num_images = max(1, int(total_duration / interval))
    num_slides = len(slide_texts)
    total_segs = len(segments)
    
    styles = [
        "cinematic 8K photorealistic, dramatic side lighting, shallow depth of field",
        "documentary photography, golden hour lighting, ultra sharp, professional",
        "high-budget film still, moody atmosphere, deep shadows, cinematic grade",
        "aerial photography, dramatic clouds, epic landscape, hyper realistic",
        "macro photography, intricate details, studio lighting, ultra HD",
        "night scene, neon reflections, rain, atmospheric fog, cinematic noir",
        "underwater photography, ethereal light rays, crystal clear, dreamy",
        "space photography, nebula colors, cosmic scale, awe inspiring",
    ]
    
    storyboard = []
    for i in range(num_images):
        # Mapear este segmento temporal a la slide correspondiente
        progress = i / max(1, num_images - 1)  # 0.0 → 1.0
        slide_idx = min(int(progress * num_slides), num_slides - 1)
        slide_text = slide_texts[slide_idx] if slide_idx < num_slides else ""
        
        # Tomar contexto de audio para este segmento temporal
        time_start = i * interval
        time_end = (i + 1) * interval
        audio_ctx = ""
        if segments:
            relevant = [s["text"] for s in segments if s.get("start", 0) >= time_start and s.get("start", 0) < time_end]
            audio_ctx = " ".join(relevant)[:150]
        
        # Construir prompt con contexto combinado
        base = slide_text[:120] if slide_text.strip() else audio_ctx[:120]
        if not base.strip():
            base = "abstract cinematic scene"
        style = styles[i % len(styles)]
        prompt = f"{base.strip()}. {style}, 16:9 aspect ratio, no text, no watermarks"
        
        storyboard.append({
            "slide_index": i,
            "source_slide": slide_idx,
            "time_start": time_start,
            "time_end": min(time_end, total_duration),
            "image_prompt": prompt,
            "use_ai_image": True
        })
    
    print(f"✅ Storyboard dinámico: {num_images} imágenes para {total_duration:.0f}s de audio (1 cada {interval:.0f}s)")
    return storyboard


def build_ffmpeg_list(slide_paths: list, ai_image_paths: list, time_per_slide: float, mode: str) -> str:
    """Construye el archivo de lista de FFmpeg para el modo seleccionado."""
    concat_file = "temp/cinema_list.txt"
    
    with open(concat_file, 'w') as f:
        for i, (slide_path, ai_path) in enumerate(zip(slide_paths, ai_image_paths)):
            abs_slide = os.path.abspath(slide_path)
            
            if mode == "cinema" and ai_path and os.path.exists(ai_path):
                abs_ai = os.path.abspath(ai_path)
                # En modo cinema: primero slide (40% del tiempo) luego imagen IA (60%)
                slide_time = time_per_slide * 0.4
                ai_time = time_per_slide * 0.6
                f.write(f"file '{abs_slide}'\nduration {slide_time:.3f}\n")
                f.write(f"file '{abs_ai}'\nduration {ai_time:.3f}\n")
            else:
                # Modo básico: solo slide
                f.write(f"file '{abs_slide}'\nduration {time_per_slide:.3f}\n")
        
        # Repetir último frame (requerido por concat demuxer)
        last = os.path.abspath(slide_paths[-1])
        if mode == "cinema" and ai_image_paths[-1]:
            last = os.path.abspath(ai_image_paths[-1])
        f.write(f"file '{last}'\n")
    
    return concat_file

# ── ENDPOINTS ────────────────────────────────────────────────
@app.post("/generate")
async def generate_basic(
    audio: UploadFile = File(...),
    slides_pdf: UploadFile = File(...)
):
    """Modo básico: Slides del PPT sincronizadas con audio."""
    try:
        clean_audio = sanitize(audio.filename)
        clean_pdf = sanitize(slides_pdf.filename)
        output_filename = f"VIDEO_{clean_audio}_{clean_pdf}.mp4"
        output_path = os.path.join("output", output_filename)

        audio_path = f"temp/{audio.filename}"
        with open(audio_path, "wb") as f:
            shutil.copyfileobj(audio.file, f)
        
        pdf_raw = f"temp/{slides_pdf.filename}"
        with open(pdf_raw, "wb") as f:
            shutil.copyfileobj(slides_pdf.file, f)
        
        pdf_path = convert_pptx_to_pdf(pdf_raw)
        total_duration = get_duration(audio_path)
        slide_paths = extract_slides_as_images(pdf_path)
        time_per_slide = total_duration / len(slide_paths)
        
        concat_file = f"temp/list_{clean_audio}.txt"
        with open(concat_file, "w") as f:
            for sp in slide_paths:
                f.write(f"file '{os.path.abspath(sp)}'\nduration {time_per_slide:.3f}\n")
            f.write(f"file '{os.path.abspath(slide_paths[-1])}'\n")
        
        print(f"🎬 Renderizando (modo básico): {output_filename}")
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", concat_file, "-i", audio_path,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
            output_path
        ], capture_output=True)
        
        file_size = os.path.getsize(output_path) / (1024 * 1024)
        return {"message": "✅ Video generado!", "filename": output_filename,
                "download_url": f"/download/{output_filename}", "size_mb": round(file_size, 1),
                "mode": "basic", "slides": len(slide_paths)}
    
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e), "detail": traceback.format_exc()})

@app.get("/check-gemini")
async def check_gemini():
    """Verifica disponibilidad de Gemini API. Úsalo antes de intentar Modo Cinema."""
    result = gemini_preflight_check()
    status_code = 200 if result["ok"] else 503
    return JSONResponse(status_code=status_code, content=result)

@app.post("/generate-cinema")
async def generate_cinema(
    audio: UploadFile = File(...),
    slides_pdf: UploadFile = File(...)
):
    """Modo Cinema PRO: Slides originales + Imágenes IA con Ken Burns.
    Alterna entre mostrar la slide del PPT y un clip cinematográfico IA de 7s."""
    try:
        # ✅ PRE-FLIGHT CHECK
        print("🔍 Verificando disponibilidad de Gemini API...")
        preflight = gemini_preflight_check()
        if not preflight["ok"]:
            return JSONResponse(status_code=503, content={
                "error": f"Gemini API no disponible: {preflight['reason']}",
                "suggestion": "Usa el Modo Básico mientras Gemini no esté disponible."
            })
        print(f"✅ Gemini OK ({preflight.get('model')}) — iniciando Cinema PRO")

        clean_audio = sanitize(audio.filename)
        clean_pdf = sanitize(slides_pdf.filename)
        output_filename = f"CINEMA_{clean_audio}_{clean_pdf}.mp4"
        output_path = os.path.join("output", output_filename)

        # 1. Guardar archivos
        audio_path = f"temp/{audio.filename}"
        with open(audio_path, "wb") as f:
            shutil.copyfileobj(audio.file, f)
        
        pdf_raw = f"temp/{slides_pdf.filename}"
        with open(pdf_raw, "wb") as f:
            shutil.copyfileobj(slides_pdf.file, f)
        
        pdf_path = convert_pptx_to_pdf(pdf_raw)
        
        # 2. Extraer slides + texto + duración
        print("📄 Extrayendo diapositivas...")
        slide_paths = extract_slides_as_images(pdf_path, dpi=200)
        slide_texts = extract_slide_texts(pdf_path)
        total_duration = get_duration(audio_path)
        num_slides = len(slide_paths)
        time_per_slide = total_duration / num_slides
        print(f"⏱️  Audio: {total_duration:.1f}s ({total_duration/60:.1f} min) | {num_slides} slides | {time_per_slide:.1f}s por slide")
        
        # 3. Transcribir con Whisper
        try:
            whisper_result = whisper_transcribe(audio_path)
            segments = whisper_result.get("segments", [])
            print(f"🎙️  {len(segments)} segmentos de audio detectados")
        except Exception as e:
            print(f"⚠️  Whisper falló: {e} — usando distribución equitativa")
            segments = []
        
        # 4. Generar storyboard (1 imagen IA por slide)
        print("🎨 Generando storyboard...")
        storyboard = gemini_generate_storyboard(slide_texts, segments)
        
        # 5. Generar imágenes IA (1 por slide)
        print(f"🖼️  Generando {len(storyboard)} imágenes IA...")
        ai_image_paths = []
        for item in storyboard:
            ai_img = imagen_generate_image(item["image_prompt"], item["slide_index"])
            ai_image_paths.append(ai_img)
        
        ai_count = sum(1 for p in ai_image_paths if p is not None)
        print(f"✅ {ai_count}/{len(storyboard)} imágenes IA generadas")
        
        # 6. Ken Burns: clips de 7 segundos máximo por imagen IA
        KEN_BURNS_DURATION = min(7.0, time_per_slide * 0.4)  # 7s o 40% del tiempo, lo que sea menor
        slide_show_time = time_per_slide - KEN_BURNS_DURATION  # Resto del tiempo para la slide
        
        print(f"🎥 Ken Burns: {KEN_BURNS_DURATION:.1f}s por clip | Slide: {slide_show_time:.1f}s")
        print(f"🎥 Generando {ai_count} clips Ken Burns...")
        
        clip_paths = []
        for i, img_path in enumerate(ai_image_paths):
            if img_path and os.path.exists(img_path):
                clip = ken_burns_clip(img_path, i, duration=KEN_BURNS_DURATION)
                clip_paths.append(clip)
            else:
                clip_paths.append(None)
        
        clip_count = sum(1 for c in clip_paths if c is not None)
        print(f"✅ {clip_count} clips Ken Burns generados")
        
        # 7. Convertir slides estáticas a clips de video + concatenar con Ken Burns
        print(f"🎬 Renderizando Cinema PRO: {num_slides} slides + {clip_count} clips Ken Burns...")
        
        all_clips = []
        for i in range(num_slides):
            # Convertir slide PNG a video clip estático
            slide_clip = f"temp/clips/slide_{i:03d}.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-loop", "1",
                "-i", slide_paths[i],
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black",
                "-t", str(slide_show_time),
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-preset", "fast", "-crf", "23", "-r", "25",
                slide_clip
            ], capture_output=True)
            
            if os.path.exists(slide_clip):
                all_clips.append(slide_clip)
            
            # Agregar Ken Burns clip después de la slide
            if i < len(clip_paths) and clip_paths[i] and os.path.exists(clip_paths[i]):
                all_clips.append(clip_paths[i])
        
        print(f"✅ {len(all_clips)} clips totales listos para concatenar")
        
        # 8. Concatenar todos los clips de video
        concat_file = "temp/cinema_clips_list.txt"
        with open(concat_file, 'w') as f:
            for clip in all_clips:
                f.write(f"file '{os.path.abspath(clip)}'\n")
        
        # Paso A: concatenar clips
        temp_video = "temp/cinema_temp.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", concat_file,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "fast", "-crf", "23",
            temp_video
        ], capture_output=True)
        
        # Paso B: combinar con audio
        subprocess.run([
            "ffmpeg", "-y",
            "-i", temp_video, "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            output_path
        ], capture_output=True)
        
        # Limpiar temporales
        if os.path.exists(temp_video):
            os.remove(temp_video)
        
        file_size = os.path.getsize(output_path) / (1024 * 1024)
        
        return {
            "message": f"🎬 Cinema PRO! {num_slides} slides + {clip_count} clips Ken Burns ({KEN_BURNS_DURATION:.0f}s)",
            "filename": output_filename,
            "download_url": f"/download/{output_filename}",
            "size_mb": round(file_size, 1),
            "mode": "cinema_pro",
            "audio_duration_s": round(total_duration, 1),
            "slides_in_ppt": num_slides,
            "ai_images_generated": ai_count,
            "ken_burns_clips": clip_count,
            "slide_show_time_s": round(slide_show_time, 1),
            "ken_burns_time_s": round(KEN_BURNS_DURATION, 1),
        }
    
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e), "detail": traceback.format_exc()})

@app.get("/download/{filename}")
async def download(filename: str):
    path = os.path.join("output", filename)
    if os.path.exists(path):
        return FileResponse(path, media_type="video/mp4", filename=filename)
    return JSONResponse(status_code=404, content={"error": "Archivo no encontrado"})

@app.get("/status")
def status():
    return {
        "status": "running",
        "gemini_text": GENAI_OLD_AVAILABLE,
        "imagen_api": GENAI_NEW_AVAILABLE,
        "whisper": True
    }

@app.get("/")
def root():
    return {"status": "NotebookLM Video Studio — Cinema Edition 🎬"}
