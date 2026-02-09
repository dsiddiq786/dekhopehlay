'use client';

import { useEffect, useState, useRef } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Image from 'next/image';
import { motion } from 'framer-motion';
import { ArrowLeft, Tag, Info, MapPin } from 'lucide-react';
import { publicApi, analyticsApi } from '@/lib/api';
import { useAnalyticsStore } from '@/lib/store';
import { formatPrice } from '@/lib/utils';
import { ModelViewer } from '@/components/model-viewer';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/skeleton';

interface ModelFraming {
  camera_orbit?: string;
  camera_target?: string;
  field_of_view?: string;
  ar_scale?: string;
  ar_placement?: string;
  scale_factor?: number;
  quality_score?: number;
}

interface ItemData {
  id: string;
  name: string;
  description: string;
  price_pkr: number;
  category?: string;
  tags: string[];
  specs: Record<string, any>;
  poster_url: string;
  model_url: string;
  model_url_lod_med: string | null;
  model_url_lod_low: string | null;
  is_featured: boolean;
  model_framing?: ModelFraming | null;
}

export default function ItemDetailPage() {
  const params = useParams();
  const router = useRouter();
  const slug = params.slug as string;
  const itemId = params.itemId as string;
  
  const [item, setItem] = useState<ItemData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showLocationConsent, setShowLocationConsent] = useState(false);
  
  const { sessionId, visitorId } = useAnalyticsStore();
  const viewStartTime = useRef<number>(Date.now());
  const menuIdRef = useRef<string | null>(null);

  useEffect(() => {
    const fetchItem = async () => {
      try {
        // First get the menu to get menu_id
        const menuResponse = await publicApi.getMenu(slug);
        menuIdRef.current = menuResponse.data.id;
        
        const response = await publicApi.getItem(slug, itemId);
        setItem(response.data);
        viewStartTime.current = Date.now();
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Item not found');
      } finally {
        setLoading(false);
      }
    };

    fetchItem();

    // Track time on item when leaving
    return () => {
      const duration = Date.now() - viewStartTime.current;
      if (menuIdRef.current && duration > 1000) {
        analyticsApi.trackEvent({
          event_type: 'time_on_item',
          menu_id: menuIdRef.current,
          item_id: itemId,
          session_id: sessionId || undefined,
          visitor_id: visitorId || undefined,
          metadata: { duration_ms: duration },
        }).catch(() => {});
      }
    };
  }, [slug, itemId, sessionId, visitorId]);

  const handleModelLoadStart = () => {
    if (menuIdRef.current) {
      analyticsApi.trackEvent({
        event_type: 'model_load_start',
        menu_id: menuIdRef.current,
        item_id: itemId,
        session_id: sessionId || undefined,
        visitor_id: visitorId || undefined,
      }).catch(() => {});
    }
  };

  const handleModelLoadSuccess = (loadTimeMs: number) => {
    if (menuIdRef.current) {
      analyticsApi.trackEvent({
        event_type: 'model_load_success',
        menu_id: menuIdRef.current,
        item_id: itemId,
        session_id: sessionId || undefined,
        visitor_id: visitorId || undefined,
        metadata: { load_time_ms: loadTimeMs },
      }).catch(() => {});
    }
  };

  const handleModelLoadFail = (errorMsg: string) => {
    if (menuIdRef.current) {
      analyticsApi.trackEvent({
        event_type: 'model_load_fail',
        menu_id: menuIdRef.current,
        item_id: itemId,
        session_id: sessionId || undefined,
        visitor_id: visitorId || undefined,
        metadata: { error_msg: errorMsg },
      }).catch(() => {});
    }
  };

  const handleARClick = () => {
    if (menuIdRef.current) {
      analyticsApi.trackEvent({
        event_type: 'ar_click',
        menu_id: menuIdRef.current,
        item_id: itemId,
        session_id: sessionId || undefined,
        visitor_id: visitorId || undefined,
      }).catch(() => {});
    }
  };

  const handleLocationConsent = async (consent: boolean) => {
    setShowLocationConsent(false);
    
    if (consent && 'geolocation' in navigator) {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          if (menuIdRef.current) {
            analyticsApi.trackEvent({
              event_type: 'item_view',
              menu_id: menuIdRef.current,
              item_id: itemId,
              session_id: sessionId || undefined,
              visitor_id: visitorId || undefined,
              precise_lat: position.coords.latitude,
              precise_lng: position.coords.longitude,
              location_consent: true,
            }).catch(() => {});
          }
        },
        () => {}
      );
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-white">
        <div className="sticky top-0 z-40 bg-white border-b p-4">
          <Skeleton className="w-8 h-8 rounded-full" />
        </div>
        <Skeleton className="h-80 w-full" />
        <div className="p-4 space-y-4">
          <Skeleton className="h-8 w-3/4" />
          <Skeleton className="h-6 w-1/4" />
          <Skeleton className="h-20 w-full" />
        </div>
      </div>
    );
  }

  if (error || !item) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="text-center">
          <h1 className="text-2xl font-bold text-gray-800 mb-2">Item Not Found</h1>
          <p className="text-gray-600 mb-6">{error}</p>
          <Button onClick={() => router.back()} className="bg-gradient-teal">
            Go Back
          </Button>
        </div>
      </div>
    );
  }

  // Select appropriate model based on device
  const modelUrl = item.model_url_lod_low || item.model_url_lod_med || item.model_url;

  return (
    <div className="min-h-screen bg-white">
      {/* Header */}
      <header className="sticky top-0 z-40 bg-white/80 backdrop-blur border-b">
        <div className="container mx-auto px-4 py-3 flex items-center">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => router.back()}
            className="mr-2"
          >
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <h1 className="font-semibold truncate">{item.name}</h1>
        </div>
      </header>

      {/* 3D Model Viewer */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="relative aspect-square max-h-[50vh] bg-gradient-to-br from-gray-50 to-teal-50"
      >
        <ModelViewer
          modelUrl={modelUrl}
          posterUrl={item.poster_url}
          alt={item.name}
          className="w-full h-full"
          framing={item.model_framing}
          onLoadStart={handleModelLoadStart}
          onLoadSuccess={handleModelLoadSuccess}
          onLoadFail={handleModelLoadFail}
          onARClick={handleARClick}
        />
      </motion.div>

      {/* Item Details */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="p-4 space-y-4"
      >
        {/* Name and Price */}
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-2xl font-bold">{item.name}</h2>
            {item.is_featured && (
              <span className="inline-block bg-yellow-100 text-yellow-800 text-xs px-2 py-1 rounded-full mt-1">
                Featured
              </span>
            )}
          </div>
          <div className="text-right">
            <p className="text-2xl font-bold text-teal-600">
              {formatPrice(item.price_pkr)}
            </p>
          </div>
        </div>

        {/* Tags */}
        {item.tags.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {item.tags.map((tag) => (
              <span
                key={tag}
                className="inline-flex items-center gap-1 bg-gray-100 text-gray-700 text-sm px-3 py-1 rounded-full"
              >
                <Tag className="w-3 h-3" />
                {tag}
              </span>
            ))}
          </div>
        )}

        {/* Description */}
        {item.description && (
          <div className="bg-gray-50 rounded-xl p-4">
            <p className="text-gray-700">{item.description}</p>
          </div>
        )}

        {/* Specs */}
        {Object.keys(item.specs).length > 0 && (
          <div className="bg-gray-50 rounded-xl p-4">
            <h3 className="font-semibold flex items-center gap-2 mb-3">
              <Info className="w-4 h-4" />
              Details
            </h3>
            <dl className="grid grid-cols-2 gap-3">
              {Object.entries(item.specs).map(([key, value]) => (
                <div key={key}>
                  <dt className="text-sm text-gray-500 capitalize">
                    {key.replace(/_/g, ' ')}
                  </dt>
                  <dd className="font-medium">{String(value)}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}

        {/* Location Consent Button */}
        <div className="pt-4">
          <Button
            variant="outline"
            className="w-full"
            onClick={() => setShowLocationConsent(true)}
          >
            <MapPin className="w-4 h-4 mr-2" />
            Share my location for better recommendations
          </Button>
        </div>
      </motion.div>

      {/* Location Consent Modal */}
      {showLocationConsent && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-end sm:items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0, y: 50 }}
            animate={{ opacity: 1, y: 0 }}
            className="bg-white rounded-t-2xl sm:rounded-2xl p-6 w-full max-w-md"
          >
            <h3 className="text-lg font-bold mb-2">Allow Location Access?</h3>
            <p className="text-gray-600 mb-4">
              Sharing your location helps us provide better recommendations
              and personalized offers nearby.
            </p>
            <div className="flex gap-3">
              <Button
                variant="outline"
                className="flex-1"
                onClick={() => handleLocationConsent(false)}
              >
                No Thanks
              </Button>
              <Button
                className="flex-1 bg-gradient-teal"
                onClick={() => handleLocationConsent(true)}
              >
                Allow
              </Button>
            </div>
          </motion.div>
        </div>
      )}
    </div>
  );
}
