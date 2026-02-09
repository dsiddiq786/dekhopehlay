'use client';

import { useSearchParams } from 'next/navigation';
import { Suspense, useState, useEffect, useRef } from 'react';

// Default URLs for Level 1 Billboard test
const BASE_URL = 'http://192.168.18.9:9000/armenu/fake_ar';
const DEFAULT_CUTOUT = `${BASE_URL}/burger_v2_cutout.png`;
const DEFAULT_GLB = `${BASE_URL}/burger_billboard.glb`;

function FakeARViewerContent() {
  const searchParams = useSearchParams();
  const [mounted, setMounted] = useState(false);
  const [showMarkers, setShowMarkers] = useState(true);
  const imgRef = useRef<HTMLImageElement>(null);
  const [imgLoaded, setImgLoaded] = useState(false);
  
  // Get URLs from params or defaults
  const cutoutUrl = searchParams.get('cutout') || DEFAULT_CUTOUT;
  const glbUrl = searchParams.get('glb') || DEFAULT_GLB;
  
  // Add cache buster to force reload
  const glbUrlWithCache = `${glbUrl}?t=${Date.now()}`;
  
  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return <div className="p-8 text-center">Loading...</div>;
  }

  return (
    <div className="min-h-screen bg-gray-900 p-4">
      {/* Header */}
      <div className="text-center mb-4">
        <h1 className="text-2xl font-bold text-white">Fake AR Level 1: Pixel-Perfect Billboard</h1>
        <p className="text-sm text-gray-400 mt-1">
          KHR_materials_unlit | No depth | Fixed UV orientation
        </p>
        <label className="inline-flex items-center gap-2 mt-2 cursor-pointer">
          <input 
            type="checkbox" 
            checked={showMarkers}
            onChange={(e) => setShowMarkers(e.target.checked)}
            className="w-4 h-4"
          />
          <span className="text-sm text-gray-300">Show corner markers (debug)</span>
        </label>
      </div>

      {/* Main comparison */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 max-w-5xl mx-auto mb-6">
        {/* Cutout PNG (Reference) */}
        <div className="bg-gray-800 rounded-xl overflow-hidden">
          <div className="bg-blue-600 text-white px-4 py-2 text-center font-semibold">
            Cutout PNG (Reference)
          </div>
          <div 
            className="p-4 flex items-center justify-center relative" 
            style={{ 
              height: '400px',
              background: 'repeating-conic-gradient(#333 0% 25%, #222 0% 50%) 50% / 20px 20px'
            }}
          >
            <div className="relative inline-block">
              <img 
                ref={imgRef}
                src={cutoutUrl} 
                alt="Cutout" 
                className="max-w-full max-h-[360px] object-contain"
                onLoad={() => setImgLoaded(true)}
              />
              {/* Corner markers overlay */}
              {showMarkers && imgLoaded && (
                <>
                  {/* Top-Left - RED */}
                  <div className="absolute top-0 left-0 w-6 h-6 bg-red-500 opacity-80 flex items-center justify-center text-[10px] font-bold text-white">
                    TL
                  </div>
                  {/* Top-Right - GREEN */}
                  <div className="absolute top-0 right-0 w-6 h-6 bg-green-500 opacity-80 flex items-center justify-center text-[10px] font-bold text-white">
                    TR
                  </div>
                  {/* Bottom-Left - BLUE */}
                  <div className="absolute bottom-0 left-0 w-6 h-6 bg-blue-500 opacity-80 flex items-center justify-center text-[10px] font-bold text-white">
                    BL
                  </div>
                  {/* Bottom-Right - YELLOW */}
                  <div className="absolute bottom-0 right-0 w-6 h-6 bg-yellow-500 opacity-80 flex items-center justify-center text-[10px] font-bold text-black">
                    BR
                  </div>
                </>
              )}
            </div>
          </div>
          <div className="px-4 py-2 bg-gray-700 text-xs text-gray-300 text-center">
            <span className="text-red-400">TL</span>{' '}
            <span className="text-green-400">TR</span>{' '}
            <span className="text-blue-400">BL</span>{' '}
            <span className="text-yellow-400">BR</span>
            {' '}- corners should match GLB
          </div>
        </div>

        {/* Billboard GLB */}
        <div className="bg-gray-800 rounded-xl overflow-hidden">
          <div className="bg-green-600 text-white px-4 py-2 text-center font-semibold">
            Billboard GLB (model-viewer)
          </div>
          <div 
            style={{ 
              height: '400px',
              background: 'repeating-conic-gradient(#333 0% 25%, #222 0% 50%) 50% / 20px 20px'
            }}
          >
            {/* @ts-ignore */}
            <model-viewer
              src={glbUrlWithCache}
              alt="Billboard 3D Model"
              camera-controls
              style={{ width: '100%', height: '100%', background: 'transparent' }}
              camera-orbit="0deg 90deg 0.25m"
              min-camera-orbit="-15deg 80deg 0.15m"
              max-camera-orbit="15deg 100deg 0.5m"
              field-of-view="35deg"
              disable-tap
              interaction-prompt="none"
            />
          </div>
          <div className="px-4 py-2 bg-gray-700 text-xs text-gray-300 text-center">
            Orbit limited to ±15° | Camera at 90° (front view)
          </div>
        </div>
      </div>

      {/* UV Debug Info */}
      <div className="max-w-xl mx-auto mb-6">
        <div className="bg-gray-800 rounded-xl p-4">
          <h2 className="text-sm font-bold text-white mb-3">UV Mapping Verification</h2>
          <div className="grid grid-cols-2 gap-4 text-xs font-mono">
            <div className="bg-gray-900 p-3 rounded">
              <div className="text-gray-400 mb-2">Vertex → UV (glTF)</div>
              <div className="text-gray-300">BL (-w/2, 0) → (0, 1)</div>
              <div className="text-gray-300">BR (+w/2, 0) → (1, 1)</div>
              <div className="text-gray-300">TL (-w/2, h) → (0, 0)</div>
              <div className="text-gray-300">TR (+w/2, h) → (1, 0)</div>
            </div>
            <div className="bg-gray-900 p-3 rounded">
              <div className="text-gray-400 mb-2">Expected Result</div>
              <div className="text-green-400">✓ Image upright (not flipped)</div>
              <div className="text-green-400">✓ Image not mirrored</div>
              <div className="text-green-400">✓ Corners match PNG</div>
              <div className="text-green-400">✓ Aspect ratio correct</div>
            </div>
          </div>
        </div>
      </div>

      {/* Acceptance Checklist */}
      <div className="max-w-xl mx-auto">
        <div className="bg-gray-800 rounded-xl p-6">
          <h2 className="text-lg font-bold text-white mb-4">Level 1 Acceptance</h2>
          <div className="space-y-3">
            <CheckItem label="GLB orientation matches PNG exactly" critical />
            <CheckItem label="No UV flip (image not upside-down)" critical />
            <CheckItem label="No UV mirror (image not reversed)" critical />
            <CheckItem label="Transparent background preserved" />
            <CheckItem label="Colors match original" />
          </div>
        </div>
      </div>
    </div>
  );
}

function CheckItem({ label, critical }: { label: string; critical?: boolean }) {
  const [checked, setChecked] = useState(false);
  
  return (
    <label className="flex items-center gap-3 cursor-pointer">
      <input 
        type="checkbox" 
        checked={checked}
        onChange={(e) => setChecked(e.target.checked)}
        className="w-5 h-5 rounded border-gray-600 bg-gray-700 text-green-500 focus:ring-green-500"
      />
      <span className={`text-sm ${checked ? 'text-green-400' : critical ? 'text-yellow-300' : 'text-gray-300'}`}>
        {label}
        {critical && !checked && <span className="ml-2 text-xs text-red-400">(CRITICAL)</span>}
      </span>
    </label>
  );
}

export default function FakeARViewerPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-white">Loading viewer...</div>}>
      <FakeARViewerContent />
    </Suspense>
  );
}
