import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/AppShell";
import { brand } from "@/lib/brand";

export const metadata: Metadata = {
  title: `${brand.name} ${brand.product}`,
  description: brand.description,
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-canvas text-ink flex min-h-screen">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
