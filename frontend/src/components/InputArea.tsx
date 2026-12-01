// WP-07: Intelligent Conversational Interface
// Input area component

import React from 'react';
import { Box, Button, TextField, IconButton, LinearProgress } from '@mui/material';
import { Paperclip, Upload } from 'lucide-react';

interface InputAreaProps {
  value: string;
  onChange: (e: React.ChangeEvent<HTMLTextAreaElement>) => void;
  onSend: () => void;
  disabled: boolean;
  onRetry?: () => void;
  onStop?: () => void;
  onUpload?: (file: File) => void;
  documents?: Array<{ document_id: string; title: string; source_file: string; chunk_count: number }>;
  uploading?: boolean;
  uploadProgress?: { name: string; progress: number } | null;
}

export function InputArea({
  value,
  onChange,
  onSend,
  disabled,
  onRetry,
  onStop,
  onUpload,
  documents = [],
  uploading,
  uploadProgress,
}: InputAreaProps) {
  const [attachments, setAttachments] = React.useState<File[]>([]);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files) {
      const newFiles = Array.from(files);
      setAttachments((prev) => [...prev, ...newFiles]);
    }
  };

  const handleUploadAll = () => {
    if (!onUpload) return;
    attachments.forEach((f) => onUpload(f));
    setAttachments([]);
  };

  const removeAttachment = (index: number) => {
    setAttachments((prev) => prev.filter((_, i) => i !== index));
  };

  return (
    <Box sx={{ padding: 12, paddingRight: 16, background: '#ffffff', borderTop: '1px solid', borderColor: '#e5e7eb' }}>
      {documents.length > 0 && (
        <Box sx={{ p: 1, borderBottom: '1px solid #e5e7eb', background: '#fbfdfb' }}>
          <Box sx={{ fontSize: 11, color: '#6b7280', mb: 1 }}>Dokumen terindeks:</Box>
          <Box sx={{ display: 'flex', gap: 1, overflowX: 'auto', mb: 1 }}>
            {documents.map((d) => (
              <Box
                key={d.document_id}
                sx={{
                  px: 1, py: 0.5, borderRadius: 6, background: '#eef2ff', color: '#1d4ed8',
                  fontSize: 11, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
                }}
                title={d.title}
              >
                {d.title}
              </Box>
            ))}
          </Box>
        </Box>
      )}

      <Box sx={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <TextField
          minRows={1}
          maxRows={4}
          multiline
          value={value}
          onChange={(e) => onChange(e as React.ChangeEvent<HTMLTextAreaElement>)}
          disabled={disabled}
          rows={1}
          sx={{
            padding: '8px 12px',
            border: '1px solid #e5e7eb',
            borderRadius: '8px',
            fontSize: 14,
            fontFamily: 'system-ui, -apple-system, sans-serif',
          }}
          placeholder="Ketik pertanyaan Anda (Contoh: persyaratan pembuatan KTP-el)..."
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        <Box sx={{ display: 'flex', gap: 6, flexShrink: 0 }}>
          <Input
            accept=".pdf"
            id="file-upload"
            multiple
            style={{ display: 'none' }}
            onChange={handleFileSelect}
          />
          <label htmlFor="file-upload" className="btn ghost small">
            <Upload size={16} /> Lampiran PDF
          </label>
          {attachments.length > 0 && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, p: 0.5, border: '1px solid #e5e7eb', borderRadius: 6, background: '#fbfdfb' }}>
              {attachments.map((f, i) => (
                <Box key={i} sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 0.5, py: 0.25, fontSize: 11 }}>
                  <Paperclip size={14} color="#6b7280" />
                  <span>{f.name}</span>
                  <IconButton
                    size="small"
                    onClick={() => removeAttachment(i)}
                    sx={{ p: 0.25, color: '#dc2626', '&:hover': { bgcolor: '#fef2f2' } }}
                    title="Hapus"
                  >
                    ×
                  </IconButton>
                </Box>
              ))}
              <Button
                variant="text"
                onClick={handleUploadAll}
                disabled={uploading}
                sx={{ p: 0.5, color: '#1d4ed8', fontWeight: 600, fontSize: 11, '&:hover': { color: '#1e40af' } }}
              >
                Unggah
              </Button>
            </Box>
          )}
          {uploadProgress && (
            <Box sx={{ p: 0.5, fontSize: 11, color: '#6b7280', minWidth: 120 }}>
              {uploadProgress.name} {uploadProgress.progress}%
              <LinearProgress
                variant="determinate"
                value={uploadProgress.progress}
                sx={{ height: 4, mt: 0.5, borderRadius: 2 }}
              />
            </Box>
          )}
          {disabled && onStop ? (
            <IconButton
              className="btn stop"
              title="Hentikan"
              onClick={onStop}
              sx={{ background: '#dc2626', color: '#fff', '&:hover': { background: '#b91c1c' } }}
            >
              Hentikan
            </IconButton>
          ) : disabled && onRetry ? (
            <button className="btn retry" title="Coba lagi" onClick={onRetry}>
              Coba lagi
            </button>
          ) : (
            <button className="btn primary" title="Kirim" onClick={onSend} disabled={disabled}>
              Kirim
            </button>
          )}
        </Box>
      </Box>
    </Box>
  );
}

function Input(props: React.ComponentPropsWithRef<'input'>) {
  return <input {...props} />;
}
