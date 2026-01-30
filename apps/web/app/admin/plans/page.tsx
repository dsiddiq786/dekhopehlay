'use client';

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Edit, Trash2, Check, Star } from 'lucide-react';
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
import { adminApi } from '@/lib/api';
import { formatPrice, cn } from '@/lib/utils';
import { Skeleton } from '@/components/skeleton';

interface Plan {
  id: string;
  name: string;
  description: string | null;
  max_menus: number;
  max_items_total: number;
  max_storage_mb: number;
  max_model_size_mb: number;
  analytics_retention_days: number;
  model_quality_tier: string;
  price_pkr: number;
  is_active: boolean;
  is_default: boolean;
  sort_order: number;
}

export default function AdminPlansPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [editingPlan, setEditingPlan] = useState<Plan | null>(null);

  const { data: plans, isLoading } = useQuery({
    queryKey: ['admin-plans'],
    queryFn: () => adminApi.getPlans().then((res) => res.data),
  });

  const createMutation = useMutation({
    mutationFn: (data: any) => adminApi.createPlan(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-plans'] });
      setShowCreateModal(false);
      toast({ title: 'Plan created successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to create plan',
        description: error.response?.data?.detail,
        variant: 'destructive',
      });
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: any }) =>
      adminApi.updatePlan(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-plans'] });
      setEditingPlan(null);
      toast({ title: 'Plan updated successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to update plan',
        description: error.response?.data?.detail,
        variant: 'destructive',
      });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => adminApi.deletePlan(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-plans'] });
      toast({ title: 'Plan deactivated successfully!' });
    },
    onError: (error: any) => {
      toast({
        title: 'Failed to deactivate plan',
        description: error.response?.data?.detail,
        variant: 'destructive',
      });
    },
  });

  return (
    <div className="p-4 lg:p-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold">Plans</h1>
          <p className="text-gray-500">Manage subscription plans</p>
        </div>
        <Button
          onClick={() => setShowCreateModal(true)}
          className="bg-gradient-teal hover:opacity-90"
        >
          <Plus className="w-4 h-4 mr-2" />
          New Plan
        </Button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[1, 2, 3].map((i) => (
            <Card key={i}>
              <CardHeader>
                <Skeleton className="h-6 w-24 mb-2" />
                <Skeleton className="h-8 w-32" />
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  {[1, 2, 3, 4].map((j) => (
                    <Skeleton key={j} className="h-4 w-full" />
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {plans?.map((plan: Plan) => (
            <Card
              key={plan.id}
              className={cn(
                'relative',
                !plan.is_active && 'opacity-60',
                plan.is_default && 'ring-2 ring-teal-500'
              )}
            >
              {plan.is_default && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2">
                  <span className="bg-teal-500 text-white text-xs px-3 py-1 rounded-full flex items-center gap-1">
                    <Star className="w-3 h-3" />
                    Default
                  </span>
                </div>
              )}
              <CardHeader>
                <div className="flex items-start justify-between">
                  <div>
                    <CardTitle>{plan.name}</CardTitle>
                    <CardDescription>{plan.description}</CardDescription>
                  </div>
                  <div className="flex gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => setEditingPlan(plan)}
                    >
                      <Edit className="w-4 h-4" />
                    </Button>
                    {!plan.is_default && plan.is_active && (
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => {
                          if (confirm('Deactivate this plan?')) {
                            deleteMutation.mutate(plan.id);
                          }
                        }}
                      >
                        <Trash2 className="w-4 h-4 text-red-500" />
                      </Button>
                    )}
                  </div>
                </div>
                <p className="text-3xl font-bold text-teal-600 mt-2">
                  {formatPrice(plan.price_pkr)}
                  <span className="text-sm font-normal text-gray-500">/mo</span>
                </p>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2 text-sm">
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-teal-500" />
                    {plan.max_menus} menus
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-teal-500" />
                    {plan.max_items_total} items
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-teal-500" />
                    {plan.max_storage_mb}MB storage
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-teal-500" />
                    {plan.max_model_size_mb}MB per model
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-teal-500" />
                    {plan.analytics_retention_days} days analytics
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-teal-500" />
                    {plan.model_quality_tier} quality
                  </li>
                </ul>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Create/Edit Modal */}
      {(showCreateModal || editingPlan) && (
        <PlanModal
          plan={editingPlan}
          onClose={() => {
            setShowCreateModal(false);
            setEditingPlan(null);
          }}
          onSave={(data) => {
            if (editingPlan) {
              updateMutation.mutate({ id: editingPlan.id, data });
            } else {
              createMutation.mutate(data);
            }
          }}
          isLoading={createMutation.isPending || updateMutation.isPending}
        />
      )}
    </div>
  );
}

function PlanModal({
  plan,
  onClose,
  onSave,
  isLoading,
}: {
  plan: Plan | null;
  onClose: () => void;
  onSave: (data: any) => void;
  isLoading: boolean;
}) {
  const [formData, setFormData] = useState({
    name: plan?.name || '',
    description: plan?.description || '',
    max_menus: plan?.max_menus || 2,
    max_items_total: plan?.max_items_total || 20,
    max_storage_mb: plan?.max_storage_mb || 500,
    max_model_size_mb: plan?.max_model_size_mb || 10,
    analytics_retention_days: plan?.analytics_retention_days || 30,
    model_quality_tier: plan?.model_quality_tier || 'standard',
    price_pkr: plan?.price_pkr || 0,
    is_default: plan?.is_default || false,
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSave(formData);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
      <Card className="w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <CardHeader>
          <CardTitle>{plan ? 'Edit Plan' : 'Create Plan'}</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Name</Label>
                <Input
                  value={formData.name}
                  onChange={(e) =>
                    setFormData({ ...formData, name: e.target.value })
                  }
                  required
                />
              </div>
              <div className="space-y-2">
                <Label>Price (PKR/mo)</Label>
                <Input
                  type="number"
                  value={formData.price_pkr}
                  onChange={(e) =>
                    setFormData({ ...formData, price_pkr: parseInt(e.target.value) })
                  }
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label>Description</Label>
              <Input
                value={formData.description}
                onChange={(e) =>
                  setFormData({ ...formData, description: e.target.value })
                }
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Max Menus</Label>
                <Input
                  type="number"
                  value={formData.max_menus}
                  onChange={(e) =>
                    setFormData({ ...formData, max_menus: parseInt(e.target.value) })
                  }
                />
              </div>
              <div className="space-y-2">
                <Label>Max Items</Label>
                <Input
                  type="number"
                  value={formData.max_items_total}
                  onChange={(e) =>
                    setFormData({ ...formData, max_items_total: parseInt(e.target.value) })
                  }
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Storage (MB)</Label>
                <Input
                  type="number"
                  value={formData.max_storage_mb}
                  onChange={(e) =>
                    setFormData({ ...formData, max_storage_mb: parseInt(e.target.value) })
                  }
                />
              </div>
              <div className="space-y-2">
                <Label>Max Model Size (MB)</Label>
                <Input
                  type="number"
                  value={formData.max_model_size_mb}
                  onChange={(e) =>
                    setFormData({ ...formData, max_model_size_mb: parseInt(e.target.value) })
                  }
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Analytics Retention (days)</Label>
                <Input
                  type="number"
                  value={formData.analytics_retention_days}
                  onChange={(e) =>
                    setFormData({ ...formData, analytics_retention_days: parseInt(e.target.value) })
                  }
                />
              </div>
              <div className="space-y-2">
                <Label>Model Quality</Label>
                <Input
                  value={formData.model_quality_tier}
                  onChange={(e) =>
                    setFormData({ ...formData, model_quality_tier: e.target.value })
                  }
                />
              </div>
            </div>

            <div className="flex items-center gap-2">
              <input
                type="checkbox"
                id="is_default"
                checked={formData.is_default}
                onChange={(e) =>
                  setFormData({ ...formData, is_default: e.target.checked })
                }
              />
              <Label htmlFor="is_default">Set as default plan</Label>
            </div>

            <div className="flex gap-3">
              <Button
                type="button"
                variant="outline"
                className="flex-1"
                onClick={onClose}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                className="flex-1 bg-gradient-teal"
                disabled={isLoading}
              >
                {isLoading ? 'Saving...' : 'Save Plan'}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
