import { Check, Copy, Download, FileCode2 } from 'lucide-react';
import { useState } from 'react';
import { PIPELINE_FILES, PipelineFile } from '../data/pipelineFiles';

export function CodeExplorerView() {
  const [selectedId, setSelectedId] = useState<string>(PIPELINE_FILES[0].id);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const activeFile: PipelineFile =
    PIPELINE_FILES.find((f) => f.id === selectedId) ?? PIPELINE_FILES[0];
  const lines = activeFile.content.split('\n');

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(activeFile.content);
      setCopiedId(activeFile.id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Fallback silencioso si el navegador restringe el portapapeles
    }
  };

  const handleDownloadSingle = () => {
    const blob = new Blob([activeFile.content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = activeFile.filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Código Fuente del Pipeline en Python
          </h1>
          <p className="mt-1 text-sm text-slate-600 max-w-2xl">
            Módulos ejecutables orientados a objetos construidos con Playwright, BeautifulSoup,
            Pandas, urllib.parse y openpyxl. Selecciona un archivo para inspeccionar o descargar.
          </p>
        </div>
        <div className="text-xs text-slate-500 font-mono tabular-nums shrink-0">
          {PIPELINE_FILES.length} archivos · Python 3.11+
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 border border-slate-200 bg-white rounded-xl overflow-hidden">
        <aside className="lg:col-span-3 border-b lg:border-b-0 lg:border-r border-slate-200 bg-slate-50/70 p-3">
          <div className="px-2 py-1.5 text-xs font-medium text-slate-500">
            Estructura python_pipeline/
          </div>
          <nav className="mt-1 flex lg:flex-col gap-1 overflow-x-auto pb-1 lg:pb-0">
            {PIPELINE_FILES.map((file) => {
              const isSelected = file.id === activeFile.id;
              return (
                <button
                  key={file.id}
                  type="button"
                  onClick={() => setSelectedId(file.id)}
                  className={`flex items-center justify-between gap-2 px-3 py-2 text-left text-xs rounded-lg transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 ${
                    isSelected
                      ? 'bg-white text-slate-900 font-semibold border border-slate-200'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100/80 border border-transparent'
                  }`}
                >
                  <span className="flex items-center gap-2 truncate">
                    <FileCode2 className="w-3.5 h-3.5 shrink-0 text-slate-400" />
                    <span className="font-mono">{file.filename}</span>
                  </span>
                </button>
              );
            })}
          </nav>
        </aside>

        <section className="lg:col-span-9 flex flex-col min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 border-b border-slate-200 bg-white">
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <span className="font-medium text-slate-700">{activeFile.layer}</span>
                <span aria-hidden="true">·</span>
                <span className="font-mono">{activeFile.zipPath}</span>
                <span aria-hidden="true">·</span>
                <span className="font-mono tabular-nums">{lines.length} líneas</span>
              </div>
              <p className="mt-1 text-sm text-slate-700">{activeFile.summary}</p>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
              >
                {copiedId === activeFile.id ? (
                  <>
                    <Check className="w-3.5 h-3.5 text-emerald-600" />
                    <span>Copiado</span>
                  </>
                ) : (
                  <>
                    <Copy className="w-3.5 h-3.5 text-slate-500" />
                    <span>Copiar código</span>
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={handleDownloadSingle}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
              >
                <Download className="w-3.5 h-3.5 text-slate-500" />
                <span>Descargar archivo</span>
              </button>
            </div>
          </div>

          <div className="overflow-auto max-h-[640px] bg-slate-950 text-slate-100 p-4 text-xs leading-6 font-mono">
            <table className="w-full border-collapse">
              <tbody>
                {lines.map((line, idx) => (
                  <tr key={idx} className="hover:bg-slate-900/70">
                    <td className="select-none pr-4 text-right text-slate-500 w-10 align-top tabular-nums">
                      {idx + 1}
                    </td>
                    <td className="whitespace-pre text-slate-100">{line || ' '}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}
