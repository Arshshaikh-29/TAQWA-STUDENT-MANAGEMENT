"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "@/lib/utils";

/* ==================== BUTTON ==================== */
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "teal" | "outline" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
}

export function Button({
  className,
  variant = "primary",
  size = "md",
  ...props
}: ButtonProps) {
  const variants = {
    primary:
      "bg-navy-800 text-white hover:bg-navy-700 dark:bg-tealbrand-600 dark:text-white dark:hover:bg-tealbrand-500 shadow-sm",
    teal: "bg-tealbrand-600 text-white hover:bg-tealbrand-700 shadow-sm",
    outline:
      "border border-slate-300 dark:border-navy-600 bg-white dark:bg-navy-900/60 text-slate-800 dark:text-slate-100 hover:bg-slate-50 dark:hover:bg-navy-800",
    ghost:
      "text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-navy-800",
    danger: "bg-red-600 text-white hover:bg-red-700 shadow-sm",
  };
  const sizes = {
    sm: "h-8 px-3 text-xs rounded-md",
    md: "h-10 px-4 text-sm rounded-lg",
    lg: "h-11 px-5 text-sm rounded-lg",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-tealbrand-500 disabled:pointer-events-none disabled:opacity-50",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}

/* ==================== CARD ==================== */
export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-xl border border-slate-200/90 dark:border-navy-700/80 bg-white dark:bg-[#0D1E36] shadow-sm",
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 dark:border-navy-700/70 px-5 py-4",
        className
      )}
      {...props}
    />
  );
}

export function CardTitle({
  className,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn(
        "text-base font-semibold tracking-tight text-navy-900 dark:text-white",
        className
      )}
      {...props}
    />
  );
}

export function CardContent({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-5", className)} {...props} />;
}

/* ==================== BADGE ==================== */
export function Badge({
  className,
  variant = "neutral",
  children,
}: {
  className?: string;
  variant?: "navy" | "teal" | "success" | "danger" | "neutral" | "info";
  children: React.ReactNode;
}) {
  const styles = {
    navy: "bg-navy-100 text-navy-800 dark:bg-navy-700 dark:text-navy-100",
    teal: "bg-tealbrand-50 text-tealbrand-700 border border-tealbrand-200 dark:bg-tealbrand-900/40 dark:text-tealbrand-300 dark:border-tealbrand-700",
    success:
      "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800",
    danger:
      "bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800",
    info: "bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800",
    neutral:
      "bg-slate-100 text-slate-700 border border-slate-200 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

/* ==================== INPUTS ==================== */
export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "flex h-10 w-full rounded-lg border border-slate-300 dark:border-navy-600 bg-white dark:bg-navy-900/70 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-tealbrand-500 disabled:opacity-50",
        className
      )}
      {...props}
    />
  );
}

export function Select({
  className,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "flex h-10 w-full rounded-lg border border-slate-300 dark:border-navy-600 bg-white dark:bg-navy-900/70 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-tealbrand-500 disabled:opacity-50",
        className
      )}
      {...props}
    >
      {children}
    </select>
  );
}

export function Textarea({
  className,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "flex min-h-[84px] w-full rounded-lg border border-slate-300 dark:border-navy-600 bg-white dark:bg-navy-900/70 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-tealbrand-500",
        className
      )}
      {...props}
    />
  );
}

export function Label({
  className,
  ...props
}: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label
      className={cn(
        "block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300 mb-1.5",
        className
      )}
      {...props}
    />
  );
}

/* ==================== STAT CARD ==================== */
export function StatCard({
  label,
  value,
  subtext,
  icon,
  accent = "navy",
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon: React.ReactNode;
  accent?: "navy" | "teal" | "slate";
}) {
  const iconColors = {
    navy: "bg-navy-800 text-white dark:bg-navy-700",
    teal: "bg-tealbrand-600 text-white",
    slate: "bg-slate-100 text-navy-800 dark:bg-navy-800 dark:text-tealbrand-300",
  };
  return (
    <Card className="p-5 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 truncate">
            {label}
          </p>
          <p className="mt-2 text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            {value}
          </p>
          {subtext && (
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400 truncate">
              {subtext}
            </p>
          )}
        </div>
        <div className={cn("rounded-xl p-2.5 shrink-0", iconColors[accent])}>
          {icon}
        </div>
      </div>
    </Card>
  );
}

/* ==================== MODAL & CONFIRM ==================== */
export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = "max-w-2xl",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 backdrop-blur-xs p-3 sm:p-4 overflow-y-auto">
      <div
        className={cn(
          "relative w-full rounded-2xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-[#0D1E36] shadow-2xl my-auto max-h-[90vh] flex flex-col",
          maxWidth
        )}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 dark:border-navy-700 px-5 py-4 shrink-0">
          <div>
            <h2 className="text-lg font-semibold text-navy-900 dark:text-white">{title}</h2>
            {subtitle && (
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>
            )}
          </div>
          <button
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-navy-800 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

/* ==================== SKELETON & EMPTY ==================== */
export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-lg bg-slate-200/80 dark:bg-navy-800/80",
        className
      )}
    />
  );
}

export function EmptyState({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 dark:border-navy-700 py-12 px-6 text-center">
      {icon && (
        <div className="mb-3 rounded-full bg-slate-100 dark:bg-navy-800 p-3 text-slate-500 dark:text-tealbrand-400">
          {icon}
        </div>
      )}
      <h4 className="text-sm font-semibold text-navy-900 dark:text-white">{title}</h4>
      <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/* ==================== TOAST SYSTEM ==================== */
type ToastItem = { id: number; type: "success" | "error" | "info"; message: string };
const ToastCtx = createContext<{
  toast: (message: string, type?: "success" | "error" | "info") => void;
}>({ toast: () => {} });

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const toast = useCallback((message: string, type: "success" | "error" | "info" = "success") => {
    const id = Date.now() + Math.random();
    setItems((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setItems((prev) => prev.filter((x) => x.id !== id));
    }, 4200);
  }, []);

  return (
    <ToastCtx.Provider value={{ toast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-[60] flex flex-col gap-2 max-w-sm w-full px-3 sm:px-0 pointer-events-none">
        {items.map((item) => (
          <div
            key={item.id}
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm shadow-lg",
              item.type === "success" &&
                "border-tealbrand-300 bg-white dark:bg-navy-900 text-navy-900 dark:text-white",
              item.type === "error" &&
                "border-red-300 bg-red-50 dark:bg-red-950/90 text-red-900 dark:text-red-100",
              item.type === "info" &&
                "border-slate-300 bg-white dark:bg-navy-900 text-slate-800 dark:text-slate-100"
            )}
          >
            {item.type === "success" && <CheckCircle2 className="h-4 w-4 text-tealbrand-600 shrink-0 mt-0.5" />}
            {item.type === "error" && <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />}
            {item.type === "info" && <Info className="h-4 w-4 text-navy-600 shrink-0 mt-0.5" />}
            <span className="flex-1 text-xs font-medium leading-relaxed">{item.message}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export function useToast() {
  return useContext(ToastCtx);
}
