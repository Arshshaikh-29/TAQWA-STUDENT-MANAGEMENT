"use client";

import React from "react";
import { cn } from "@/lib/utils";

export function BrandLogo({
  size = "md",
  showSubtitle = false,
  lightText = false,
  className,
}: {
  size?: "sm" | "md" | "lg";
  showSubtitle?: boolean;
  lightText?: boolean;
  className?: string;
}) {
  const imgSize = {
    sm: "h-9 w-9",
    md: "h-11 w-11",
    lg: "h-14 w-14",
  }[size];

  return (
    <div className={cn("flex items-center gap-3 min-w-0", className)}>
      <div
        className={cn(
          "relative shrink-0 rounded-full overflow-hidden ring-2 ring-tealbrand-500/70 bg-navy-900 shadow-sm",
          imgSize
        )}
      >
        <img
          src="/images/taqwa-logo.jpg"
          alt="Taqwa Education Hub Official Emblem"
          className="h-full w-full object-cover"
        />
      </div>
      <div className="min-w-0 leading-tight">
        <div
          className={cn(
            "font-bold tracking-tight truncate",
            size === "lg" ? "text-lg" : "text-sm",
            lightText ? "text-white" : "text-navy-900 dark:text-white"
          )}
        >
          Taqwa Education Hub
        </div>
        {showSubtitle && (
          <div
            className={cn(
              "text-[11px] truncate mt-0.5",
              lightText ? "text-slate-300" : "text-slate-500 dark:text-slate-400"
            )}
          >
            Smart Institute Management • Mumbra
          </div>
        )}
      </div>
    </div>
  );
}
