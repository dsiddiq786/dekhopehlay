'use client';

import { useQuery } from '@tanstack/react-query';
import {
  BarChart3,
  Eye,
  Users,
  Smartphone,
  Globe,
  TrendingUp,
} from 'lucide-react';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { adminApi } from '@/lib/api';
import { formatNumber } from '@/lib/utils';
import { Skeleton } from '@/components/skeleton';

export default function AdminAnalyticsPage() {
  const { data: stats, isLoading } = useQuery({
    queryKey: ['admin-dashboard'],
    queryFn: () => adminApi.getDashboardStats().then((res) => res.data),
  });

  const analytics = stats?.analytics || {};

  return (
    <div className="p-4 lg:p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <BarChart3 className="w-6 h-6" />
          Platform Analytics
        </h1>
        <p className="text-gray-500">Global analytics for the last 30 days</p>
      </div>

      {/* Overview Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>Total Events</CardDescription>
            <Eye className="w-4 h-4 text-teal-500" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {isLoading ? (
                <Skeleton className="h-8 w-20" />
              ) : (
                formatNumber(analytics.total_events || 0)
              )}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>Unique Visitors</CardDescription>
            <Users className="w-4 h-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {isLoading ? (
                <Skeleton className="h-8 w-20" />
              ) : (
                formatNumber(analytics.unique_visitors || 0)
              )}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>QR Scans</CardDescription>
            <Smartphone className="w-4 h-4 text-purple-500" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {isLoading ? (
                <Skeleton className="h-8 w-20" />
              ) : (
                formatNumber(analytics.qr_scans || 0)
              )}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>AR Views</CardDescription>
            <Globe className="w-4 h-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {isLoading ? (
                <Skeleton className="h-8 w-20" />
              ) : (
                formatNumber(analytics.ar_clicks || 0)
              )}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Event Types Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle>Event Types</CardTitle>
            <CardDescription>Breakdown of all tracked events</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-4">
                {[1, 2, 3, 4, 5].map((i) => (
                  <div key={i} className="flex justify-between">
                    <Skeleton className="h-4 w-32" />
                    <Skeleton className="h-4 w-16" />
                  </div>
                ))}
              </div>
            ) : analytics.event_counts ? (
              <div className="space-y-3">
                {Object.entries(analytics.event_counts as Record<string, number>).map(
                  ([event, count]) => (
                    <div key={event} className="flex justify-between items-center">
                      <span className="text-sm capitalize">
                        {event.replace(/_/g, ' ')}
                      </span>
                      <span className="font-medium">{formatNumber(count)}</span>
                    </div>
                  )
                )}
              </div>
            ) : (
              <p className="text-gray-500 text-center py-8">No event data available</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Device Breakdown</CardTitle>
            <CardDescription>Visitors by device type</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-4">
                {[1, 2, 3].map((i) => (
                  <div key={i}>
                    <div className="flex justify-between mb-1">
                      <Skeleton className="h-4 w-24" />
                      <Skeleton className="h-4 w-12" />
                    </div>
                    <Skeleton className="h-2 w-full rounded-full" />
                  </div>
                ))}
              </div>
            ) : analytics.device_breakdown ? (
              <div className="space-y-4">
                {Object.entries(analytics.device_breakdown as Record<string, number>).map(
                  ([device, count]) => {
                    const total = Object.values(
                      analytics.device_breakdown as Record<string, number>
                    ).reduce((a, b) => a + b, 0);
                    const percentage = total > 0 ? ((count / total) * 100).toFixed(1) : 0;
                    return (
                      <div key={device}>
                        <div className="flex justify-between text-sm mb-1">
                          <span className="capitalize">{device || 'Unknown'}</span>
                          <span>{percentage}%</span>
                        </div>
                        <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-teal-400 to-teal-500 rounded-full transition-all"
                            style={{ width: `${percentage}%` }}
                          />
                        </div>
                      </div>
                    );
                  }
                )}
              </div>
            ) : (
              <p className="text-gray-500 text-center py-8">No device data available</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Platform Stats */}
      <Card>
        <CardHeader>
          <CardTitle>Platform Overview</CardTitle>
          <CardDescription>Key metrics from the admin dashboard</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
            <div className="text-center">
              <p className="text-3xl font-bold text-teal-600">
                {isLoading ? <Skeleton className="h-9 w-16 mx-auto" /> : stats?.owners?.total || 0}
              </p>
              <p className="text-sm text-gray-500">Total Owners</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold text-blue-600">
                {isLoading ? <Skeleton className="h-9 w-16 mx-auto" /> : stats?.content?.total_menus || 0}
              </p>
              <p className="text-sm text-gray-500">Total Menus</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold text-purple-600">
                {isLoading ? <Skeleton className="h-9 w-16 mx-auto" /> : stats?.content?.total_items || 0}
              </p>
              <p className="text-sm text-gray-500">Total Items</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold text-green-600">
                {isLoading ? <Skeleton className="h-9 w-16 mx-auto" /> : stats?.plans?.total || 0}
              </p>
              <p className="text-sm text-gray-500">Active Plans</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
