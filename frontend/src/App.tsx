import React, { useState, useRef } from 'react';
import { UploadCloud, Video, Music, Loader2, CheckCircle, Download, Sparkles, Film, Cpu } from 'lucide-react';

const API = 'http://localhost:8085';

type Mode = 'basic' | 'cinema';
type Status = 'idle' | 'processing' | 'done';
type Result = { filename: string; url: string; mode: string; slides: number; ai_images?: number; storyboard?: any[] };

function StepIndicator({ label, active, done }: { label: string; active: boolean; done: boolean }) {
  return (
    <div className={`flex items-center gap-2 text-sm transition-all ${done ? 'text-emerald-400' : active ? 'text-blue-300 animate-pulse' : 'text-slate-600'}`}>
      {done ? <CheckCircle className="w-4 h-4" /> : active ? <Loader2 className="w-4 h-4 animate-spin" /> : <div className="w-4 h-4 rounded-full border border-slate-700" />}
      {label}
    </div>
  );
}

function App() {
  const [mode, setMode] = useState<Mode>('basic');
  const [status, setStatus] = useState<Status>('idle');
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [slidesFile, setSlidesFile] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [step, setStep] = useState(0);
  const audioRef = useRef<HTMLInputElement>(null);
  const slidesRef = useRef<HTMLInputElement>(null);

  const steps = mode === 'cinema'
    ? ['Convirtiendo presentación...', 'Extrayendo diapositivas...', 'Transcribiendo audio (Whisper)...', 'Generando storyboard (Gemini)...', 'Generando imágenes IA (Imagen 3.0)...', 'Renderizando video final...']
    : ['Convirtiendo presentación...', 'Extrayendo diapositivas...', 'Renderizando video...'];

  const handleDrop = (setter: (f: File) => void) => (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.dataTransfer.files[0]) setter(e.dataTransfer.files[0]);
  };

  const handleRender = async () => {
    if (!audioFile || !slidesFile) {
      alert('Por favor sube ambos archivos.');
      return;
    }
    setStatus('processing');
    setStep(0);

    // Simular progreso visual
    const interval = setInterval(() => {
      setStep(s => s < steps.length - 1 ? s + 1 : s);
    }, mode === 'cinema' ? 8000 : 3000);

    const formData = new FormData();
    formData.append('audio', audioFile);
    formData.append('slides_pdf', slidesFile);

    try {
      const endpoint = mode === 'cinema' ? '/generate-cinema' : '/generate';
      const response = await fetch(`${API}${endpoint}`, { method: 'POST', body: formData });
      const data = await response.json();
      clearInterval(interval);

      if (response.ok) {
        setResult({
          filename: data.filename,
          url: `${API}${data.download_url}`,
          mode: data.mode,
          slides: data.slides,
          ai_images: data.ai_images_generated,
          storyboard: data.storyboard
        });
        setStep(steps.length);
        setStatus('done');
      } else {
        const msg = data.error || JSON.stringify(data);
        const suggestion = data.suggestion ? `\n\n💡 ${data.suggestion}` : '';
        alert(`❌ ${msg}${suggestion}`);
        setStatus('idle');
      }
    } catch (err) {
      clearInterval(interval);
      alert(`Error de conexión con el servidor en ${API}`);
      setStatus('idle');
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col items-center py-16 font-sans">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-indigo-900/20 via-slate-950 to-slate-950 -z-10" />

      <div className="max-w-3xl w-full px-6">
        {/* Header */}
        <div className="text-center mb-12">
          <div className="inline-flex items-center gap-2 bg-indigo-500/10 border border-indigo-500/30 rounded-full px-4 py-1.5 text-indigo-300 text-sm mb-6">
            <Sparkles className="w-3.5 h-3.5" /> Powered by Gemini + Whisper + FFmpeg
          </div>
          <h1 className="text-5xl font-bold mb-3 bg-gradient-to-r from-blue-400 via-indigo-400 to-purple-400 bg-clip-text text-transparent">
            NotebookLM Video Studio
          </h1>
          <p className="text-slate-400 text-lg">Convierte tu investigación en videos cinematográficos con IA</p>
        </div>

        {/* Mode Selector */}
        <div className="grid grid-cols-2 gap-4 mb-8">
          <button
            onClick={() => setMode('basic')}
            disabled={status === 'processing'}
            className={`p-5 rounded-2xl border-2 text-left transition-all ${mode === 'basic' ? 'border-blue-500 bg-blue-500/10' : 'border-slate-800 hover:border-slate-600 bg-slate-900/30'}`}
          >
            <Film className={`w-6 h-6 mb-2 ${mode === 'basic' ? 'text-blue-400' : 'text-slate-500'}`} />
            <div className="font-semibold">Modo Básico</div>
            <div className="text-sm text-slate-500 mt-1">Sincroniza slides con audio</div>
          </button>
          <button
            onClick={() => setMode('cinema')}
            disabled={status === 'processing'}
            className={`p-5 rounded-2xl border-2 text-left transition-all relative overflow-hidden ${mode === 'cinema' ? 'border-purple-500 bg-purple-500/10' : 'border-slate-800 hover:border-slate-600 bg-slate-900/30'}`}
          >
            <div className="absolute top-2 right-2 bg-purple-500/20 text-purple-300 text-xs px-2 py-0.5 rounded-full border border-purple-500/30">IA</div>
            <Cpu className={`w-6 h-6 mb-2 ${mode === 'cinema' ? 'text-purple-400' : 'text-slate-500'}`} />
            <div className="font-semibold">Modo Cinema 🎬</div>
            <div className="text-sm text-slate-500 mt-1">Slides + Imágenes generadas por IA</div>
          </button>
        </div>

        {/* Upload Zones */}
        <div className="grid md:grid-cols-2 gap-5 mb-6">
          <div
            className={`rounded-2xl p-7 flex flex-col items-center cursor-pointer transition-all border-2 border-dashed group ${audioFile ? 'border-blue-400 bg-blue-900/10' : 'border-slate-800 hover:border-blue-500/50 hover:bg-slate-800/40'}`}
            onClick={() => audioRef.current?.click()}
            onDragOver={e => { e.preventDefault(); e.stopPropagation(); }}
            onDrop={handleDrop(setAudioFile)}
          >
            <div className="p-4 bg-slate-800 rounded-full mb-3 group-hover:scale-110 transition-transform">
              {audioFile ? <CheckCircle className="w-7 h-7 text-blue-400" /> : <Music className="w-7 h-7 text-blue-400" />}
            </div>
            <div className="font-semibold mb-1 text-center">{audioFile ? audioFile.name : 'Audio Overview'}</div>
            <div className="text-xs text-slate-500 text-center">{audioFile ? `${(audioFile.size/1024/1024).toFixed(1)} MB` : '.mp3 / .mp4 de NotebookLM'}</div>
            <input ref={audioRef} type="file" accept="audio/*,video/mp4" className="hidden"
              onChange={e => e.target.files && setAudioFile(e.target.files[0])} />
          </div>

          <div
            className={`rounded-2xl p-7 flex flex-col items-center cursor-pointer transition-all border-2 border-dashed group ${slidesFile ? 'border-cyan-400 bg-cyan-900/10' : 'border-slate-800 hover:border-cyan-500/50 hover:bg-slate-800/40'}`}
            onClick={() => slidesRef.current?.click()}
            onDragOver={e => { e.preventDefault(); e.stopPropagation(); }}
            onDrop={handleDrop(setSlidesFile)}
          >
            <div className="p-4 bg-slate-800 rounded-full mb-3 group-hover:scale-110 transition-transform">
              {slidesFile ? <CheckCircle className="w-7 h-7 text-cyan-400" /> : <UploadCloud className="w-7 h-7 text-cyan-400" />}
            </div>
            <div className="font-semibold mb-1 text-center">{slidesFile ? slidesFile.name : 'Presentación'}</div>
            <div className="text-xs text-slate-500 text-center">{slidesFile ? `${(slidesFile.size/1024/1024).toFixed(1)} MB` : '.pdf / .pptx'}</div>
            <input ref={slidesRef} type="file" accept=".pdf,.pptx,.ppt" className="hidden"
              onChange={e => e.target.files && setSlidesFile(e.target.files[0])} />
          </div>
        </div>

        {/* Progress Steps */}
        {status === 'processing' && (
          <div className="bg-slate-900/60 border border-slate-800 rounded-2xl p-5 mb-6">
            <div className="text-sm text-slate-400 mb-3 font-medium">Progreso del renderizado</div>
            <div className="space-y-2">
              {steps.map((s, i) => (
                <StepIndicator key={i} label={s} active={i === step} done={i < step} />
              ))}
            </div>
          </div>
        )}

        {/* Render Button */}
        <button
          onClick={handleRender}
          disabled={status === 'processing' || !audioFile || !slidesFile}
          className={`w-full py-4 rounded-xl font-bold text-lg transition-all flex items-center justify-center gap-3 disabled:opacity-40 disabled:cursor-not-allowed shadow-lg ${
            mode === 'cinema'
              ? 'bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 shadow-purple-900/30'
              : 'bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-500 hover:to-cyan-500 shadow-blue-900/30'
          }`}
        >
          {status === 'idle' && <><Video className="w-6 h-6" /> {mode === 'cinema' ? '🎬 Generar Video Cinema' : 'Sincronizar y Renderizar'}</>}
          {status === 'processing' && <><Loader2 className="w-6 h-6 animate-spin" /> Procesando... (puede tardar varios minutos)</>}
          {status === 'done' && <><CheckCircle className="w-6 h-6" /> ¡Completado!</>}
        </button>

        {/* Result */}
        {status === 'done' && result && (
          <div className="mt-6 bg-emerald-500/10 border border-emerald-500/40 rounded-2xl p-7">
            <div className="flex items-center gap-3 mb-4">
              <CheckCircle className="w-8 h-8 text-emerald-400" />
              <div>
                <div className="font-bold text-xl text-emerald-400">¡Video Listo!</div>
                <div className="text-slate-400 text-sm font-mono">{result.filename}</div>
              </div>
            </div>

            {result.storyboard && result.storyboard.length > 0 && (
              <div className="bg-slate-900/60 rounded-xl p-4 mb-4 max-h-40 overflow-y-auto">
                <div className="text-xs text-slate-500 font-medium mb-2 uppercase tracking-wider">Storyboard IA</div>
                {result.storyboard.map((s: any, i: number) => (
                  <div key={i} className="text-xs text-slate-400 mb-1">
                    <span className="text-purple-400 font-mono">Slide {s.slide}:</span> {s.prompt}...
                  </div>
                ))}
              </div>
            )}

            <div className="flex gap-3">
              <a href={result.url} download={result.filename}
                className="flex-1 flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-500 text-white font-bold py-3 px-6 rounded-xl transition-all">
                <Download className="w-5 h-5" /> Descargar Video
              </a>
              <button
                onClick={() => { setStatus('idle'); setAudioFile(null); setSlidesFile(null); setResult(null); setStep(0); }}
                className="bg-slate-800 hover:bg-slate-700 text-white font-bold py-3 px-6 rounded-xl transition-all">
                Nuevo Video
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
