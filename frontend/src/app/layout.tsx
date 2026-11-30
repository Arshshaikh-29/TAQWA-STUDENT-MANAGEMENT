import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider, ThemeProvider } from "@/lib/auth-context";
import { ToastProvider } from "@/components/ui/primitives";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "Taqwa Education Hub | Smart Institute Management System",
  description:
    "Comprehensive Institute Management Platform for Taqwa Education Hub, Mumbra, Maharashtra — Std 5th to 12th across Maharashtra State Board, CBSE, and ICSE.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={inter.variable}>
      <body className="font-sans min-h-screen">
        <ThemeProvider>
          <AuthProvider>
            <ToastProvider>{children}</ToastProvider>
          </AuthProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
