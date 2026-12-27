import React, { useEffect, useRef, useState } from 'react';
import { Check, Copy, Download, X } from 'lucide-react';
import type { TeamBundle, TeamMapData } from '../types/scouting';
import { buildCoachDossierMarkdown, type FilteredCalloutStat } from '../lib/scouting';

interface DossierDialogProps {
  open: boolean;
  onClose: () => void;
  team: TeamBundle | null;
  mapData: TeamMapData | null;
  callouts: FilteredCalloutStat[];
}

export const DossierDialog: React.FC<DossierDialogProps> = ({
  open,
  onClose,
  team,
  mapData,
  callouts,
}) => {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  if (!team || !mapData) return null;

  const markdown = buildCoachDossierMarkdown(team, mapData, callouts);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback ignored
    }
  };

  const handleDownload = () => {
    const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `cloud9-scouting-${team.name.toLowerCase().replace(/\s+/g, '-')}-${mapData.map}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <dialog
      ref={dialogRef}
      className="dossier-dialog"
      aria-labelledby="dossier-dialog-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose();
      }}
    >
      <div className="dossier-head">
        <h2 id="dossier-dialog-title">
          Pre-match coach brief — {team.name} ({mapData.displayName})
        </h2>
        <button
          type="button"
          className="btn-ghost"
          onClick={onClose}
          aria-label="Close coach brief"
        >
          <X size={15} aria-hidden="true" />
        </button>
      </div>

      <div className="dossier-body">
        <pre className="dossier-pre">{markdown}</pre>
      </div>

      <div className="dossier-foot">
        <span className="section-meta">Ready for Cloud9 match-prep Notion / Discord</span>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn-ghost" onClick={handleDownload}>
            <Download size={14} aria-hidden="true" />
            Download .md
          </button>
          <button type="button" className="btn-primary" onClick={handleCopy}>
            {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
            {copied ? 'Copied brief' : 'Copy Markdown'}
          </button>
        </div>
      </div>
    </dialog>
  );
};
