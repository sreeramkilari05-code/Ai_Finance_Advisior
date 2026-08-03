import "./globals.css";
import type { Metadata } from "next";
export const metadata: Metadata = { title: "Ledgerly | Personal Finance", description: "A clearer view of your money." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
