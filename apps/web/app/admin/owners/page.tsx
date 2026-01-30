'use client';

import { useState, Suspense } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'next/navigation';
import Link from 'next/link';
import {
  Search,
  Filter,
  MoreVertical,
  CheckCircle,
  XCircle,
  Pause,
  Play,
  Loader2,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { useToast } from '@/components/ui/use-toast';
import { adminApi } from '@/lib/api';
import { cn } from '@/lib/utils';
import { Skeleton } from '@/components/skeleton';

const statusColors = {
  pending: 'bg-yellow-100 text-yellow-800',
  approved: 'bg-green-100 text-green-800',
  rejected: 'bg-red-100 text-red-800',
  suspended: 'bg-gray-100 text-gray-800',
};

const statusFilters = [
  { value: '', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'suspended', label: 'Suspended' },
];

function OwnersContent() {
  const searchParams = useSearchParams();
  const initialStatus = searchParams.get('status') || '';
  const [statusFilter, setStatusFilter] = useState(initialStatus);
  const [searchTerm, setSearchTerm] = useState('');
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const { data: owners, isLoading } = useQuery({
    queryKey: ['admin-owners', statusFilter],
    queryFn: () =>
      adminApi.getOwners({ status: statusFilter || undefined }).then((res) => res.data),
  });

  const suspendMutation = useMutation({
    mutationFn: (ownerId: string) => adminApi.suspendOwner(ownerId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-owners'] });
      toast({ title: 'Owner suspended successfully' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to suspend owner',
        description: error.response?.data?.detail,
        variant: 'destructive',
      });
    },
  });

  const reactivateMutation = useMutation({
    mutationFn: (ownerId: string) => adminApi.reactivateOwner(ownerId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-owners'] });
      toast({ title: 'Owner reactivated successfully' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to reactivate owner',
        description: error.response?.data?.detail,
        variant: 'destructive',
      });
    },
  });

  const filteredOwners = owners?.filter((owner: any) =>
    owner.business_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    owner.email.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="p-4 lg:p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold">Owners</h1>
        <p className="text-gray-500">Manage business owners</p>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <Input
            placeholder="Search by name or email..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="pl-10"
          />
        </div>
        <div className="flex gap-2 overflow-x-auto pb-2 sm:pb-0">
          {statusFilters.map((filter) => (
            <Button
              key={filter.value}
              variant={statusFilter === filter.value ? 'default' : 'outline'}
              size="sm"
              onClick={() => setStatusFilter(filter.value)}
              className={cn(
                'whitespace-nowrap',
                statusFilter === filter.value && 'bg-gradient-teal'
              )}
            >
              {filter.label}
            </Button>
          ))}
        </div>
      </div>

      {/* Owners Table */}
      <Card>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b">
                <tr>
                  <th className="text-left p-4 font-medium">Business</th>
                  <th className="text-left p-4 font-medium">Contact</th>
                  <th className="text-left p-4 font-medium">Status</th>
                  <th className="text-left p-4 font-medium">Usage</th>
                  <th className="text-left p-4 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {isLoading ? (
                  [...Array(5)].map((_, i) => (
                    <tr key={i}>
                      <td className="p-4">
                        <Skeleton className="h-10 w-40" />
                      </td>
                      <td className="p-4">
                        <Skeleton className="h-10 w-32" />
                      </td>
                      <td className="p-4">
                        <Skeleton className="h-6 w-20" />
                      </td>
                      <td className="p-4">
                        <Skeleton className="h-6 w-24" />
                      </td>
                      <td className="p-4">
                        <Skeleton className="h-8 w-8" />
                      </td>
                    </tr>
                  ))
                ) : filteredOwners?.length > 0 ? (
                  filteredOwners.map((owner: any) => (
                    <tr key={owner.id} className="hover:bg-gray-50">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-full bg-teal-100 flex items-center justify-center">
                            <span className="font-semibold text-teal-700">
                              {owner.business_name.charAt(0)}
                            </span>
                          </div>
                          <div>
                            <p className="font-medium">{owner.business_name}</p>
                            <p className="text-sm text-gray-500">
                              {owner.category || 'Restaurant'}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="p-4">
                        <p className="text-sm">{owner.email}</p>
                        <p className="text-sm text-gray-500">{owner.phone}</p>
                      </td>
                      <td className="p-4">
                        <span
                          className={cn(
                            'px-2 py-1 rounded-full text-xs font-medium capitalize',
                            statusColors[owner.status as keyof typeof statusColors]
                          )}
                        >
                          {owner.status}
                        </span>
                      </td>
                      <td className="p-4">
                        <p className="text-sm">
                          {owner.current_menus} menus, {owner.current_items} items
                        </p>
                        <p className="text-sm text-gray-500">
                          {owner.current_storage_mb}MB used
                        </p>
                      </td>
                      <td className="p-4">
                        <div className="flex gap-1">
                          <Link href={`/admin/owners/${owner.id}`}>
                            <Button variant="ghost" size="sm">
                              View
                            </Button>
                          </Link>
                          {owner.status === 'approved' && (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => suspendMutation.mutate(owner.id)}
                            >
                              <Pause className="w-4 h-4 text-red-500" />
                            </Button>
                          )}
                          {owner.status === 'suspended' && (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => reactivateMutation.mutate(owner.id)}
                            >
                              <Play className="w-4 h-4 text-green-500" />
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={5} className="p-8 text-center text-gray-500">
                      No owners found
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export default function AdminOwnersPage() {
  return (
    <Suspense fallback={
      <div className="p-4 lg:p-8 flex items-center justify-center min-h-[50vh]">
        <Loader2 className="w-8 h-8 animate-spin text-teal-500" />
      </div>
    }>
      <OwnersContent />
    </Suspense>
  );
}
