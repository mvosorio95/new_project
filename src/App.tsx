import { Code2, Download, Layers, SlidersHorizontal } from 'lucide-react';
import { useState } from 'react';
import { ArchitectureView } from './components/ArchitectureView';
import { CodeExplorerView } from './components/CodeExplorerView';
import { CrmRulesTesterView } from './components/CrmRulesTesterView';
import { PIPELINE_FILES, buildPythonPackageZip } from './data/pipelineFiles';

type WorkspaceSection = 'code' | 'architecture' | 'rules';

export default function App() {
  const [activeSection, setActiveSection] = useState<WorkspaceSection>('code');

  const handleDownloadZip = () => {
    const blob = buildPythonPackageZip(PIPELINE_FILES);
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'python_pipeline_rd.zip';
    a.click();
    URL.revokeObjectURL(url);
  };

  const navItems: { id: WorkspaceSection; label: string; icon: typeof Code2 }[] = [
    { id: 'code', label: 'Código Python', icon: Code2 },
    { id: 'architecture', label: 'Arquitectura ETL', icon: Layers },
    { id: 'rules', label: 'Validador CRM', icon: SlidersHorizontal },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      <aside className="w-full lg:w-64 shrink-0 bg-white border-b lg:border-b-0 lg:border-r border-slate-200 flex flex-col">
        <div className="px-5 py-4 border-b border-slate-200">
          <span className="text-base font-bold tracking-tight text-slate-900 whitespace-nowrap">
            LeadPipeline RD
          </span>
        </div>

        <nav className="p-3 flex lg:flex-col gap-1 overflow-x-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveSection(item.id)}
                className={`flex items-center gap-2.5 px-3 py-2 text-sm rounded-lg transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 ${
                  active
                    ? 'bg-slate-900 text-white font-medium'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="hidden lg:block mt-auto p-5 border-t border-slate-200 text-xs text-slate-500 space-y-2">
          <div className="font-medium text-slate-700">Fuentes Configuradas</div>
          <div>DRListings Proyectos RD</div>
          <div>Fiduciaria Popular</div>
          <div className="pt-2 border-t border-slate-100 font-mono text-slate-600">
            Checkpoint: cada 25 leads
          </div>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between gap-4">
          <div className="text-xs text-slate-500 truncate">
            <span>LeadPipeline RD</span>
            <span className="mx-2 text-slate-300">/</span>
            <span className="text-slate-900 font-medium">
              {navItems.find((n) => n.id === activeSection)?.label}
            </span>
          </div>

          <button
            type="button"
            onClick={handleDownloadZip}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-lg hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Descargar Paquete (.zip)</span>
          </button>
        </header>

        <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {activeSection === 'code' && <CodeExplorerView />}
          {activeSection === 'architecture' && <ArchitectureView />}
          {activeSection === 'rules' && <CrmRulesTesterView />}
        </main>
      </div>
    </div>
  );
}
