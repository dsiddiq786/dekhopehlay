'use client';

import { useState, useCallback, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import Image from 'next/image';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft,
  Plus,
  Edit,
  Trash2,
  QrCode,
  ExternalLink,
  Download,
  Upload,
  Star,
  Eye,
  EyeOff,
  Package,
  ImageIcon,
  Box,
  Loader2,
  GripVertical,
  Tag,
  Search,
  Filter,
  MoreVertical,
  X,
  Sparkles,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { useToast } from '@/components/ui/use-toast';
import { ownerApi } from '@/lib/api';
import { formatPrice, cn } from '@/lib/utils';
import { Skeleton } from '@/components/skeleton';

interface Item {
  id: string;
  name: string;
  description: string | null;
  price_pkr: number;
  tags: string[];
  specs: Record<string, any>;
  poster_url: string;
  model_url: string | null;
  model_url_lod_med: string | null;
  model_url_lod_low: string | null;
  model_processing_status: string;
  model_generation_progress: number;
  model_generation_provider: string | null;
  model_generation_error: string | null;
  is_active: boolean;
  is_featured: boolean;
  sort_order: number;
}

interface Menu {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  qr_code_url: string | null;
  qr_code_pdf_url: string | null;
  is_active: boolean;
  items: Item[];
}

export default function MenuDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const menuId = params.menuId as string;

  const [showItemModal, setShowItemModal] = useState(false);
  const [editingItem, setEditingItem] = useState<Item | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedTag, setSelectedTag] = useState<string | null>(null);
  const [previewItem, setPreviewItem] = useState<Item | null>(null);

  // Form state
  const [itemForm, setItemForm] = useState({
    name: '',
    description: '',
    price_pkr: '',
    tags: '',
    poster_url: '',
    model_url: '',
    is_featured: false,
  });
  const [uploading, setUploading] = useState({ poster: false, model: false });

  const { data: menu, isLoading } = useQuery({
    queryKey: ['owner-menu', menuId],
    queryFn: () => ownerApi.getMenu(menuId).then((res) => res.data),
  });

  const createItemMutation = useMutation({
    mutationFn: (data: any) => ownerApi.createItem(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['owner-menu', menuId] });
      queryClient.invalidateQueries({ queryKey: ['owner-usage'] });
      resetForm();
      toast({ title: 'Item created successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to create item',
        description: error.response?.data?.detail || 'Something went wrong',
        variant: 'destructive',
      });
    },
  });

  const updateItemMutation = useMutation({
    mutationFn: ({ itemId, data }: { itemId: string; data: any }) =>
      ownerApi.updateItem(itemId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['owner-menu', menuId] });
      resetForm();
      toast({ title: 'Item updated successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to update item',
        description: error.response?.data?.detail || 'Something went wrong',
        variant: 'destructive',
      });
    },
  });

  const deleteItemMutation = useMutation({
    mutationFn: (itemId: string) => ownerApi.deleteItem(itemId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['owner-menu', menuId] });
      queryClient.invalidateQueries({ queryKey: ['owner-usage'] });
      toast({ title: 'Item deleted successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to delete item',
        description: error.response?.data?.detail || 'Something went wrong',
        variant: 'destructive',
      });
    },
  });

  const regenerate3DMutation = useMutation({
    mutationFn: (itemId: string) => ownerApi.regenerate3D(itemId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['owner-menu', menuId] });
      toast({ 
        title: '3D Generation Started!',
        description: 'Your 3D model is being generated from the image. This may take a few minutes.',
      });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to regenerate 3D',
        description: error.response?.data?.detail || 'Something went wrong',
        variant: 'destructive',
      });
    },
  });

  // Poll for 3D generation status
  const check3DStatusMutation = useMutation({
    mutationFn: (itemId: string) => ownerApi.check3DStatus(itemId),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['owner-menu', menuId] });
    },
  });

  const resetForm = () => {
    setShowItemModal(false);
    setEditingItem(null);
    setItemForm({
      name: '',
      description: '',
      price_pkr: '',
      tags: '',
      poster_url: '',
      model_url: '',
      is_featured: false,
    });
  };

  const openCreateModal = () => {
    resetForm();
    setShowItemModal(true);
  };

  const openEditModal = (item: Item) => {
    setEditingItem(item);
    setItemForm({
      name: item.name,
      description: item.description || '',
      price_pkr: item.price_pkr.toString(),
      tags: item.tags.join(', '),
      poster_url: item.poster_url,
      model_url: item.model_url || '',
      is_featured: item.is_featured,
    });
    setShowItemModal(true);
  };

  const handleFileUpload = async (
    file: File,
    type: 'poster' | 'model'
  ) => {
    try {
      setUploading((prev) => ({ ...prev, [type]: true }));

      // Use direct upload through API (avoids CORS issues with S3)
      const formData = new FormData();
      formData.append('file', file);
      formData.append('asset_type', type === 'poster' ? 'poster' : 'model_high');

      const { data } = await ownerApi.directUpload(formData);

      // Update form
      if (type === 'poster') {
        setItemForm((prev) => ({ ...prev, poster_url: data.url }));
      } else {
        setItemForm((prev) => ({ ...prev, model_url: data.url }));
      }

      toast({ title: `${type === 'poster' ? 'Image' : '3D Model'} uploaded!` });
    } catch (error: any) {
      toast({
        title: `Failed to upload ${type}`,
        description: error.response?.data?.detail || error.message || 'Something went wrong',
        variant: 'destructive',
      });
    } finally {
      setUploading((prev) => ({ ...prev, [type]: false }));
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!itemForm.poster_url) {
      toast({
        title: 'Missing image',
        description: 'Please upload an image of the food item. A 3D model will be generated automatically!',
        variant: 'destructive',
      });
      return;
    }

    const data: any = {
      menu_id: menuId,
      name: itemForm.name.trim(),
      description: itemForm.description.trim() || null,
      price_pkr: parseFloat(itemForm.price_pkr),
      tags: itemForm.tags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      poster_url: itemForm.poster_url,
      is_featured: itemForm.is_featured,
      auto_generate_3d: !itemForm.model_url, // Auto-generate if no manual model provided
    };
    
    // Only include model_url if manually provided
    if (itemForm.model_url) {
      data.model_url = itemForm.model_url;
    }

    if (editingItem) {
      updateItemMutation.mutate({ itemId: editingItem.id, data });
    } else {
      createItemMutation.mutate(data);
      toast({
        title: '3D Model Generation Started',
        description: 'Your item is being created and a 3D model will be generated automatically. This may take a few minutes.',
      });
    }
  };

  // Auto-poll for items that are generating 3D models
  useEffect(() => {
    if (!menu?.items) return;
    
    const processingItems = menu.items.filter(
      (item: Item) => item.model_processing_status === 'processing'
    );
    
    if (processingItems.length === 0) return;
    
    const interval = setInterval(() => {
      processingItems.forEach((item: Item) => {
        check3DStatusMutation.mutate(item.id);
      });
    }, 10000); // Poll every 10 seconds
    
    return () => clearInterval(interval);
  }, [menu?.items]);

  // Get all unique tags
  const allTags: string[] = menu?.items
    ? Array.from(new Set(menu.items.flatMap((item: Item) => item.tags))) as string[]
    : [];

  // Filter items
  const filteredItems = menu?.items?.filter((item: Item) => {
    const matchesSearch =
      !searchQuery ||
      item.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.description?.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesTag = !selectedTag || item.tags.includes(selectedTag);
    return matchesSearch && matchesTag;
  }) || [];

  if (isLoading) {
    return (
      <div className="p-4 lg:p-8">
        <div className="flex items-center gap-4 mb-8">
          <Skeleton className="w-10 h-10 rounded-full" />
          <div>
            <Skeleton className="h-8 w-48 mb-2" />
            <Skeleton className="h-4 w-32" />
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i}>
              <Skeleton className="h-48 rounded-t-lg" />
              <CardContent className="p-4">
                <Skeleton className="h-6 w-3/4 mb-2" />
                <Skeleton className="h-4 w-1/2" />
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  if (!menu) {
    return (
      <div className="p-4 lg:p-8 text-center">
        <h1 className="text-2xl font-bold text-gray-800 mb-2">Menu Not Found</h1>
        <Button onClick={() => router.push('/dashboard/menus')}>
          Back to Menus
        </Button>
      </div>
    );
  }

  return (
    <div className="p-4 lg:p-8">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 mb-8">
        <div className="flex items-center gap-4">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => router.push('/dashboard/menus')}
          >
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <div>
            <h1 className="text-2xl font-bold">{menu.name}</h1>
            <p className="text-gray-500">/{menu.slug}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <a href={`/m/${menu.slug}`} target="_blank" rel="noopener noreferrer">
            <Button variant="outline" size="sm">
              <ExternalLink className="w-4 h-4 mr-2" />
              Preview
            </Button>
          </a>
          {menu.qr_code_pdf_url && (
            <a href={menu.qr_code_pdf_url} target="_blank" rel="noopener noreferrer">
              <Button variant="outline" size="sm">
                <Download className="w-4 h-4 mr-2" />
                QR PDF
              </Button>
            </a>
          )}
          <Button onClick={openCreateModal} className="bg-gradient-teal hover:opacity-90">
            <Plus className="w-4 h-4 mr-2" />
            Add Item
          </Button>
        </div>
      </div>

      {/* QR Code Preview */}
      {menu.qr_code_url && (
        <Card className="mb-8 bg-gradient-to-r from-teal-50 to-mint-50">
          <CardContent className="p-6">
            <div className="flex flex-col md:flex-row items-center gap-6">
              <div className="relative w-32 h-32 bg-white rounded-xl shadow-sm p-2">
                <Image
                  src={menu.qr_code_url}
                  alt="Menu QR Code"
                  fill
                  className="object-contain"
                />
              </div>
              <div className="text-center md:text-left">
                <h3 className="font-semibold text-lg mb-1">Scan to View Menu</h3>
                <p className="text-gray-600 text-sm mb-3">
                  Customers can scan this QR code to view your AR menu
                </p>
                <code className="bg-white px-3 py-1.5 rounded-lg text-sm text-gray-600">
                  {typeof window !== 'undefined' ? window.location.origin : ''}/m/{menu.slug}
                </code>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Categories/Tags Filter */}
      {allTags.length > 0 && (
        <div className="mb-6">
          <div className="flex items-center gap-2 overflow-x-auto pb-2">
            <Button
              variant={selectedTag === null ? 'default' : 'outline'}
              size="sm"
              onClick={() => setSelectedTag(null)}
              className={selectedTag === null ? 'bg-teal-500' : ''}
            >
              All Items
            </Button>
            {allTags.map((tag) => (
              <Button
                key={tag}
                variant={selectedTag === tag ? 'default' : 'outline'}
                size="sm"
                onClick={() => setSelectedTag(tag === selectedTag ? null : tag)}
                className={selectedTag === tag ? 'bg-teal-500' : ''}
              >
                <Tag className="w-3 h-3 mr-1" />
                {tag}
              </Button>
            ))}
          </div>
        </div>
      )}

      {/* Search */}
      <div className="mb-6">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <Input
            placeholder="Search items..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10"
          />
        </div>
      </div>

      {/* Items Grid */}
      {filteredItems.length > 0 ? (
        <motion.div 
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
          initial="hidden"
          animate="show"
          variants={{
            hidden: { opacity: 0 },
            show: {
              opacity: 1,
              transition: { staggerChildren: 0.05 }
            }
          }}
        >
          {filteredItems.map((item: Item, index: number) => (
            <motion.div
              key={item.id}
              variants={{
                hidden: { opacity: 0, y: 20 },
                show: { opacity: 1, y: 0 }
              }}
              whileHover={{ y: -4, transition: { duration: 0.2 } }}
              whileTap={{ scale: 0.98 }}
            >
            <Card
              className={cn(
                'overflow-hidden transition-all hover:shadow-lg cursor-pointer group',
                !item.is_active && 'opacity-60'
              )}
              onClick={() => setPreviewItem(item)}
            >
              <div className="relative aspect-square bg-gray-100">
                {item.poster_url ? (
                  <Image
                    src={item.poster_url}
                    alt={item.name}
                    fill
                    className="object-cover"
                  />
                ) : (
                  <div className="w-full h-full flex items-center justify-center">
                    <ImageIcon className="w-12 h-12 text-gray-300" />
                  </div>
                )}
                
                {/* Overlay badges */}
                <div className="absolute top-2 left-2 flex flex-col gap-1">
                  {item.is_featured && (
                    <span className="bg-yellow-400 text-yellow-900 text-xs font-medium px-2 py-0.5 rounded-full flex items-center gap-1">
                      <Star className="w-3 h-3" /> Featured
                    </span>
                  )}
                  {!item.is_active && (
                    <span className="bg-gray-500 text-white text-xs px-2 py-0.5 rounded-full">
                      Hidden
                    </span>
                  )}
                </div>

                {/* 3D Status badge */}
                <div className="absolute bottom-2 right-2">
                  {item.model_processing_status === 'completed' && item.model_url ? (
                    <span className="bg-teal-500 text-white text-xs font-medium px-2 py-1 rounded-full flex items-center gap-1">
                      <Box className="w-3 h-3" /> 3D Ready
                    </span>
                  ) : item.model_processing_status === 'processing' ? (
                    <span className="bg-blue-500 text-white text-xs font-medium px-2 py-1 rounded-full flex items-center gap-1 animate-pulse">
                      <Loader2 className="w-3 h-3 animate-spin" /> 
                      Generating {item.model_generation_progress || 0}%
                    </span>
                  ) : item.model_processing_status === 'failed' ? (
                    <span className="bg-red-500 text-white text-xs font-medium px-2 py-1 rounded-full flex items-center gap-1">
                      <Box className="w-3 h-3" /> Failed
                    </span>
                  ) : (
                    <span className="bg-gray-500 text-white text-xs font-medium px-2 py-1 rounded-full flex items-center gap-1">
                      <Box className="w-3 h-3" /> Pending
                    </span>
                  )}
                </div>

                {/* Actions overlay */}
                <div className="absolute inset-0 bg-black/50 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-2">
                  {item.model_url ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={(e) => {
                        e.stopPropagation();
                        setPreviewItem(item);
                      }}
                    >
                      <Eye className="w-4 h-4 mr-1" /> View 3D
                    </Button>
                  ) : item.model_processing_status === 'processing' ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={(e) => {
                        e.stopPropagation();
                        check3DStatusMutation.mutate(item.id);
                      }}
                    >
                      <Loader2 className="w-4 h-4 mr-1 animate-spin" /> Check Status
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={(e) => {
                        e.stopPropagation();
                        regenerate3DMutation.mutate(item.id);
                      }}
                    >
                      <Box className="w-4 h-4 mr-1" /> Generate 3D
                    </Button>
                  )}
                </div>
              </div>
              
              <CardContent className="p-4">
                <div className="flex items-start justify-between mb-2">
                  <h3 className="font-semibold truncate flex-1">{item.name}</h3>
                  <div className="flex items-center gap-1 ml-2">
                    <Button
                      size="icon"
                      variant="ghost"
                      className="w-8 h-8"
                      onClick={(e) => {
                        e.stopPropagation();
                        openEditModal(item);
                      }}
                    >
                      <Edit className="w-4 h-4" />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="w-8 h-8 text-red-500 hover:text-red-700"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (confirm('Delete this item?')) {
                          deleteItemMutation.mutate(item.id);
                        }
                      }}
                    >
                      <Trash2 className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
                
                <p className="text-lg font-bold text-teal-600 mb-2">
                  {formatPrice(item.price_pkr)}
                </p>
                
                {item.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {item.tags.slice(0, 3).map((tag) => (
                      <span
                        key={tag}
                        className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full"
                      >
                        {tag}
                      </span>
                    ))}
                    {item.tags.length > 3 && (
                      <span className="text-xs text-gray-400">
                        +{item.tags.length - 3}
                      </span>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
            </motion.div>
          ))}
        </motion.div>
      ) : (
        <Card className="text-center py-16">
          <CardContent>
            <Package className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-semibold mb-2">
              {searchQuery || selectedTag ? 'No items found' : 'No items yet'}
            </h3>
            <p className="text-gray-500 mb-4">
              {searchQuery || selectedTag
                ? 'Try adjusting your search or filter'
                : 'Add your first menu item with a 3D model'}
            </p>
            {!searchQuery && !selectedTag && (
              <Button onClick={openCreateModal} className="bg-gradient-teal hover:opacity-90">
                <Plus className="w-4 h-4 mr-2" />
                Add First Item
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      {/* Create/Edit Item Modal */}
      <AnimatePresence>
      {showItemModal && (
        <motion.div 
          className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4 overflow-y-auto"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 20 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
          >
          <Card className="w-full max-w-2xl my-8">
            <CardHeader>
              <CardTitle>
                {editingItem ? 'Edit Item' : 'Add New Item'}
              </CardTitle>
              <CardDescription>
                {editingItem
                  ? 'Update the item details and media'
                  : 'Add a new item with poster image and 3D model'}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-6">
                {/* Basic Info */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="name">Item Name *</Label>
                    <Input
                      id="name"
                      placeholder="Chicken Biryani"
                      value={itemForm.name}
                      onChange={(e) =>
                        setItemForm((prev) => ({ ...prev, name: e.target.value }))
                      }
                      required
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="price">Price (PKR) *</Label>
                    <Input
                      id="price"
                      type="number"
                      step="0.01"
                      placeholder="450"
                      value={itemForm.price_pkr}
                      onChange={(e) =>
                        setItemForm((prev) => ({ ...prev, price_pkr: e.target.value }))
                      }
                      required
                    />
                  </div>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="description">Description</Label>
                  <Input
                    id="description"
                    placeholder="Aromatic basmati rice with tender chicken..."
                    value={itemForm.description}
                    onChange={(e) =>
                      setItemForm((prev) => ({ ...prev, description: e.target.value }))
                    }
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="tags">Categories/Tags (comma-separated)</Label>
                  <Input
                    id="tags"
                    placeholder="Main Course, Spicy, Chicken"
                    value={itemForm.tags}
                    onChange={(e) =>
                      setItemForm((prev) => ({ ...prev, tags: e.target.value }))
                    }
                  />
                  <p className="text-xs text-gray-500">
                    Use tags to organize items into categories
                  </p>
                </div>

                {/* Media Uploads */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {/* Poster Upload */}
                  <div className="space-y-2">
                    <Label>Poster Image *</Label>
                    <div
                      className={cn(
                        'border-2 border-dashed rounded-xl p-4 text-center transition-colors',
                        itemForm.poster_url
                          ? 'border-teal-300 bg-teal-50'
                          : 'border-gray-300 hover:border-gray-400'
                      )}
                    >
                      {itemForm.poster_url ? (
                        <div className="relative aspect-square w-32 mx-auto">
                          <Image
                            src={itemForm.poster_url}
                            alt="Poster preview"
                            fill
                            className="object-cover rounded-lg"
                          />
                        </div>
                      ) : (
                        <div className="py-4">
                          <ImageIcon className="w-10 h-10 text-gray-400 mx-auto mb-2" />
                          <p className="text-sm text-gray-600 mb-2">
                            Upload poster image
                          </p>
                        </div>
                      )}
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        id="poster-upload"
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (file) handleFileUpload(file, 'poster');
                        }}
                      />
                      <label htmlFor="poster-upload">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          className="mt-2"
                          disabled={uploading.poster}
                          asChild
                        >
                          <span>
                            {uploading.poster ? (
                              <>
                                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                                Uploading...
                              </>
                            ) : (
                              <>
                                <Upload className="w-4 h-4 mr-2" />
                                {itemForm.poster_url ? 'Change' : 'Upload'}
                              </>
                            )}
                          </span>
                        </Button>
                      </label>
                    </div>
                  </div>

                  {/* 3D Model - Auto Generated */}
                  <div className="space-y-2">
                    <Label>3D Model</Label>
                    <div
                      className={cn(
                        'border-2 border-dashed rounded-xl p-4 text-center transition-colors',
                        itemForm.model_url
                          ? 'border-teal-300 bg-teal-50'
                          : 'border-blue-200 bg-blue-50'
                      )}
                    >
                      {itemForm.model_url ? (
                        <div className="py-4">
                          <Box className="w-10 h-10 text-teal-500 mx-auto mb-2" />
                          <p className="text-sm text-teal-600 font-medium">
                            3D Model Ready
                          </p>
                          <p className="text-xs text-gray-500 truncate max-w-[200px] mx-auto">
                            {itemForm.model_url.split('/').pop()}
                          </p>
                        </div>
                      ) : (
                        <div className="py-4">
                          <div className="w-12 h-12 bg-gradient-to-br from-blue-400 to-teal-400 rounded-full mx-auto mb-3 flex items-center justify-center">
                            <Box className="w-6 h-6 text-white" />
                          </div>
                          <p className="text-sm text-blue-700 font-medium mb-1">
                            Auto-Generated from Image
                          </p>
                          <p className="text-xs text-gray-500">
                            AI will create a 3D model from your food photo
                          </p>
                        </div>
                      )}
                      
                      {/* Optional manual upload */}
                      <input
                        type="file"
                        accept=".glb,.gltf"
                        className="hidden"
                        id="model-upload"
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (file) handleFileUpload(file, 'model');
                        }}
                      />
                      <label htmlFor="model-upload">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          className="mt-2 text-xs text-gray-500"
                          disabled={uploading.model}
                          asChild
                        >
                          <span>
                            {uploading.model ? (
                              <>
                                <Loader2 className="w-3 h-3 mr-1 animate-spin" />
                                Uploading...
                              </>
                            ) : (
                              <>
                                <Upload className="w-3 h-3 mr-1" />
                                Or upload your own GLB
                              </>
                            )}
                          </span>
                        </Button>
                      </label>
                    </div>
                  </div>
                </div>

                {/* Featured toggle */}
                <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    id="is_featured"
                    checked={itemForm.is_featured}
                    onChange={(e) =>
                      setItemForm((prev) => ({ ...prev, is_featured: e.target.checked }))
                    }
                    className="w-4 h-4 text-teal-500 rounded"
                  />
                  <Label htmlFor="is_featured" className="cursor-pointer">
                    <span className="flex items-center gap-2">
                      <Star className="w-4 h-4 text-yellow-500" />
                      Mark as Featured Item
                    </span>
                  </Label>
                </div>

                {/* Actions */}
                <div className="flex gap-3 pt-4">
                  <Button
                    type="button"
                    variant="outline"
                    className="flex-1"
                    onClick={resetForm}
                  >
                    Cancel
                  </Button>
                  <Button
                    type="submit"
                    className="flex-1 bg-gradient-teal hover:opacity-90"
                    disabled={
                      createItemMutation.isPending ||
                      updateItemMutation.isPending ||
                      uploading.poster ||
                      uploading.model
                    }
                  >
                    {createItemMutation.isPending || updateItemMutation.isPending
                      ? 'Saving...'
                      : editingItem
                      ? 'Update Item'
                      : 'Create Item'}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      {/* 3D Preview Modal */}
      <AnimatePresence>
      {previewItem && (
        <motion.div
          className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
          onClick={() => setPreviewItem(null)}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.3 }}
        >
          <motion.div
            className="bg-white rounded-2xl w-full max-w-4xl max-h-[90vh] overflow-hidden"
            onClick={(e) => e.stopPropagation()}
            initial={{ opacity: 0, scale: 0.9, y: 30 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 30 }}
            transition={{ duration: 0.3, ease: "easeOut" }}
          >
            <div className="flex flex-col lg:flex-row">
              {/* 3D Viewer / Status */}
              <div className="flex-1 bg-gradient-to-br from-slate-100 via-white to-teal-50 min-h-[300px] lg:min-h-[500px] relative overflow-hidden">
                {/* Decorative background */}
                <div className="absolute inset-0 opacity-30">
                  <div className="absolute top-10 left-10 w-32 h-32 bg-teal-200 rounded-full blur-3xl" />
                  <div className="absolute bottom-10 right-10 w-40 h-40 bg-blue-200 rounded-full blur-3xl" />
                </div>
                
                {previewItem.model_url ? (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.8 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.5, ease: "easeOut" }}
                    className="w-full h-full"
                  >
                  <model-viewer
                    src={previewItem.model_url}
                    poster={previewItem.poster_url}
                    alt={previewItem.name}
                    camera-controls
                    auto-rotate
                    shadow-intensity="1"
                    exposure="0.8"
                    style={{ width: '100%', height: '100%', minHeight: '300px' }}
                  />
                  <div className="absolute bottom-4 left-4 bg-white/90 backdrop-blur-sm px-3 py-1.5 rounded-full shadow-sm flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-teal-500" />
                    <span className="text-sm font-medium text-gray-700">3D View</span>
                  </div>
                  </motion.div>
                ) : previewItem.model_processing_status === 'processing' ? (
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    {previewItem.poster_url && (
                      <Image
                        src={previewItem.poster_url}
                        alt={previewItem.name}
                        fill
                        className="object-cover opacity-30"
                      />
                    )}
                    <div className="relative z-10 text-center">
                      <div className="w-20 h-20 bg-gradient-to-br from-blue-400 to-teal-400 rounded-full mx-auto mb-4 flex items-center justify-center animate-pulse">
                        <Loader2 className="w-10 h-10 text-white animate-spin" />
                      </div>
                      <h3 className="text-lg font-semibold mb-2">Generating 3D Model</h3>
                      <p className="text-gray-600 mb-4">
                        AI is creating a 3D model from your image...
                      </p>
                      <div className="w-48 bg-gray-200 rounded-full h-2 mx-auto">
                        <div 
                          className="bg-gradient-to-r from-blue-400 to-teal-400 h-2 rounded-full transition-all duration-500"
                          style={{ width: `${previewItem.model_generation_progress || 10}%` }}
                        />
                      </div>
                      <p className="text-sm text-gray-500 mt-2">
                        {previewItem.model_generation_progress || 0}% complete
                      </p>
                    </div>
                  </div>
                ) : previewItem.model_processing_status === 'failed' ? (
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    {previewItem.poster_url && (
                      <Image
                        src={previewItem.poster_url}
                        alt={previewItem.name}
                        fill
                        className="object-cover opacity-30"
                      />
                    )}
                    <div className="relative z-10 text-center p-6">
                      <div className="w-20 h-20 bg-red-100 rounded-full mx-auto mb-4 flex items-center justify-center">
                        <Box className="w-10 h-10 text-red-500" />
                      </div>
                      <h3 className="text-lg font-semibold mb-2">Generation Failed</h3>
                      <p className="text-gray-600 mb-4 text-sm">
                        {previewItem.model_generation_error || 'Unable to generate 3D model'}
                      </p>
                      <Button
                        onClick={() => regenerate3DMutation.mutate(previewItem.id)}
                        className="bg-gradient-teal"
                      >
                        <Box className="w-4 h-4 mr-2" />
                        Try Again
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    {previewItem.poster_url && (
                      <Image
                        src={previewItem.poster_url}
                        alt={previewItem.name}
                        fill
                        className="object-cover opacity-50"
                      />
                    )}
                    <div className="relative z-10 text-center">
                      <Button
                        onClick={() => regenerate3DMutation.mutate(previewItem.id)}
                        size="lg"
                        className="bg-gradient-teal"
                      >
                        <Box className="w-5 h-5 mr-2" />
                        Generate 3D Model
                      </Button>
                    </div>
                  </div>
                )}
              </div>
              
              {/* Details */}
              <div className="lg:w-80 p-6 border-t lg:border-t-0 lg:border-l">
                <div className="flex items-start justify-between mb-4">
                  <h2 className="text-xl font-bold">{previewItem.name}</h2>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setPreviewItem(null)}
                  >
                    <span className="text-2xl">&times;</span>
                  </Button>
                </div>
                
                <p className="text-2xl font-bold text-teal-600 mb-4">
                  {formatPrice(previewItem.price_pkr)}
                </p>
                
                {previewItem.description && (
                  <p className="text-gray-600 mb-4">{previewItem.description}</p>
                )}
                
                {previewItem.tags.length > 0 && (
                  <div className="flex flex-wrap gap-2 mb-4">
                    {previewItem.tags.map((tag) => (
                      <span
                        key={tag}
                        className="bg-gray-100 text-gray-700 text-sm px-3 py-1 rounded-full"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
                
                {/* 3D Status Info */}
                {!previewItem.model_url && previewItem.model_generation_provider && (
                  <div className="bg-blue-50 p-3 rounded-lg mb-4">
                    <p className="text-xs text-blue-700">
                      <span className="font-medium">Provider:</span> {previewItem.model_generation_provider}
                    </p>
                  </div>
                )}
                
                <div className="space-y-2 pt-4 border-t">
                  <Button
                    className="w-full bg-gradient-teal"
                    onClick={() => {
                      setPreviewItem(null);
                      openEditModal(previewItem);
                    }}
                  >
                    <Edit className="w-4 h-4 mr-2" />
                    Edit Item
                  </Button>
                  {previewItem.model_url && (
                    <Button
                      variant="outline"
                      className="w-full"
                      onClick={() => regenerate3DMutation.mutate(previewItem.id)}
                    >
                      <Box className="w-4 h-4 mr-2" />
                      Regenerate 3D
                    </Button>
                  )}
                  <a
                    href={`/m/${menu.slug}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block"
                  >
                    <Button variant="outline" className="w-full">
                      <ExternalLink className="w-4 h-4 mr-2" />
                      View Public Menu
                    </Button>
                  </a>
                </div>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>
    </div>
  );
}

