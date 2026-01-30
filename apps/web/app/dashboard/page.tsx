'use client';

import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  QrCode,
  Users,
  Eye,
  Smartphone,
  TrendingUp,
  ArrowRight,
} from 'lucide-react';
import Link from 'next/link';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { ownerApi } from '@/lib/api';
import { formatNumber } from '@/lib/utils';
import { Skeleton } from '@/components/skeleton';

export default function OwnerDashboardPage() {
  const { data: usage, isLoading: usageLoading } = useQuery({
    queryKey: ['owner-usage'],
    queryFn: () => ownerApi.getUsage().then((res) => res.data),
  });

  const { data: analytics, isLoading: analyticsLoading } = useQuery({
    queryKey: ['owner-analytics'],
    queryFn: () => ownerApi.getAnalytics(30).then((res) => res.data),
  });

  const { data: menus, isLoading: menusLoading } = useQuery({
    queryKey: ['owner-menus'],
    queryFn: () => ownerApi.getMenus().then((res) => res.data),
  });

  return (
    <div className="p-4 lg:p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-gray-500">Welcome back! Here's your overview.</p>
      </div>

      {/* Usage Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Menus</CardDescription>
            <CardTitle className="text-3xl">
              {usageLoading ? (
                <Skeleton className="h-9 w-20" />
              ) : (
                <>
                  {usage?.menus?.current || 0}
                  <span className="text-lg text-gray-400 font-normal">
                    /{usage?.menus?.limit || 0}
                  </span>
                </>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-teal rounded-full"
                style={{ width: `${usage?.menus?.percentage || 0}%` }}
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Items</CardDescription>
            <CardTitle className="text-3xl">
              {usageLoading ? (
                <Skeleton className="h-9 w-20" />
              ) : (
                <>
                  {usage?.items?.current || 0}
                  <span className="text-lg text-gray-400 font-normal">
                    /{usage?.items?.limit || 0}
                  </span>
                </>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-teal rounded-full"
                style={{ width: `${usage?.items?.percentage || 0}%` }}
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Storage</CardDescription>
            <CardTitle className="text-3xl">
              {usageLoading ? (
                <Skeleton className="h-9 w-20" />
              ) : (
                <>
                  {usage?.storage_mb?.current || 0}
                  <span className="text-lg text-gray-400 font-normal">
                    MB/{usage?.storage_mb?.limit || 0}MB
                  </span>
                </>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-teal rounded-full"
                style={{ width: `${usage?.storage_mb?.percentage || 0}%` }}
              />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Analytics Overview */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>Total Scans</CardDescription>
            <QrCode className="w-4 h-4 text-gray-400" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {analyticsLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                formatNumber(analytics?.summary?.total_scans || 0)
              )}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>Unique Visitors</CardDescription>
            <Users className="w-4 h-4 text-gray-400" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {analyticsLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                formatNumber(analytics?.summary?.unique_visitors || 0)
              )}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>Item Views</CardDescription>
            <Eye className="w-4 h-4 text-gray-400" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {analyticsLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                formatNumber(analytics?.summary?.total_item_views || 0)
              )}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription>AR Clicks</CardDescription>
            <Smartphone className="w-4 h-4 text-gray-400" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {analyticsLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                formatNumber(analytics?.summary?.total_ar_clicks || 0)
              )}
            </p>
            <p className="text-xs text-gray-500">
              {analytics?.summary?.ar_conversion_rate || 0}% conversion
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
        <Card>
          <CardHeader>
            <CardTitle>Your Menus</CardTitle>
            <CardDescription>
              {menusLoading
                ? 'Loading...'
                : `You have ${menus?.length || 0} menu(s)`}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {menusLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : menus?.length > 0 ? (
              <div className="space-y-2">
                {menus.slice(0, 3).map((menu: any) => (
                  <Link
                    key={menu.id}
                    href={`/dashboard/menus/${menu.id}`}
                    className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
                  >
                    <span className="font-medium">{menu.name}</span>
                    <ArrowRight className="w-4 h-4 text-gray-400" />
                  </Link>
                ))}
              </div>
            ) : (
              <p className="text-gray-500">No menus yet</p>
            )}
            <Link href="/dashboard/menus">
              <Button className="w-full mt-4 bg-gradient-teal hover:opacity-90">
                Manage Menus
              </Button>
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Plan: {usage?.plan_name || 'Loading...'}</CardTitle>
            <CardDescription>
              Your current subscription plan
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div className="flex justify-between text-sm">
                <span className="text-gray-500">Max model size</span>
                <span className="font-medium">
                  {usage?.model_size_limit_mb || 0}MB
                </span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-gray-500">Analytics retention</span>
                <span className="font-medium">
                  {usage?.analytics_retention_days || 0} days
                </span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-gray-500">Model quality</span>
                <span className="font-medium capitalize">
                  {usage?.model_quality_tier || 'standard'}
                </span>
              </div>
            </div>
            <Button variant="outline" className="w-full mt-4">
              Upgrade Plan
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
