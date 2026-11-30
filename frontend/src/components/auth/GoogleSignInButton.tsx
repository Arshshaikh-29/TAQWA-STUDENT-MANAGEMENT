"use client";

import React, { useEffect, useRef, useState } from "react";
import { Info } from "lucide-react";
import { apiFetch } from "@/lib/api";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string;
            callback: (resp: { credential?: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: Record<string, unknown>
          ) => void;
        };
      };
    };
  }
}

export function GoogleSignInButton({
  onCredential,
  onError,
  disabled = false,
}: {
  onCredential: (credential: string) => Promise<void>;
  onError: (msg: string) => void;
  disabled?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [clientId, setClientId] = useState<string | null>(
    process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || null
  );
  const [checkedConfig, setCheckedConfig] = useState(false);
  const [showSetupHelp, setShowSetupHelp] = useState(false);

  useEffect(() => {
    apiFetch<{ enabled: boolean; client_id: string | null }>("/auth/google/config")
      .then((cfg) => {
        if (cfg.enabled && cfg.client_id) {
          setClientId(cfg.client_id);
        }
      })
      .catch(() => {})
      .finally(() => setCheckedConfig(true));
  }, []);

  useEffect(() => {
    if (!clientId || !containerRef.current) return;

    const initButton = () => {
      if (!window.google?.accounts?.id || !containerRef.current) return;
      containerRef.current.innerHTML = "";
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: async (response) => {
          if (!response.credential) {
            onError("Google Sign-In did not return a credential.");
            return;
          }
          try {
            await onCredential(response.credential);
          } catch (err: any) {
            onError(err?.message || "Google Sign-In failed.");
          }
        },
      });
      window.google.accounts.id.renderButton(containerRef.current, {
        theme: "outline",
        size: "large",
        shape: "rectangular",
        text: "continue_with",
        width: containerRef.current.offsetWidth || 380,
      });
    };

    if (window.google?.accounts?.id) {
      initButton();
      return;
    }

    const scriptId = "google-gsi-client";
    let script = document.getElementById(scriptId) as HTMLScriptElement | null;
    if (!script) {
      script = document.createElement("script");
      script.id = scriptId;
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.onload = initButton;
      document.head.appendChild(script);
    } else {
      script.addEventListener("load", initButton);
      return () => script?.removeEventListener("load", initButton);
    }
  }, [clientId, onCredential, onError]);

  if (clientId) {
    return (
      <div className="w-full">
        <div
          ref={containerRef}
          className={disabled ? "pointer-events-none opacity-50 flex justify-center" : "flex justify-center"}
        />
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <button
        type="button"
        disabled={disabled || !checkedConfig}
        onClick={() => setShowSetupHelp((v) => !v)}
        className="flex h-11 w-full items-center justify-center gap-3 rounded-lg border border-slate-300 dark:border-navy-600 bg-white dark:bg-navy-900/70 px-4 text-sm font-medium text-slate-800 dark:text-slate-100 hover:bg-slate-50 dark:hover:bg-navy-800 transition-colors"
      >
        <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
          <path
            fill="#4285F4"
            d="M23.745 12.27c0-.79-.07-1.54-.19-2.27h-11.3v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"
          />
          <path
            fill="#34A853"
            d="M12.255 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96h-3.98v3.09C3.515 21.3 7.565 24 12.255 24z"
          />
          <path
            fill="#FBBC05"
            d="M5.525 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62h-3.98a11.86 11.86 0 000 10.76l3.98-3.09z"
          />
          <path
            fill="#EA4335"
            d="M12.255 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C18.205 1.19 15.495 0 12.255 0c-4.69 0-8.74 2.7-10.71 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"
          />
        </svg>
        Continue with Google (Gmail)
      </button>

      {showSetupHelp && (
        <div className="rounded-xl border border-tealbrand-200 dark:border-tealbrand-800 bg-tealbrand-50/70 dark:bg-navy-900/80 p-3 text-[11px] text-slate-700 dark:text-slate-300 space-y-1.5">
          <p className="font-semibold text-navy-900 dark:text-tealbrand-300 flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 text-tealbrand-600 shrink-0" />
            Enable One-Click Google / Gmail OAuth Sign-In
          </p>
          <p>
            1. Create a Web OAuth Client ID in Google Cloud Console with authorized JavaScript
            origin <code className="font-mono">http://localhost:3000</code> (and your production Vercel URL).
          </p>
          <p>
            2. Add <code className="font-mono">GOOGLE_CLIENT_ID=...</code> in{" "}
            <code className="font-mono">backend/.env</code> and{" "}
            <code className="font-mono">NEXT_PUBLIC_GOOGLE_CLIENT_ID=...</code> in{" "}
            <code className="font-mono">frontend/.env.local</code>, then restart servers.
          </p>
          <p className="text-slate-500 dark:text-slate-400">
            Note: Only Gmail accounts registered by the Institute Admin can sign in (preserves RBAC security). Meanwhile, you can sign in immediately below using your registered Gmail/email &amp; password.
          </p>
        </div>
      )}
    </div>
  );
}
