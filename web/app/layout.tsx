import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'MKU Support Hub',
  description: 'Mount Kenya University AI support portal.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="font-body antialiased">{children}</body>
    </html>
  );
}
