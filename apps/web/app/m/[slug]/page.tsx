'use client';

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { motion, AnimatePresence } from 'framer-motion';
import { QrCode, MapPin, Star, ArrowRight } from 'lucide-react';
import { publicApi, analyticsApi } from '@/lib/api';
import { useAnalyticsStore } from '@/lib/store';
import { formatPrice } from '@/lib/utils';
import { ScanReticle } from '@/components/scan-reticle';
import { MenuPageSkeleton, MenuItemSkeleton } from '@/components/skeleton';
import { Button } from '@/components/ui/button';

interface MenuItem {
  id: string;
  name: string;
  description: string;
  price_pkr: number;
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
}

export default function PublicMenuPage() {
  const params = useParams();
  const slug = params.slug as string;
  const [menu, setMenu] = useState<MenuData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { sessionId, visitorId, initSession } = useAnalyticsStore();

  useEffect(() => {
    initSession();
  }, [initSession]);

  useEffect(() => {
    const fetchMenu = async () => {
      try {
        const response = await publicApi.getMenu(slug);
        setMenu(response.data);
        
        // Track qr_scan event
        if (response.data?.id) {
          analyticsApi.trackEvent({
            event_type: 'qr_scan',
            menu_id: response.data.id,
            session_id: sessionId || undefined,
            visitor_id: visitorId || undefined,
            screen_width: window.screen.width,
            screen_height: window.screen.height,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
            language: navigator.language,
          }).catch(() => {});
        }
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Menu not found');
      } finally {
        setLoading(false);
      }
    };

    fetchMenu();
  }, [slug, sessionId, visitorId]);

  const trackItemView = (itemId: string) => {
    if (menu?.id) {
      analyticsApi.trackEvent({
        event_type: 'item_view',
        menu_id: menu.id,
        item_id: itemId,
        session_id: sessionId || undefined,
        visitor_id: visitorId || undefined,
      }).catch(() => {});
    }
  };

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

  const featuredItems = menu.items.filter((item) => item.is_featured);
  const regularItems = menu.items.filter((item) => !item.is_featured);

  return (
    <>
      <ScanReticle />
      
      <div className="min-h-screen bg-gradient-to-b from-white to-teal-50">
        {/* Header */}
        <header className="bg-white border-b sticky top-0 z-40">
          <div className="container mx-auto px-4 py-4">
            <div className="flex items-center gap-4">
              {menu.owner_logo ? (
                <Image
                  src={menu.owner_logo}
                  alt={menu.owner_name}
                  width={48}
                  height={48}
                  className="rounded-full object-cover"
                />
              ) : (
                <div className="w-12 h-12 rounded-full bg-gradient-teal flex items-center justify-center">
                  <span className="text-white font-bold text-lg">
                    {menu.owner_name.charAt(0)}
                  </span>
                </div>
              )}
              <div>
                <h1 className="font-bold text-lg">{menu.owner_name}</h1>
                <p className="text-sm text-gray-500">{menu.name}</p>
              </div>
            </div>
          </div>
        </header>

        {/* Menu Description */}
        {menu.description && (
          <div className="container mx-auto px-4 py-4">
            <p className="text-gray-600">{menu.description}</p>
          </div>
        )}

        {/* Featured Items */}
        {featuredItems.length > 0 && (
          <section className="container mx-auto px-4 py-4">
            <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
              <Star className="w-5 h-5 text-yellow-500" />
              Featured
            </h2>
            <div className="flex gap-4 overflow-x-auto pb-4 -mx-4 px-4 scrollbar-hide">
              {featuredItems.map((item) => (
                <Link
                  key={item.id}
                  href={`/m/${slug}/${item.id}`}
                  onClick={() => trackItemView(item.id)}
                >
                  <motion.div
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="flex-shrink-0 w-64 bg-white rounded-xl shadow-sm overflow-hidden hover:shadow-md transition-shadow"
                  >
                    <div className="relative h-40">
                      <Image
                        src={item.poster_url}
                        alt={item.name}
                        fill
                        className="object-cover"
                      />
                      <div className="absolute top-2 right-2 bg-yellow-500 text-white text-xs px-2 py-1 rounded-full">
                        Featured
                      </div>
                    </div>
                    <div className="p-3">
                      <h3 className="font-semibold truncate">{item.name}</h3>
                      <p className="text-teal-600 font-bold">
                        {formatPrice(item.price_pkr)}
                      </p>
                    </div>
                  </motion.div>
                </Link>
              ))}
            </div>
          </section>
        )}

        {/* All Items Grid */}
        <section className="container mx-auto px-4 py-4 pb-8">
          <h2 className="text-lg font-semibold mb-4">Menu Items</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <AnimatePresence>
              {regularItems.map((item, index) => (
                <motion.div
                  key={item.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  <Link
                    href={`/m/${slug}/${item.id}`}
                    onClick={() => trackItemView(item.id)}
                    className="block bg-white rounded-xl shadow-sm overflow-hidden hover:shadow-md transition-all hover:-translate-y-1"
                  >
                    <div className="relative h-48">
                      <Image
                        src={item.poster_url}
                        alt={item.name}
                        fill
                        className="object-cover"
                      />
                      {item.tags.length > 0 && (
                        <div className="absolute bottom-2 left-2 flex gap-1">
                          {item.tags.slice(0, 2).map((tag) => (
                            <span
                              key={tag}
                              className="bg-white/90 text-xs px-2 py-0.5 rounded-full"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <div className="p-4">
                      <h3 className="font-semibold mb-1">{item.name}</h3>
                      {item.description && (
                        <p className="text-sm text-gray-500 line-clamp-2 mb-2">
                          {item.description}
                        </p>
                      )}
                      <div className="flex items-center justify-between">
                        <span className="text-teal-600 font-bold text-lg">
                          {formatPrice(item.price_pkr)}
                        </span>
                        <span className="text-sm text-teal-600 flex items-center gap-1">
                          View in AR
                          <ArrowRight className="w-4 h-4" />
                        </span>
                      </div>
                    </div>
                  </Link>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        </section>

        {/* Footer */}
        <footer className="bg-white border-t py-6">
          <div className="container mx-auto px-4 text-center">
            <Link href="/" className="inline-flex items-center gap-2 text-gray-500 hover:text-teal-600">
              <QrCode className="w-4 h-4" />
              <span className="text-sm">Powered by AR Menu QR</span>
            </Link>
          </div>
        </footer>
      </div>
    </>
  );
}
