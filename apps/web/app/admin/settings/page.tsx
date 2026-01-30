'use client';

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Settings, Save, Plus, Trash2, RefreshCw } from 'lucide-react';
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
import { settingsApi } from '@/lib/api';
import { Skeleton } from '@/components/skeleton';

interface SystemSetting {
  id: string;
  key: string;
  value: string;
  description: string;
  category: string;
  is_public: boolean;
}

export default function AdminSettingsPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [editedValues, setEditedValues] = useState<Record<string, string>>({});
  const [newSetting, setNewSetting] = useState({ key: '', value: '', description: '', category: 'general' });
  const [showAddForm, setShowAddForm] = useState(false);

  const { data: settings, isLoading } = useQuery({
    queryKey: ['admin-settings'],
    queryFn: () => settingsApi.getSystemSettings().then((res) => res.data),
  });

  const updateMutation = useMutation({
    mutationFn: ({ key, value }: { key: string; value: string }) =>
      settingsApi.updateSystemSetting(key, { value }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-settings'] });
      toast({ title: 'Setting updated successfully' });
    },
    onError: () => {
      toast({ title: 'Failed to update setting', variant: 'destructive' });
    },
  });

  const createMutation = useMutation({
    mutationFn: (data: typeof newSetting) => settingsApi.createSystemSetting(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-settings'] });
      setNewSetting({ key: '', value: '', description: '', category: 'general' });
      setShowAddForm(false);
      toast({ title: 'Setting created successfully' });
    },
    onError: () => {
      toast({ title: 'Failed to create setting', variant: 'destructive' });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (key: string) => settingsApi.deleteSystemSetting(key),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-settings'] });
      toast({ title: 'Setting deleted successfully' });
    },
    onError: () => {
      toast({ title: 'Failed to delete setting', variant: 'destructive' });
    },
  });

  const handleValueChange = (key: string, value: string) => {
    setEditedValues((prev) => ({ ...prev, [key]: value }));
  };

  const handleSave = (key: string, originalValue: string) => {
    const newValue = editedValues[key];
    if (newValue !== undefined && newValue !== originalValue) {
      updateMutation.mutate({ key, value: newValue });
    }
  };

  const groupedSettings = settings?.reduce((acc: Record<string, SystemSetting[]>, setting: SystemSetting) => {
    const category = setting.category || 'general';
    if (!acc[category]) acc[category] = [];
    acc[category].push(setting);
    return acc;
  }, {} as Record<string, SystemSetting[]>) || {};

  const categoryLabels: Record<string, string> = {
    general: 'General Settings',
    qr: 'QR Code Settings',
    analytics: 'Analytics Settings',
    uploads: 'Upload Settings',
    email: 'Email Settings',
  };

  return (
    <div className="p-4 lg:p-8">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Settings className="w-6 h-6" />
            System Settings
          </h1>
          <p className="text-gray-500">Configure system-wide settings</p>
        </div>
        <Button onClick={() => setShowAddForm(!showAddForm)}>
          <Plus className="w-4 h-4 mr-2" />
          Add Setting
        </Button>
      </div>

      {/* Add New Setting Form */}
      {showAddForm && (
        <Card className="mb-6 border-teal-200 bg-teal-50/30">
          <CardHeader>
            <CardTitle className="text-lg">Add New Setting</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <Label htmlFor="new-key">Key</Label>
                <Input
                  id="new-key"
                  placeholder="setting_key"
                  value={newSetting.key}
                  onChange={(e) => setNewSetting({ ...newSetting, key: e.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="new-value">Value</Label>
                <Input
                  id="new-value"
                  placeholder="Setting value"
                  value={newSetting.value}
                  onChange={(e) => setNewSetting({ ...newSetting, value: e.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="new-description">Description</Label>
                <Input
                  id="new-description"
                  placeholder="Description"
                  value={newSetting.description}
                  onChange={(e) => setNewSetting({ ...newSetting, description: e.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="new-category">Category</Label>
                <select
                  id="new-category"
                  className="w-full h-10 px-3 rounded-md border border-gray-200"
                  value={newSetting.category}
                  onChange={(e) => setNewSetting({ ...newSetting, category: e.target.value })}
                >
                  <option value="general">General</option>
                  <option value="qr">QR Code</option>
                  <option value="analytics">Analytics</option>
                  <option value="uploads">Uploads</option>
                  <option value="email">Email</option>
                </select>
              </div>
            </div>
            <div className="mt-4 flex gap-2">
              <Button
                onClick={() => createMutation.mutate(newSetting)}
                disabled={!newSetting.key || createMutation.isPending}
              >
                {createMutation.isPending ? 'Creating...' : 'Create Setting'}
              </Button>
              <Button variant="outline" onClick={() => setShowAddForm(false)}>
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Settings by Category */}
      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <Card key={i}>
              <CardHeader>
                <Skeleton className="h-6 w-40" />
              </CardHeader>
              <CardContent className="space-y-4">
                {[1, 2].map((j) => (
                  <div key={j} className="flex gap-4">
                    <Skeleton className="h-10 flex-1" />
                    <Skeleton className="h-10 w-20" />
                  </div>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          {Object.entries(groupedSettings).map(([category, categorySettings]) => (
            <Card key={category}>
              <CardHeader>
                <CardTitle className="text-lg">
                  {categoryLabels[category] || category}
                </CardTitle>
                <CardDescription>
                  {category === 'qr' && 'Configure QR code generation settings'}
                  {category === 'general' && 'General application settings'}
                  {category === 'analytics' && 'Analytics and tracking settings'}
                  {category === 'uploads' && 'File upload settings'}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {(categorySettings as SystemSetting[]).map((setting) => (
                    <div key={setting.key} className="flex items-end gap-4">
                      <div className="flex-1">
                        <Label htmlFor={setting.key} className="text-sm font-medium">
                          {setting.key}
                          {setting.is_public && (
                            <span className="ml-2 text-xs bg-green-100 text-green-700 px-1.5 py-0.5 rounded">
                              Public
                            </span>
                          )}
                        </Label>
                        {setting.description && (
                          <p className="text-xs text-gray-500 mb-1">{setting.description}</p>
                        )}
                        <Input
                          id={setting.key}
                          value={editedValues[setting.key] ?? setting.value}
                          onChange={(e) => handleValueChange(setting.key, e.target.value)}
                          className="font-mono text-sm"
                        />
                      </div>
                      <Button
                        size="sm"
                        onClick={() => handleSave(setting.key, setting.value)}
                        disabled={
                          updateMutation.isPending ||
                          (editedValues[setting.key] ?? setting.value) === setting.value
                        }
                      >
                        <Save className="w-4 h-4" />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="text-red-500 hover:text-red-700 hover:bg-red-50"
                        onClick={() => {
                          if (confirm(`Delete setting "${setting.key}"?`)) {
                            deleteMutation.mutate(setting.key);
                          }
                        }}
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}

          {Object.keys(groupedSettings).length === 0 && (
            <Card>
              <CardContent className="py-12 text-center text-gray-500">
                <Settings className="w-12 h-12 mx-auto mb-4 opacity-50" />
                <p>No settings configured yet.</p>
                <Button className="mt-4" onClick={() => setShowAddForm(true)}>
                  Add First Setting
                </Button>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
