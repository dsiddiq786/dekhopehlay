'use client';

import { useEffect, useState, useMemo } from 'react';
import { useParams, useSearchParams } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { motion, AnimatePresence } from 'framer-motion';
import { QrCode, Star, ArrowRight, Grid3X3, Box } from 'lucide-react';
import { publicApi, analyticsApi } from '@/lib/api';
import { useAnalyticsStore } from '@/lib/store';
import { formatPrice, cn } from '@/lib/utils';
import { ScanReticle } from '@/components/scan-reticle';
import { MenuPageSkeleton } from '@/components/skeleton';
import { Button } from '@/components/ui/button';

interface MenuItem {
  id: string;
  name: string;
  description: string;
  price_pkr: number;
  category?: string;
  tags: string[];
  poster_url: string;
  model_url: string;
  is_featured: boolean;
  sort_order: number;
}

interface MenuData {
  id: string;
  name: string;
  description: string;
  slug: string;
  owner_name: string;
  owner_logo: string | null;
  items: MenuItem[];
  qr_instance_id?: string | null;
  qr_instance_label?: string | null;
}

export default function PublicMenuPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const slug = params.slug as string;
  const qrToken = searchParams.get('q'); // QR instance token for tracking
  
  const [menu, setMenu] = useState<MenuData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const { sessionId, visitorId, initSession } = useAnalyticsStore();

  useEffect(() => {
    initSession();
  }, [initSession]);

  // Extract unique categories from items
  const categories = useMemo(() => {
    if (!menu?.items) return [];
    const cats = new Set<string>();
    menu.items.forEach(item => {
      if (item.category) cats.add(item.category);
    });
    return Array.from(cats).sort();
  }, [menu?.items]);

  useEffect(() => {
    const fetchMenu = async () => {
      try {
        // Pass QR token to API for tracking
        const url = qrToken 
          ? `${slug}?q=${encodeURIComponent(qrToken)}`
          : slug;
        const response = await publicApi.getMenu(url);
        setMenu(response.data);
        
        // Track qr_scan event with qr_instance_id
        if (response.data?.id) {
          analyticsApi.trackEvent({
            event_type: 'qr_scan',
            menu_id: response.data.id,
            qr_instance_id: response.data.qr_instance_id || undefined,
            session_id: sessionId || undefined,
            visitor_id: visitorId || undefined,
            screen_width: window.screen.width,
            screen_height: window.screen.height,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
            language: navigator.language,
            metadata: {
              qr_instance_label: response.data.qr_instance_label || null,
            },
          }).catch(() => {});
        }
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Menu not found');
      } finally {
        setLoading(false);
      }
    };

    fetchMenu();
  }, [slug, qrToken, sessionId, visitorId]);

  const trackItemView = (itemId: string) => {
    if (menu?.id) {
      analyticsApi.trackEvent({
        event_type: 'item_view',
        menu_id: menu.id,
        item_id: itemId,
        qr_instance_id: menu.qr_instance_id || undefined,
        session_id: sessionId || undefined,
        visitor_id: visitorId || undefined,
      }).catch(() => {});
    }
  };

  // Filter items by selected category
  const filteredItems = useMemo(() => {
    if (!menu?.items) return [];
    if (!selectedCategory) return menu.items;
    return menu.items.filter(item => item.category === selectedCategory);
  }, [menu?.items, selectedCategory]);

  if (loading) {
    return (
      <>
        <ScanReticle />
        <MenuPageSkeleton />
      </>
    );
  }

  if (error || !menu) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="text-center">
          <QrCode className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <h1 className="text-2xl font-bold text-gray-800 mb-2">Menu Not Found</h1>
          <p className="text-gray-600 mb-6">{error || 'This menu does not exist.'}</p>
          <Link href="/">
            <Button className="bg-gradient-teal hover:opacity-90">
              Go Home
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const featuredItems = filteredItems.filter((item) => item.is_featured);
  const regularItems = filteredItems.filter((item) => !item.is_featured);

  return (
    <>
      <ScanReticle duration={1000} />
      
      <div className="min-h-screen bg-gradient-to-b from-white via-white to-teal-50/30">
        {/* Premium Header */}
        <header className="bg-white/80 backdrop-blur-lg border-b border-gray-100 sticky top-0 z-40">
          <div className="container mx-auto px-4 py-4">
            <div className="flex items-center gap-4">
              {menu.owner_logo ? (
                <Image
                  src={menu.owner_logo}
                  alt={menu.owner_name}
                  width={52}
                  height={52}
                  className="rounded-xl object-cover shadow-sm"
                />
              ) : (
                <div className="w-13 h-13 rounded-xl bg-gradient-to-br from-teal-400 to-cyan-500 flex items-center justify-center shadow-sm">
                  <span className="text-white font-bold text-xl">
                    {menu.owner_name.charAt(0)}
                  </span>
                </div>
              )}
              <div className="flex-1">
                <h1 className="font-bold text-lg text-gray-900">{menu.owner_name}</h1>
                <p className="text-sm text-gray-500 flex items-center gap-1">
                  <Box className="w-3 h-3" />
                  {menu.name}
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* Category Filter Pills */}
        {categories.length > 0 && (
          <div className="sticky top-[72px] z-30 bg-white/80 backdrop-blur-lg border-b border-gray-100">
            <div className="container mx-auto px-4 py-3">
              <div className="flex gap-2 overflow-x-auto scrollbar-hide -mx-4 px-4">
                <button
                  onClick={() => setSelectedCategory(null)}
                  className={cn(
                    "flex-shrink-0 px-4 py-2 rounded-full text-sm font-medium transition-all",
                    !selectedCategory
                      ? "bg-gradient-to-r from-teal-500 to-cyan-500 text-white shadow-md"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  )}
                >
                  All Items
                </button>
                {categories.map((cat) => (
                  <button
                    key={cat}
                    onClick={() => setSelectedCategory(cat)}
                    className={cn(
                      "flex-shrink-0 px-4 py-2 rounded-full text-sm font-medium transition-all whitespace-nowrap",
                      selectedCategory === cat
                        ? "bg-gradient-to-r from-teal-500 to-cyan-500 text-white shadow-md"
                        : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                    )}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Menu Description */}
        {menu.description && !selectedCategory && (
          <div className="container mx-auto px-4 py-4">
            <p className="text-gray-600 text-sm">{menu.description}</p>
          </div>
        )}

        {/* Featured Items Carousel */}
        {featuredItems.length > 0 && !selectedCategory && (
          <section className="py-6">
            <div className="container mx-auto px-4 mb-4">
              <h2 className="text-lg font-semibold flex items-center gap-2 text-gray-900">
                <Star className="w-5 h-5 text-amber-500 fill-amber-500" />
                Featured
              </h2>
            </div>
            <div className="flex gap-4 overflow-x-auto pb-4 scrollbar-hide px-4">
              {featuredItems.map((item, idx) => (
                <Link
                  key={item.id}
                  href={`/m/${slug}/${item.id}`}
                  onClick={() => trackItemView(item.id)}
                >
                  <motion.div
                    initial={{ opacity: 0, x: 20 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: idx * 0.1 }}
                    className="flex-shrink-0 w-72 bg-white rounded-2xl shadow-sm overflow-hidden hover:shadow-lg transition-all hover:-translate-y-1 border border-gray-100"
                  >
                    <div className="relative h-44">
                      <Image
                        src={item.poster_url}
                        alt={item.name}
                        fill
                        className="object-cover"
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-black/40 to-transparent" />
                      <div className="absolute top-3 right-3 bg-gradient-to-r from-amber-400 to-orange-400 text-white text-xs px-3 py-1 rounded-full font-medium shadow-md">
                        ★ Featured
                      </div>
                      <div className="absolute bottom-3 left-3 right-3">
                        <h3 className="font-semibold text-white text-lg drop-shadow-md">{item.name}</h3>
                      </div>
                    </div>
                    <div className="p-4 flex items-center justify-between">
                      <span className="text-xl font-bold bg-gradient-to-r from-teal-600 to-cyan-600 bg-clip-text text-transparent">
                        {formatPrice(item.price_pkr)}
                      </span>
                      <span className="text-sm text-teal-600 flex items-center gap-1 font-medium">
                        <Box className="w-4 h-4" />
                        View in AR
                      </span>
                    </div>
                  </motion.div>
                </Link>
              ))}
            </div>
          </section>
        )}

        {/* Items Grid */}
        <section className="container mx-auto px-4 py-6 pb-8">
          {selectedCategory ? (
            <h2 className="text-lg font-semibold mb-4 text-gray-900">{selectedCategory}</h2>
          ) : regularItems.length > 0 ? (
            <h2 className="text-lg font-semibold mb-4 text-gray-900 flex items-center gap-2">
              <Grid3X3 className="w-5 h-5 text-gray-400" />
              All Items
            </h2>
          ) : null}
          
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <AnimatePresence mode="popLayout">
              {(selectedCategory ? filteredItems : regularItems).map((item, index) => (
                <motion.div
                  key={item.id}
                  layout
                  initial={{ opacity: 0, scale: 0.95 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.95 }}
                  transition={{ delay: index * 0.03 }}
                >
                  <Link
                    href={`/m/${slug}/${item.id}`}
                    onClick={() => trackItemView(item.id)}
                    className="block bg-white rounded-2xl shadow-sm overflow-hidden hover:shadow-lg transition-all hover:-translate-y-1 border border-gray-100"
                  >
                    <div className="relative h-48">
                      <Image
                        src={item.poster_url}
                        alt={item.name}
                        fill
                        className="object-cover"
                        loading="lazy"
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-black/30 via-transparent to-transparent" />
                      {item.tags.length > 0 && (
                        <div className="absolute bottom-3 left-3 flex gap-1.5">
                          {item.tags.slice(0, 2).map((tag) => (
                            <span
                              key={tag}
                              className="bg-white/95 backdrop-blur text-xs px-2.5 py-1 rounded-full font-medium text-gray-700 shadow-sm"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                      {item.is_featured && (
                        <div className="absolute top-3 right-3 bg-gradient-to-r from-amber-400 to-orange-400 text-white text-xs px-2 py-1 rounded-full">
                          ★
                        </div>
                      )}
                    </div>
                    <div className="p-4">
                      <div className="flex items-start justify-between mb-1">
                        <h3 className="font-semibold text-gray-900">{item.name}</h3>
                        {item.category && (
                          <span className="text-xs text-gray-400 bg-gray-50 px-2 py-0.5 rounded">
                            {item.category}
                          </span>
                        )}
                      </div>
                      {item.description && (
                        <p className="text-sm text-gray-500 line-clamp-2 mb-3">
                          {item.description}
                        </p>
                      )}
                      <div className="flex items-center justify-between">
                        <span className="text-lg font-bold bg-gradient-to-r from-teal-600 to-cyan-600 bg-clip-text text-transparent">
                          {formatPrice(item.price_pkr)}
                        </span>
                        <span className="text-sm text-teal-600 flex items-center gap-1 font-medium">
                          <Box className="w-4 h-4" />
                          View in AR
                        </span>
                      </div>
                    </div>
                  </Link>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
          
          {/* Empty state */}
          {filteredItems.length === 0 && (
            <div className="text-center py-12">
              <Grid3X3 className="w-12 h-12 text-gray-300 mx-auto mb-3" />
              <p className="text-gray-500">No items in this category</p>
            </div>
          )}
        </section>

        {/* Premium Footer */}
        <footer className="bg-white border-t border-gray-100 py-8">
          <div className="container mx-auto px-4 text-center">
            <div className="inline-flex items-center gap-2 text-gray-400 text-sm">
              <Box className="w-4 h-4" />
              <span>AR Menu QR</span>
            </div>
            <p className="text-xs text-gray-300 mt-2">
              View items in augmented reality
            </p>
          </div>
        </footer>
      </div>
    </>
  );
}
