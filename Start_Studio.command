#!/bin/bash

# Obtener la ruta absoluta del directorio donde está este script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

echo "========================================================"
echo " 🎬 Iniciando NotebookLM Video Studio (Cinema Edition) "
echo "========================================================"

# 1. Iniciar el backend en segundo plano
echo "🚀 Arrancando Servidor Backend (Puerto 8085)..."
cd "$DIR/backend"
source venv/bin/activate
# Cargar variables de entorno (.env)
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
    echo "🔑 API Key cargada desde .env"
fi
uvicorn main:app --reload --port 8085 &
BACKEND_PID=$!

# 2. Iniciar el frontend en segundo plano
echo "🌐 Arrancando Interfaz Web (React/Vite)..."
cd "$DIR/frontend"
npm run dev &
FRONTEND_PID=$!

# 3. Esperar a que los servicios levanten
sleep 3

# 4. Abrir la URL en el navegador por defecto
echo "🖥️  Abriendo el estudio en tu navegador..."
open "http://localhost:5173"

echo ""
echo "✅ ¡Todo listo! El sistema está funcionando."
echo "⚠️  IMPORTANTE: Para APAGAR el sistema, mantén esta ventana abierta y presiona Ctrl+C."
echo ""

# Función para detener todos los procesos al salir
cleanup() {
    echo ""
    echo "🛑 Deteniendo el backend y frontend..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo "👋 ¡Hasta luego!"
    exit
}

# Capturar señales de cierre (Ctrl+C o cierre de terminal) para ejecutar cleanup
trap cleanup SIGINT SIGTERM EXIT

# Mantener la ventana viva esperando a que el usuario termine
wait
