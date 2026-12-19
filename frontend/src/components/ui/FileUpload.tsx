import { useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import { Camera, FileUp, FileText, X } from 'lucide-react';

interface FileUploadProps {
  selectedFile: File | null;
  onFileSelect: (file: File | null) => void;
  accept?: string;
}

export function FileUpload({
  selectedFile,
  onFileSelect,
  accept = '.pdf,image/*',
}: FileUploadProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const cameraRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    onFileSelect(file);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0] ?? null;
    if (file) onFileSelect(file);
  };

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`rounded-2xl border-2 border-dashed p-6 sm:p-8 text-center cursor-pointer transition-all ${
          isDragging
            ? 'border-[#2879E8] bg-[#E8F2FF]'
            : 'border-[#C5D8F0] bg-[#F7FAFF] hover:border-[#2879E8] hover:bg-[#EFF6FF]'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          onChange={handleChange}
          className="hidden"
        />
        <input
          ref={cameraRef}
          type="file"
          accept="image/*"
          capture="environment"
          onChange={handleChange}
          className="hidden"
        />

        <div className="mx-auto w-12 h-12 rounded-2xl bg-[#E1EEFF] text-[#1559C5] flex items-center justify-center mb-3">
          <FileUp size={22} />
        </div>
        <p className="text-sm font-semibold text-[#0F2544]">
          Drop your prescription or lab report here, or{' '}
          <span className="text-[#2879E8] underline">browse files</span>
        </p>
        <p className="text-xs text-[#6B84A3] mt-1">
          Supports PDF, JPG, PNG up to 15 MB
        </p>

        <div className="mt-4 flex justify-center">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              cameraRef.current?.click();
            }}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold bg-white border border-[#CFE0F5] text-[#0F2544] hover:border-[#2879E8] hover:text-[#1559C5] transition-colors cursor-pointer"
          >
            <Camera size={15} />
            Capture with Camera
          </button>
        </div>
      </div>

      {selectedFile && (
        <div className="flex items-center justify-between gap-3 px-4 py-3 rounded-xl bg-white border border-[#D4E3F5]">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-[#E8F2FF] text-[#1559C5] flex items-center justify-center shrink-0">
              <FileText size={18} />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-[#0F2544] truncate">
                {selectedFile.name}
              </p>
              <p className="text-xs text-[#6B84A3]">
                {Math.max(1, Math.round(selectedFile.size / 1024))} KB •{' '}
                {selectedFile.type || 'Document'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onFileSelect(null)}
            aria-label="Remove selected file"
            className="p-1.5 rounded-lg text-[#6B84A3] hover:text-red-600 hover:bg-red-50 transition-colors cursor-pointer"
          >
            <X size={16} />
          </button>
        </div>
      )}
    </div>
  );
}
