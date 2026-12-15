import type { Metadata } from "next";
import { Montserrat, Open_Sans } from "next/font/google";

import { cn } from "@/lib/utils";

import "./globals.css";

const openSans = Open_Sans({ subsets: ["latin"], variable: "--font-sans" });
const montserrat = Montserrat({
  subsets: ["latin"],
  weight: ["600", "700", "800"],
  variable: "--font-heading",
});

export const metadata: Metadata = {
  title: { default: "Neuro AI", template: "%s | Neuro AI" },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={cn("font-sans antialiased", openSans.variable, montserrat.variable)}>
      <body>
        {children}
      </body>
    </html>
  );
}
