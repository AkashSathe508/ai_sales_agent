import React, { useRef, useState } from "react";
import { UploadCloud, FileText, X } from "lucide-react";
import { cn } from "@/utils/cn";
import { GlassSurface } from "./glass-surface";

export function FileUpload({
  accept,
  multiple = false,
  disabled = false,
  onFilesSelected,
  helperText = "Drag and drop files here, or click to browse",
  selectedFiles = [],
  onRemoveFile,
  error,
  className,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (filesList) => {
    if (disabled || !filesList) return;
    const arr = Array.from(filesList);
    if (arr.length > 0) onFilesSelected?.(arr);
  };

  return (
    <div className={cn("space-y-2", className)}>
      <GlassSurface
        level={1}
        interactive={!disabled}
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-disabled={disabled || undefined}
        aria-label="Upload files"
        onClick={() => !disabled && inputRef.current?.click()}
        onKeyDown={(e) => {
          if (!disabled && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer?.files);
        }}
        className={cn(
          "flex flex-col items-center justify-center rounded-md border border-dashed p-6 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          dragging && "border-[var(--brand-primary)] bg-[var(--brand-soft)]",
          error && "border-[var(--color-danger)]",
          disabled && "opacity-50 cursor-not-allowed",
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          multiple={multiple}
          disabled={disabled}
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
        <UploadCloud
          className="h-7 w-7 text-[var(--brand-primary)] mb-2"
          aria-hidden="true"
        />
        <p className="text-xs font-medium text-[var(--text-primary)]">
          {helperText}
        </p>
        {accept && (
          <p className="text-[11px] text-[var(--text-muted)] mt-1">
            Accepted: {accept}
          </p>
        )}
      </GlassSurface>

      {error && (
        <p role="alert" className="text-xs text-[var(--color-danger)]">
          {error}
        </p>
      )}

      {selectedFiles.length > 0 && (
        <ul className="space-y-1.5">
          {selectedFiles.map((file, idx) => (
            <li
              key={`${file.name}-${idx}`}
              className="glass-2 flex items-center justify-between gap-2 rounded-sm px-3 py-2 text-xs text-[var(--text-primary)]"
            >
              <span className="inline-flex items-center gap-2 truncate">
                <FileText className="h-3.5 w-3.5 text-[var(--brand-primary)] shrink-0" />
                <span className="truncate">{file.name}</span>
              </span>
              {onRemoveFile && (
                <button
                  type="button"
                  onClick={() => onRemoveFile(idx)}
                  aria-label={`Remove ${file.name}`}
                  className="rounded p-0.5 text-[var(--text-muted)] hover:text-[var(--color-danger)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
