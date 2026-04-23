#!/bin/bash
# ============================================
# Script para instalar dependencias en el nuevo venv Python 3.12
# Ejecutar desde tu terminal REAL (con internet)
# ============================================

cd /Users/cavila/.gemini/antigravity/scratch/NotebookVideoApp/backend

# Activar el venv nuevo (Python 3.12)
source venv/bin/activate

echo "🐍 Python: $(python --version)"
echo "📦 Instalando dependencias..."

# Actualizar pip
pip install --upgrade pip

# Instalar todo
pip install \
  fastapi \
  "uvicorn[standard]" \
  google-genai \
  google-generativeai \
  openai-whisper \
  PyMuPDF \
  pillow \
  python-multipart

echo ""
echo "✅ Instalación completa!"
echo ""

# Verificar
echo "🧪 Verificando Gemini API..."
echo "⚠️  Asegúrate de tener GEMINI_API_KEY en backend/.env"
echo ""
echo "🚀 Para iniciar el backend:"
echo "   source venv/bin/activate"
echo "   export \$(grep -v '^#' .env | xargs)"
echo "   uvicorn main:app --reload --port 8085"
