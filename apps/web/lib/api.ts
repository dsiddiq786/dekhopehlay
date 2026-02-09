import axios, { AxiosError } from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const api = axios.create({
  baseURL: `${API_BASE_URL}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add auth token
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      // Clear token and redirect to login
      if (typeof window !== 'undefined') {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// Auth API
export const authApi = {
  adminLogin: (email: string, password: string) =>
    api.post('/auth/admin/login', { email, password }),
  
  ownerSignup: (data: {
    email: string;
    password: string;
    business_name: string;
    phone: string;
    category?: string;
    whatsapp?: string;
    address?: string;
    payment_account?: string;
  }) => api.post('/auth/owner/signup', data),
  
  ownerLogin: (email: string, password: string) =>
    api.post('/auth/owner/login', { email, password }),
};

// Owner API
export const ownerApi = {
  getProfile: () => api.get('/owner/profile'),
  updateProfile: (data: any) => api.put('/owner/profile', data),
  getUsage: () => api.get('/owner/usage'),
  
  // Menus
  getMenus: () => api.get('/owner/menus'),
  createMenu: (data: { name: string; description?: string }) =>
    api.post('/owner/menus', data),
  getMenu: (menuId: string) => api.get(`/owner/menus/${menuId}`),
  updateMenu: (menuId: string, data: any) =>
    api.put(`/owner/menus/${menuId}`, data),
  deleteMenu: (menuId: string) => api.delete(`/owner/menus/${menuId}`),
  regenerateQR: (menuId: string) =>
    api.post(`/owner/menus/${menuId}/regenerate-qr`),
  
  // Items
  getItems: (menuId: string) => api.get(`/owner/menus/${menuId}/items`),
  createItem: (data: any) => api.post('/owner/items', data),
  getItem: (itemId: string) => api.get(`/owner/items/${itemId}`),
  updateItem: (itemId: string, data: any) =>
    api.put(`/owner/items/${itemId}`, data),
  deleteItem: (itemId: string) => api.delete(`/owner/items/${itemId}`),
  
  // 3D Model Generation
  check3DStatus: (itemId: string) => api.get(`/owner/items/${itemId}/3d-status`),
  regenerate3D: (itemId: string) => api.post(`/owner/items/${itemId}/regenerate-3d`),
  
  // Direct upload (avoids CORS issues)
  directUpload: (formData: FormData) => api.post('/owner/uploads/direct', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
  
  // Uploads
  requestPresignedUpload: (data: {
    filename: string;
    content_type: string;
    size_bytes: number;
    asset_type: string;
  }) => api.post('/owner/uploads/presign', data),
  confirmUpload: (data: {
    s3_key: string;
    asset_type: string;
    item_id?: string;
    menu_id?: string;
  }) => api.post('/owner/uploads/confirm', data),
  
  // Analytics
  getAnalytics: (days?: number) =>
    api.get('/owner/analytics', { params: { days } }),
};

// Admin API
export const adminApi = {
  // Dashboard
  getDashboardStats: () => api.get('/admin/dashboard/stats'),
  
  // Plans
  getPlans: () => api.get('/admin/plans'),
  createPlan: (data: any) => api.post('/admin/plans', data),
  updatePlan: (planId: string, data: any) =>
    api.put(`/admin/plans/${planId}`, data),
  deletePlan: (planId: string) => api.delete(`/admin/plans/${planId}`),
  
  // Owners
  getOwners: (params?: { status?: string }) =>
    api.get('/admin/owners', { params }),
  getPendingOwners: () => api.get('/admin/owners/pending'),
  getOwner: (ownerId: string) => api.get(`/admin/owners/${ownerId}`),
  approveOwner: (ownerId: string, data: { status: string; plan_id?: string; rejection_reason?: string }) =>
    api.post(`/admin/owners/${ownerId}/approve`, data),
  suspendOwner: (ownerId: string) =>
    api.post(`/admin/owners/${ownerId}/suspend`),
  reactivateOwner: (ownerId: string) =>
    api.post(`/admin/owners/${ownerId}/reactivate`),
  changeOwnerPlan: (ownerId: string, planId: string) =>
    api.put(`/admin/owners/${ownerId}/plan`, null, { params: { plan_id: planId } }),
};

// Public API
export const publicApi = {
  getMenu: (slug: string) => api.get(`/public/menus/${slug}`),
  getItem: (slug: string, itemId: string) =>
    api.get(`/public/menus/${slug}/items/${itemId}`),
};

// Analytics API
export const analyticsApi = {
  trackEvent: (data: {
    event_type: string;
    menu_id: string;
    item_id?: string;
    qr_instance_id?: string;  // Track which QR instance was scanned
    session_id?: string;
    visitor_id?: string;
    metadata?: Record<string, any>;
    screen_width?: number;
    screen_height?: number;
    timezone?: string;
    language?: string;
    precise_lat?: number;
    precise_lng?: number;
    location_consent?: boolean;
  }) => api.post('/analytics/events', data),
  
  trackEventsBatch: (events: any[]) =>
    api.post('/analytics/events/batch', events),
};

// Settings API
export const settingsApi = {
  // Admin settings
  getSystemSettings: () => api.get('/settings/system'),
  getSystemSetting: (key: string) => api.get(`/settings/system/${key}`),
  createSystemSetting: (data: { key: string; value: string; description?: string; category?: string; is_public?: boolean }) =>
    api.post('/settings/system', data),
  updateSystemSetting: (key: string, data: { value?: string; description?: string; category?: string; is_public?: boolean }) =>
    api.put(`/settings/system/${key}`, data),
  deleteSystemSetting: (key: string) => api.delete(`/settings/system/${key}`),
  initializeSettings: () => api.post('/settings/system/initialize'),
  
  // Owner settings
  getOwnerSettings: () => api.get('/settings/owner'),
  updateOwnerSettings: (settings: Record<string, string>) =>
    api.put('/settings/owner', { settings }),
  
  // Public settings
  getPublicSettings: () => api.get('/settings/public'),
};
