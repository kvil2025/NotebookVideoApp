# 🎬 NotebookLM Video Studio — Cinema Edition

Transforma presentaciones PDF/PPT + audio en **videos cinematográficos con IA**.

Genera imágenes fotorrealistas con **Gemini 2.5 Flash** y aplica **efecto Ken Burns** (zoom/pan tipo documental Netflix) para crear videos profesionales sin edición manual.

---

## ✨ Características

### Modo Básico
- Slides del PPT sincronizadas con el audio
- Renderizado rápido con FFmpeg
- Ideal para presentaciones simples

### Modo Cinema PRO 🎥
- **Imágenes IA** generadas por Gemini basadas en el contenido de cada slide
- **Ken Burns Effect**: 6 movimientos cinematográficos (zoom-in, zoom-out, pan izquierda/derecha, zoom esquinas)
- **Transcripción Whisper**: contextualiza las imágenes con el audio narrado
- **Sistema antifallas**: filtros de seguridad desactivados + reintento automático con prompts seguros
- **Adaptación dinámica**: tiempos calculados automáticamente según duración del audio y cantidad de slides

### Pipeline Inteligente
```
PPT (N slides) + Audio (X min)
    ↓
📄 Extracción de slides (PyMuPDF)
    ↓
🎙️ Transcripción con timestamps (Whisper)
    ↓
🎨 Storyboard contextualizado (slide + audio)
    ↓
🖼️ Generación de N imágenes IA (Gemini 2.5 Flash)
    ↓
🎥 Ken Burns Effect por imagen (FFmpeg zoompan)
    ↓
🎬 Video final 1080p: Slides + Clips Ken Burns + Audio
```

---

## 🚀 Inicio Rápido

### Opción 1: Un Solo Click (macOS)
```bash
# Doble click en el Finder:
Start_Studio.command
```

### Opción 2: Manual
```bash
# Terminal 1 — Backend
cd backend
source venv/bin/activate
uvicorn main:app --reload --port 8085

# Terminal 2 — Frontend
cd frontend
npm run dev
```

Abre **http://localhost:5173** en tu navegador.

---

## 📋 Requisitos

- **Python 3.12+** (Homebrew recomendado)
- **Node.js 18+**
- **FFmpeg** instalado (`brew install ffmpeg`)
- **API Key de Google Gemini** (configurada en `backend/main.py`)

### Instalación del Backend
```bash
cd backend
python3.12 -m venv venv
source venv/bin/activate
pip install fastapi "uvicorn[standard]" google-genai google-generativeai openai-whisper PyMuPDF pillow python-multipart
```

### Instalación del Frontend
```bash
cd frontend
npm install
```

---

## 🏗️ Arquitectura

```
NotebookVideoApp/
├── Start_Studio.command    # Launcher 1-click (macOS)
├── README.md
├── backend/
│   ├── main.py             # API FastAPI (endpoints + pipeline)
│   ├── requirements.txt    # Dependencias Python
│   ├── setup_venv.sh       # Script de instalación del venv
│   ├── venv/               # Entorno virtual Python 3.12
│   ├── temp/               # Archivos temporales (slides, clips)
│   └── output/             # Videos generados
└── frontend/
    ├── src/                # React + Vite
    ├── package.json
    └── ...
```

---

## 🎥 Ken Burns — Movimientos Cinematográficos

| # | Efecto | Descripción |
|---|---|---|
| 0 | `zoom-in` | Zoom lento al centro (clásico documental) |
| 1 | `zoom-out` | Zoom out revelando la escena |
| 2 | `pan-R` | Paneo izquierda → derecha + zoom sutil |
| 3 | `pan-L` | Paneo derecha → izquierda + zoom sutil |
| 4 | `zoom-TL` | Zoom hacia esquina superior izquierda |
| 5 | `zoom-BR` | Zoom hacia esquina inferior derecha |

Cada clip incluye **fade in/out de 0.5s** para transiciones suaves.

---

## 🔧 API Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/generate` | Modo Básico: slides + audio |
| `POST` | `/generate-cinema` | Modo Cinema PRO: IA + Ken Burns |
| `GET` | `/check-gemini` | Verificar disponibilidad de Gemini |
| `GET` | `/download/{filename}` | Descargar video generado |
| `GET` | `/status` | Estado del servidor |

---

## 🛡️ Sistema Antifallas

El generador de imágenes incluye triple protección:

1. **Filtros de seguridad desactivados** (`BLOCK_NONE`) para evitar bloqueos innecesarios con contenido esotérico, religioso o temático
2. **Reintento automático** con prompt visual abstracto si Gemini rechaza el contenido original
3. **Fallback offline** con frame cinematográfico generado por Pillow como último recurso

---

## 📊 Adaptación Dinámica

| PPT | Audio | Tiempo/slide | Slide visible | Ken Burns |
|---|---|---|---|---|
| 10 slides | 5 min | 30s | 23s | 7s |
| 15 slides | 10 min | 40s | 33s | 7s |
| 20 slides | 20 min | 60s | 53s | 7s |
| 30 slides | 5 min | 10s | 6s | 4s |

---

## 🧰 Tech Stack

- **Backend**: Python 3.12, FastAPI, Uvicorn
- **AI Image Generation**: Google Gemini 2.5 Flash (native image output)
- **Speech-to-Text**: OpenAI Whisper (base model)
- **PDF Processing**: PyMuPDF (fitz)
- **Video Rendering**: FFmpeg (zoompan, concat, libx264)
- **Frontend**: React + Vite
- **Launcher**: Bash script nativo macOS (.command)

---

## 📝 Licencia

Proyecto privado — Carlos Ávila © 2026
