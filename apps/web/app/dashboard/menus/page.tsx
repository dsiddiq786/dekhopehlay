'use client';

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import Image from 'next/image';
import {
  Plus,
  MoreVertical,
  Edit,
  Trash2,
  QrCode,
  ExternalLink,
  RefreshCw,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useToast } from '@/components/ui/use-toast';
import { ownerApi } from '@/lib/api';
import { Skeleton } from '@/components/skeleton';

interface Menu {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  qr_code_url: string | null;
  qr_code_pdf_url: string | null;
  is_active: boolean;
  created_at: string;
}

export default function MenusPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newMenuName, setNewMenuName] = useState('');
  const [newMenuDescription, setNewMenuDescription] = useState('');

  const { data: menus, isLoading } = useQuery({
    queryKey: ['owner-menus'],
    queryFn: () => ownerApi.getMenus().then((res) => res.data),
  });

  const createMutation = useMutation({
    mutationFn: (data: { name: string; description?: string }) =>
      ownerApi.createMenu(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['owner-menus'] });
      queryClient.invalidateQueries({ queryKey: ['owner-usage'] });
      setShowCreateModal(false);
      setNewMenuName('');
      setNewMenuDescription('');
      toast({ title: 'Menu created successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to create menu',
        description: error.response?.data?.detail || 'Something went wrong',
        variant: 'destructive',
      });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (menuId: string) => ownerApi.deleteMenu(menuId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['owner-menus'] });
      queryClient.invalidateQueries({ queryKey: ['owner-usage'] });
      toast({ title: 'Menu deleted successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to delete menu',
        description: error.response?.data?.detail || 'Something went wrong',
        variant: 'destructive',
      });
    },
  });

  const handleCreateMenu = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newMenuName.trim()) return;
    createMutation.mutate({
      name: newMenuName.trim(),
      description: newMenuDescription.trim() || undefined,
    });
  };

  return (
    <div className="p-4 lg:p-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold">Menus</h1>
          <p className="text-gray-500">Create and manage your AR menus</p>
        </div>
        <Button
          onClick={() => setShowCreateModal(true)}
          className="bg-gradient-teal hover:opacity-90"
        >
          <Plus className="w-4 h-4 mr-2" />
          New Menu
        </Button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i}>
              <CardHeader>
                <Skeleton className="h-6 w-3/4" />
                <Skeleton className="h-4 w-1/2" />
              </CardHeader>
              <CardContent>
                <Skeleton className="h-32 w-32 mx-auto" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : menus?.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {menus.map((menu: Menu) => (
            <Card key={menu.id} className="overflow-hidden">
              <CardHeader>
                <div className="flex items-start justify-between">
                  <div>
                    <CardTitle className="text-lg">{menu.name}</CardTitle>
                    <CardDescription className="truncate">
                      /{menu.slug}
                    </CardDescription>
                  </div>
                  <div className="flex gap-1">
                    <Link href={`/dashboard/menus/${menu.id}`}>
                      <Button variant="ghost" size="icon">
                        <Edit className="w-4 h-4" />
                      </Button>
                    </Link>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => {
                        if (confirm('Are you sure you want to delete this menu?')) {
                          deleteMutation.mutate(menu.id);
                        }
                      }}
                    >
                      <Trash2 className="w-4 h-4 text-red-500" />
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {menu.qr_code_url ? (
                  <div className="relative w-40 h-40 mx-auto mb-4 bg-white rounded-lg shadow-sm">
                    <Image
                      src={menu.qr_code_url}
                      alt={`QR code for ${menu.name}`}
                      fill
                      className="object-contain p-2"
                    />
                  </div>
                ) : (
                  <div className="w-40 h-40 mx-auto mb-4 bg-gray-100 rounded-lg flex items-center justify-center">
                    <QrCode className="w-12 h-12 text-gray-300" />
                  </div>
                )}
                <div className="flex gap-2">
                  <a
                    href={`/m/${menu.slug}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex-1"
                  >
                    <Button variant="outline" size="sm" className="w-full">
                      <ExternalLink className="w-4 h-4 mr-2" />
                      Preview
                    </Button>
                  </a>
                  {menu.qr_code_pdf_url && (
                    <a
                      href={menu.qr_code_pdf_url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Button variant="outline" size="sm">
                        PDF
                      </Button>
                    </a>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="text-center py-12">
          <CardContent>
            <QrCode className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-semibold mb-2">No menus yet</h3>
            <p className="text-gray-500 mb-4">
              Create your first AR menu to get started
            </p>
            <Button
              onClick={() => setShowCreateModal(true)}
              className="bg-gradient-teal hover:opacity-90"
            >
              <Plus className="w-4 h-4 mr-2" />
              Create Menu
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Create Menu Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Create New Menu</CardTitle>
              <CardDescription>
                Add a new menu to your AR Menu collection
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateMenu} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Menu Name</Label>
                  <Input
                    id="name"
                    placeholder="Main Menu"
                    value={newMenuName}
                    onChange={(e) => setNewMenuName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="description">Description (optional)</Label>
                  <Input
                    id="description"
                    placeholder="Our signature dishes"
                    value={newMenuDescription}
                    onChange={(e) => setNewMenuDescription(e.target.value)}
                  />
                </div>
                <div className="flex gap-3">
                  <Button
                    type="button"
                    variant="outline"
                    className="flex-1"
                    onClick={() => setShowCreateModal(false)}
                  >
                    Cancel
                  </Button>
                  <Button
                    type="submit"
                    className="flex-1 bg-gradient-teal hover:opacity-90"
                    disabled={createMutation.isPending}
                  >
                    {createMutation.isPending ? 'Creating...' : 'Create Menu'}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
