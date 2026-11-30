"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LogOut,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
  X,
} from "lucide-react";
import { useAuth, useTheme } from "@/lib/auth-context";
import { cn, getPortalHome } from "@/lib/utils";
import { UserRole } from "@/types";
import { BrandLogo } from "./BrandLogo";
import { Badge, Button, Skeleton } from "@/components/ui/primitives";

export interface NavItem {
  href: string;
  label: string;
  icon: React.ReactNode;
}

export function PortalShell({
  portalTitle,
  allowedRoles,
  navItems,
  children,
}: {
  portalTitle: string;
  allowedRoles: UserRole[];
  navItems: NavItem[];
  children: React.ReactNode;
}) {
  const { user, loading, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const pathname = usePathname();
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    if (!loading) {
      if (!user) {
        router.replace("/login");
      } else if (!allowedRoles.includes(user.role)) {
        router.replace(getPortalHome(user.role));
      }
    }
  }, [loading, user, allowedRoles, router]);

  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  if (loading || !user || !allowedRoles.includes(user.role)) {
    return (
      <div className="min-h-screen bg-slate-50 dark:bg-[#071324] flex items-center justify-center p-6">
        <div className="w-full max-w-md space-y-4">
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      </div>
    );
  }

  const sidebarContent = (
    <div className="flex h-full flex-col bg-navy-900 text-white">
      <div className="flex items-center justify-between px-4 py-4 border-b border-navy-700/80">
        <BrandLogo size="sm" showSubtitle lightText />
        <button
          onClick={() => setDrawerOpen(false)}
          className="lg:hidden rounded-lg p-1.5 text-slate-300 hover:bg-navy-800"
          aria-label="Close menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="px-4 py-2.5 border-b border-navy-800/80 bg-navy-950/40">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-tealbrand-300">
          <ShieldCheck className="h-3.5 w-3.5" />
          {portalTitle}
        </span>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
        {navItems.map((item) => {
          const isRoot = item.href.split("/").length === 2;
          const active = isRoot
            ? pathname === item.href
            : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                active
                  ? "bg-tealbrand-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-navy-800 hover:text-white"
              )}
            >
              <span className="shrink-0">{item.icon}</span>
              <span className="truncate">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-navy-700/80 p-3 space-y-2 bg-navy-950/40">
        <div className="px-2 py-1">
          <p className="text-xs font-semibold text-white truncate">{user.full_name}</p>
          <p className="text-[11px] text-slate-400 truncate">{user.email}</p>
        </div>
        <button
          onClick={logout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-navy-700 bg-navy-800/80 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-red-900/50 hover:border-red-700/60 hover:text-white transition-colors"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out Securely
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-[#071324]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 fixed inset-y-0 left-0 z-30 border-r border-navy-800">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 max-w-[85vw] h-full shadow-2xl">{sidebarContent}</div>
          <div
            className="flex-1 bg-navy-950/60 backdrop-blur-xs"
            onClick={() => setDrawerOpen(false)}
          />
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-slate-200 dark:border-navy-800 bg-white/95 dark:bg-[#0B1B31]/95 backdrop-blur px-4 sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setDrawerOpen(true)}
              className="lg:hidden rounded-lg border border-slate-200 dark:border-navy-700 p-2 text-navy-800 dark:text-slate-100 hover:bg-slate-100 dark:hover:bg-navy-800"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-navy-900 dark:text-white truncate">
                Taqwa Education Hub
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate hidden sm:block">
                Tanwar Nagar, Mumbra, Maharashtra • Std 5th–12th (MSB / CBSE / ICSE)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            <Badge variant="teal" className="hidden sm:inline-flex capitalize">
              {user.role.replace("_", " ")}
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={toggleTheme}
              aria-label="Toggle light/dark mode"
              className="px-2.5"
            >
              {theme === "dark" ? <Sun className="h-4 w-4 text-tealbrand-400" /> : <Moon className="h-4 w-4 text-navy-700" />}
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto min-w-0">
          {children}
        </main>
      </div>
    </div>
  );
}
