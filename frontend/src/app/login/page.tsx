"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  BookOpen,
  Eye,
  EyeOff,
  Lock,
  MapPin,
  Moon,
  Phone,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { useAuth, useTheme } from "@/lib/auth-context";
import { getPortalHome } from "@/lib/utils";
import { Button, Input, Label } from "@/components/ui/primitives";
import { GoogleSignInButton } from "@/components/auth/GoogleSignInButton";

export default function LoginPage() {
  const { user, loading, login, loginWithGoogle } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && user) {
      router.replace(getPortalHome(user.role));
    }
  }, [user, loading, router]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const me = await login(email.trim(), password);
      router.replace(getPortalHome(me.role));
    } catch (err: any) {
      setError(err?.message || "Authentication failed. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-slate-50 dark:bg-[#071324]">
      {/* Left Navy Institutional Panel */}
      <div className="lg:col-span-6 xl:col-span-7 bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 text-white p-8 sm:p-12 flex flex-col justify-between relative overflow-hidden">
        <div className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-tealbrand-500/15 blur-3xl pointer-events-none" />
        <div className="absolute -left-24 -bottom-24 h-80 w-80 rounded-full bg-tealbrand-600/10 blur-3xl pointer-events-none" />

        <div className="relative z-10 flex items-center justify-between">
          <div className="flex items-center gap-3.5">
            <div className="h-14 w-14 rounded-full overflow-hidden ring-2 ring-tealbrand-400/80 bg-navy-950 shadow-lg shrink-0">
              <img
                src="/images/taqwa-logo.jpg"
                alt="Taqwa Education Hub"
                className="h-full w-full object-cover"
              />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight">
                Taqwa Education Hub
              </h1>
              <p className="text-xs text-tealbrand-300 font-medium tracking-wide uppercase">
                Study Centre • Counseling Services • Education Hub
              </p>
            </div>
          </div>
        </div>

        <div className="relative z-10 my-10 space-y-6 max-w-xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-tealbrand-500/40 bg-tealbrand-500/10 px-3.5 py-1.5 text-xs font-medium text-tealbrand-200">
            <ShieldCheck className="h-4 w-4 text-tealbrand-400" />
            Smart Institute Management Platform
          </div>
          <h2 className="text-3xl sm:text-4xl font-bold leading-tight tracking-tight">
            Academic Excellence, Transparent Analytics &amp; Connected Portals.
          </h2>
          <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
            Unified digital campus for Administrators, Faculty, Students, and Parents —
            delivering attendance intelligence, board-aligned report cards, root cause academic
            support, and secure fee administration.
          </p>

          <div className="grid sm:grid-cols-3 gap-3 pt-2">
            {["Maharashtra Board", "CBSE Curriculum", "ICSE Curriculum"].map((b) => (
              <div
                key={b}
                className="rounded-xl border border-navy-700/80 bg-navy-900/70 p-3.5 flex items-center gap-2.5"
              >
                <BookOpen className="h-4 w-4 text-tealbrand-400 shrink-0" />
                <div>
                  <p className="text-xs font-semibold text-white">{b}</p>
                  <p className="text-[11px] text-slate-400">Std 5th to 12th</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 border-t border-navy-700/70 pt-5 space-y-2 text-xs text-slate-300">
          <div className="flex items-start gap-2">
            <MapPin className="h-4 w-4 text-tealbrand-400 shrink-0 mt-0.5" />
            <span>
              Dost Apartment, Room 202, Tanwar Nagar, Near NCP Office, Mumbra, Maharashtra, India
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Phone className="h-4 w-4 text-tealbrand-400 shrink-0" />
            <span>Institute Desk: 9004698510</span>
          </div>
        </div>
      </div>

      {/* Right Login Card */}
      <div className="lg:col-span-6 xl:col-span-5 flex flex-col justify-center p-6 sm:p-10 relative">
        <div className="absolute top-5 right-5">
          <Button variant="outline" size="sm" onClick={toggleTheme} aria-label="Toggle theme">
            {theme === "dark" ? (
              <Sun className="h-4 w-4 text-tealbrand-400" />
            ) : (
              <Moon className="h-4 w-4 text-navy-800" />
            )}
          </Button>
        </div>

        <div className="mx-auto w-full max-w-md space-y-6">
          <div className="space-y-2">
            <h2 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
              Sign in to your portal
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Sign in with your registered Google / Gmail account or email &amp; password. You will
              be routed automatically to your authorized portal.
            </p>
          </div>

          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-red-200 dark:border-red-900/70 bg-red-50 dark:bg-red-950/50 p-3.5 text-xs text-red-700 dark:text-red-300">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Google / Gmail Sign-In */}
          <GoogleSignInButton
            disabled={submitting}
            onError={(msg) => setError(msg)}
            onCredential={async (credential) => {
              setError(null);
              setSubmitting(true);
              try {
                const me = await loginWithGoogle(credential);
                router.replace(getPortalHome(me.role));
              } finally {
                setSubmitting(false);
              }
            }}
          />

          <div className="relative flex items-center py-1">
            <div className="flex-grow border-t border-slate-200 dark:border-navy-700" />
            <span className="mx-3 shrink-0 text-[11px] font-medium uppercase tracking-wider text-slate-400">
              or sign in with email &amp; password
            </span>
            <div className="flex-grow border-t border-slate-200 dark:border-navy-700" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <Label htmlFor="email">Gmail / Email Address</Label>
              <Input
                id="email"
                type="email"
                required
                autoComplete="username"
                placeholder="yourname@gmail.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div>
              <Label htmlFor="password">Password</Label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPwd ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  placeholder="Enter your secure password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
                  aria-label="Toggle password visibility"
                >
                  {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              disabled={submitting}
              className="w-full mt-2"
            >
              <Lock className="h-4 w-4" />
              {submitting ? "Authenticating..." : "Sign In Securely"}
            </Button>
          </form>

          <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-[#0D1E36] p-4 space-y-2">
            <p className="text-xs font-semibold text-navy-900 dark:text-white flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-tealbrand-600" />
              Security Protected Access
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 leading-relaxed">
              Sessions are protected with Argon2id hashing, HttpOnly rotating cookies, CSRF
              verification, brute-force lockout protection, and server-side RBAC. Contact institute
              administration at 9004698510 for password resets.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
