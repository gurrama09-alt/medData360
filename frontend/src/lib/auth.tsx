"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { isSupabaseConfigured, supabase } from "./supabase";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  mode: "supabase" | "demo";
}

interface AuthContextType {
  user: AuthUser | null;
  loading: boolean;
  isDemoMode: boolean;
  login: (email: string, password: string) => Promise<{ error?: string }>;
  loginDemo: () => void;
  register: (email: string, password: string, name: string) => Promise<{ error?: string; message?: string }>;
  resetPassword: (email: string) => Promise<{ error?: string; message?: string }>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);
const DEMO_STORAGE_KEY = "meddata360_demo_user";
const DEMO_USERS_KEY = "meddata360_registered_demo_users";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function init() {
      if (isSupabaseConfigured && supabase) {
        const { data } = await supabase.auth.getSession();
        if (active && data.session?.user) {
          const u = data.session.user;
          setUser({
            id: u.id,
            email: u.email || "",
            name: (u.user_metadata?.full_name as string) || u.email?.split("@")[0] || "User",
            mode: "supabase",
          });
        }
        setLoading(false);
        const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
          if (session?.user) {
            const u = session.user;
            setUser({
              id: u.id,
              email: u.email || "",
              name: (u.user_metadata?.full_name as string) || u.email?.split("@")[0] || "User",
              mode: "supabase",
            });
          } else {
            setUser(null);
          }
        });
        return () => listener.subscription.unsubscribe();
      } else {
        try {
          const raw = localStorage.getItem(DEMO_STORAGE_KEY);
          if (active && raw) {
            setUser(JSON.parse(raw) as AuthUser);
          }
        } catch {
          // ignore storage errors
        }
        if (active) setLoading(false);
      }
    }
    init();
    return () => {
      active = false;
    };
  }, []);

  const login = async (email: string, password: string) => {
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) return { error: error.message };
      return {};
    }
    // Local Demo Mode authentication
    if (!email.includes("@") || password.length < 4) {
      return { error: "Enter a valid email and password (min 4 chars in Local Demo Mode)." };
    }
    const storedUsers = JSON.parse(localStorage.getItem(DEMO_USERS_KEY) || "{}") as Record<
      string,
      { password: string; name: string }
    >;
    const existing = storedUsers[email.toLowerCase()];
    if (existing && existing.password !== password) {
      return { error: "Invalid demo credentials for this email." };
    }
    const demoUser: AuthUser = {
      id: "demo-" + btoa(email).slice(0, 8),
      email,
      name: existing?.name || email.split("@")[0],
      mode: "demo",
    };
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(demoUser));
    setUser(demoUser);
    return {};
  };

  const loginDemo = () => {
    const demoUser: AuthUser = {
      id: "demo-guest",
      email: "demo.clinician@meddata360.local",
      name: "Demo Clinician",
      mode: "demo",
    };
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(demoUser));
    setUser(demoUser);
  };

  const register = async (email: string, password: string, name: string) => {
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name: name } },
      });
      if (error) return { error: error.message };
      return { message: "Account created! Check your email if confirmation is enabled." };
    }
    if (!email.includes("@") || password.length < 4 || !name.trim()) {
      return { error: "Provide name, valid email, and password (min 4 chars)." };
    }
    const storedUsers = JSON.parse(localStorage.getItem(DEMO_USERS_KEY) || "{}") as Record<
      string,
      { password: string; name: string }
    >;
    storedUsers[email.toLowerCase()] = { password, name: name.trim() };
    localStorage.setItem(DEMO_USERS_KEY, JSON.stringify(storedUsers));
    const demoUser: AuthUser = {
      id: "demo-" + btoa(email).slice(0, 8),
      email,
      name: name.trim(),
      mode: "demo",
    };
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(demoUser));
    setUser(demoUser);
    return { message: "Local Demo account created and signed in." };
  };

  const resetPassword = async (email: string) => {
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.auth.resetPasswordForEmail(email);
      if (error) return { error: error.message };
      return { message: "Password reset link sent to your email." };
    }
    if (!email.includes("@")) {
      return { error: "Please enter a valid email address." };
    }
    return {
      message:
        "Local Demo Mode: Supabase is not configured, so no email was sent. You can sign in directly with any demo credentials.",
    };
  };

  const logout = async () => {
    if (isSupabaseConfigured && supabase) {
      await supabase.auth.signOut();
    }
    localStorage.removeItem(DEMO_STORAGE_KEY);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isDemoMode: !isSupabaseConfigured,
        login,
        loginDemo,
        register,
        resetPassword,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
