'use client';

import { useEffect, useRef, useState } from 'react';
import Image from 'next/image';
import { Loader2, AlertCircle, View, Smartphone, Box } from 'lucide-react';
import { Button } from '@/components/ui/button';

// Model framing data from backend (normalized models)
interface ModelFraming {
  camera_orbit?: string;
  camera_target?: string;
  field_of_view?: string;
  ar_scale?: string;
  ar_placement?: string;
  scale_factor?: number;
  quality_score?: number;
}

interface ModelViewerProps {
  modelUrl: string;
  posterUrl: string;
  alt: string;
  className?: string;
  framing?: ModelFraming | null;  // Framing data from model_assets
  onLoadStart?: () => void;
  onLoadSuccess?: (loadTimeMs: number) => void;
  onLoadFail?: (error: string) => void;
  onARClick?: () => void;
}

// Detect if device can use any AR mode
function detectARSupport(): { supported: boolean; mode: string } {
  const userAgent = navigator.userAgent.toLowerCase();
  
  // iOS Safari - supports Quick Look (AR)
  const isIOS = /iphone|ipad|ipod/.test(userAgent);
  if (isIOS) {
    // Quick Look is supported on iOS 12+ Safari
    return { supported: true, mode: 'quick-look' };
  }
  
  // Android - supports Scene Viewer
  const isAndroid = /android/.test(userAgent);
  if (isAndroid) {
    // Scene Viewer works on most Android devices with Google Play Services
    return { supported: true, mode: 'scene-viewer' };
  }
  
  // Desktop/other - check WebXR
  if ('xr' in navigator) {
    return { supported: true, mode: 'webxr' };
  }
  
  return { supported: false, mode: 'none' };
}

export function ModelViewer({
  modelUrl,
  posterUrl,
  alt,
  className = '',
  framing,
  onLoadStart,
  onLoadSuccess,
  onLoadFail,
  onARClick,
}: ModelViewerProps) {
  const viewerRef = useRef<HTMLElement>(null);
  const [status, setStatus] = useState<'loading' | 'loaded' | 'error'>('loading');
  const [arSupported, setArSupported] = useState(true); // Default to true, model-viewer handles fallback
  const [arMode, setArMode] = useState('scene-viewer quick-look webxr');
  const startTimeRef = useRef<number>(Date.now());

  useEffect(() => {
    // Detect AR support
    const arInfo = detectARSupport();
    setArSupported(arInfo.supported);
    
    const viewer = viewerRef.current;
    if (!viewer) return;

    startTimeRef.current = Date.now();
    onLoadStart?.();

    const handleLoad = () => {
      const loadTime = Date.now() - startTimeRef.current;
      setStatus('loaded');
      onLoadSuccess?.(loadTime);
      
      // Check if model-viewer detected AR support after load
      // @ts-ignore
      const canActivateAR = viewer.canActivateAR;
      if (canActivateAR !== undefined) {
        setArSupported(canActivateAR);
      }
    };

    const handleError = (event: Event) => {
      setStatus('error');
      onLoadFail?.('Failed to load 3D model');
    };

    const handleARStatus = (event: CustomEvent) => {
      console.log('AR Status:', event.detail);
    };

    viewer.addEventListener('load', handleLoad);
    viewer.addEventListener('error', handleError);
    viewer.addEventListener('ar-status', handleARStatus as EventListener);

    return () => {
      viewer.removeEventListener('load', handleLoad);
      viewer.removeEventListener('error', handleError);
      viewer.removeEventListener('ar-status', handleARStatus as EventListener);
    };
  }, [modelUrl, onLoadStart, onLoadSuccess, onLoadFail]);

  const handleARClick = () => {
    onARClick?.();
    const viewer = viewerRef.current;
    if (viewer) {
      // @ts-ignore - activateAR is a method on model-viewer
      viewer.activateAR?.();
    }
  };

  if (status === 'error') {
    return (
      <div className={`relative bg-gray-100 rounded-xl overflow-hidden ${className}`}>
        <Image
          src={posterUrl}
          alt={alt}
          fill
          className="object-cover"
        />
        <div className="absolute inset-0 bg-black/50 flex flex-col items-center justify-center text-white p-4">
          <AlertCircle className="w-12 h-12 mb-2" />
          <p className="text-center font-medium">Unable to load 3D model</p>
          <p className="text-center text-sm opacity-80">Showing image instead</p>
        </div>
      </div>
    );
  }

  return (
    <div className={`relative bg-gradient-to-br from-gray-50 to-gray-100 rounded-xl overflow-hidden ${className}`}>
      {/* Loading skeleton */}
      {status === 'loading' && (
        <div className="absolute inset-0 z-10 flex items-center justify-center">
          <div className="text-center">
            <Loader2 className="w-8 h-8 animate-spin text-teal-500 mx-auto mb-2" />
            <p className="text-sm text-gray-500">Loading 3D model...</p>
          </div>
        </div>
      )}

      {/* Model Viewer - ar attribute enables AR, ar-modes sets fallback order */}
      {/* Framing data from model_assets ensures consistent AR scale */}
      <model-viewer
        ref={viewerRef}
        src={modelUrl}
        poster={posterUrl}
        alt={alt}
        ar
        ar-modes="scene-viewer webxr quick-look"
        ar-scale={framing?.ar_scale || "fixed"}
        ar-placement={framing?.ar_placement || "floor"}
        camera-orbit={framing?.camera_orbit || "0deg 75deg 105%"}
        camera-target={framing?.camera_target || "auto auto auto"}
        field-of-view={framing?.field_of_view || "30deg"}
        camera-controls
        touch-action="pan-y"
        auto-rotate
        shadow-intensity="1"
        exposure="1"
        loading="eager"
        reveal="auto"
        style={{ width: '100%', height: '100%' }}
      >
        {/* Custom AR button slot */}
        <button 
          slot="ar-button"
          className="absolute bottom-4 left-1/2 -translate-x-1/2 bg-gradient-to-r from-teal-500 to-cyan-500 text-white px-6 py-3 rounded-full shadow-lg flex items-center gap-2 font-medium hover:opacity-90 transition-opacity"
          onClick={onARClick}
        >
          <Box className="w-5 h-5" />
          View in Your Space
        </button>
      </model-viewer>

      {/* Fallback AR Button - shown if model-viewer's button doesn't appear */}
      {status === 'loaded' && (
        <div className="absolute bottom-4 left-0 right-0 flex justify-center pointer-events-none">
          <div className="bg-white/80 backdrop-blur rounded-lg px-3 py-1.5 text-xs text-gray-600 flex items-center gap-1">
            <Box className="w-3 h-3" />
            <span>Tap the button above to view in AR</span>
          </div>
        </div>
      )}
    </div>
  );
}
