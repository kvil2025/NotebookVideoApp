#!/bin/bash
# NotebookLM Video Studio — Launcher
# Arranca el backend y el frontend, abre el navegador automáticamente

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$APP_DIR/backend"
FRONTEND_DIR="$APP_DIR/frontend"
PORT_BACKEND=8085
PORT_FRONTEND=5174

echo "🎬 Iniciando NotebookLM Video Studio..."

# Liberar puertos si están ocupados
lsof -ti:$PORT_BACKEND | xargs kill -9 2>/dev/null
lsof -ti:$PORT_FRONTEND | xargs kill -9 2>/dev/null
sleep 1

# Verificar venv
if [ ! -f "$BACKEND_DIR/venv/bin/activate" ]; then
    echo "⚠️  Creando entorno virtual..."
    python3 -m venv "$BACKEND_DIR/venv"
    source "$BACKEND_DIR/venv/bin/activate"
    pip install fastapi uvicorn pymupdf google-generativeai python-multipart
else
    source "$BACKEND_DIR/venv/bin/activate"
fi

# Instalar google-genai si hay conexión
pip install google-genai openai-whisper 2>/dev/null &

# Arrancar Backend
echo "🔧 Arrancando servidor Python en puerto $PORT_BACKEND..."
cd "$BACKEND_DIR"
uvicorn main:app --port $PORT_BACKEND --host 127.0.0.1 &
BACKEND_PID=$!

# Esperar a que el backend responda
echo "⏳ Esperando al backend..."
for i in {1..15}; do
    sleep 1
    if curl -s http://localhost:$PORT_BACKEND/ > /dev/null 2>&1; then
        echo "✅ Backend listo"
        break
    fi
done

# Arrancar Frontend
echo "⚛️  Arrancando interfaz web..."
cd "$FRONTEND_DIR"
npm run dev --silent &
FRONTEND_PID=$!
sleep 4

# Abrir navegador
echo "🌐 Abriendo navegador..."
open "http://localhost:$PORT_FRONTEND"

echo ""
echo "═══════════════════════════════════════"
echo "  🎬 NotebookLM Video Studio"
echo "  🔧 Backend:  http://localhost:$PORT_BACKEND"
echo "  🌐 App:      http://localhost:$PORT_FRONTEND"
echo "  Para cerrar: Ctrl+C"
echo "═══════════════════════════════════════"
echo ""

# Esperar (mantener vivo)
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo '👋 Cerrando...'; exit" SIGINT SIGTERM
wait $BACKEND_PID
