import React, { useState } from "react";
import { RotateCcw, X, ZoomIn, ZoomOut } from "lucide-react";

interface ImageLightboxProps {
  open: boolean;
  src: string;
  title: string;
  onClose: () => void;
}

export const ImageLightbox: React.FC<ImageLightboxProps> = ({ open, src, title, onClose }) => {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [origin, setOrigin] = useState({ x: 0, y: 0 });

  if (!open || !src) return null;

  const reset = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex flex-col"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="flex items-center justify-between px-5 py-3.5 border-b border-[#23252F] bg-[#0C0C0F]">
        <span className="text-sm font-medium text-[#F4F4F6] truncate">{title}</span>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.25).toFixed(2)))}
            className="p-2 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#F4F4F6] hover:border-amber-400/50"
            title="Zoom out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-xs font-mono text-[#A1A6B3] w-12 text-center">
            {Math.round(zoom * 100)}%
          </span>
          <button
            onClick={() => setZoom((z) => Math.min(5, +(z + 0.25).toFixed(2)))}
            className="p-2 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#F4F4F6] hover:border-amber-400/50"
            title="Zoom in"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            onClick={reset}
            className="p-2 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#F4F4F6] hover:border-amber-400/50"
            title="Reset zoom"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              reset();
              onClose();
            }}
            className="p-2 rounded-lg bg-rose-500/20 border border-rose-500/40 text-rose-200 hover:bg-rose-500/30"
            title="Close fullscreen"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div
        className="flex-1 overflow-hidden flex items-center justify-center cursor-grab active:cursor-grabbing select-none"
        onMouseDown={(e) => {
          setDragging(true);
          setOrigin({ x: e.clientX - pan.x, y: e.clientY - pan.y });
        }}
        onMouseMove={(e) => {
          if (dragging) setPan({ x: e.clientX - origin.x, y: e.clientY - origin.y });
        }}
        onMouseUp={() => setDragging(false)}
        onMouseLeave={() => setDragging(false)}
      >
        <img
          src={src}
          alt={title}
          draggable={false}
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
            transition: dragging ? "none" : "transform 150ms ease",
          }}
          className="max-h-[85vh] max-w-[90vw] object-contain rounded-lg"
        />
      </div>
    </div>
  );
};
