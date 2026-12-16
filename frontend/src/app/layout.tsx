
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RepoSage — Codebase Intelligence",
  description:
    "Understand, explore, and analyze any public GitHub repository with AI-powered code intelligence.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
