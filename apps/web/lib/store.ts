import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface User {
  id: string;
  email: string;
  role: 'super_admin' | 'owner';
  name?: string;
  business_name?: string;
}

interface AuthState {
  token: string | null;
  user: User | null;
  setAuth: (token: string, user: User) => void;
  clearAuth: () => void;
  isAuthenticated: () => boolean;
  isAdmin: () => boolean;
  isOwner: () => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      token: null,
      user: null,
      setAuth: (token, user) => {
        set({ token, user });
        if (typeof window !== 'undefined') {
          localStorage.setItem('token', token);
        }
      },
      clearAuth: () => {
        set({ token: null, user: null });
        if (typeof window !== 'undefined') {
          localStorage.removeItem('token');
        }
      },
      isAuthenticated: () => !!get().token,
      isAdmin: () => get().user?.role === 'super_admin',
      isOwner: () => get().user?.role === 'owner',
    }),
    {
      name: 'auth-storage',
    }
  )
);

interface AnalyticsState {
  sessionId: string | null;
  visitorId: string | null;
  initSession: () => void;
}

export const useAnalyticsStore = create<AnalyticsState>()(
  persist(
    (set, get) => ({
      sessionId: null,
      visitorId: null,
      initSession: () => {
        const { generateSessionId, generateVisitorId } = require('@/lib/utils');
        
        // Session is per-session (use sessionStorage logic)
        let sessionId = get().sessionId;
        if (!sessionId || typeof sessionStorage === 'undefined') {
          sessionId = generateSessionId();
        }
        
        // Visitor is persistent
        let visitorId = get().visitorId;
        if (!visitorId) {
          visitorId = generateVisitorId();
        }
        
        set({ sessionId, visitorId });
      },
    }),
    {
      name: 'analytics-storage',
    }
  )
);
