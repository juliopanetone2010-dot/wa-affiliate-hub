import type { Metadata } from 'next'
import { Inter, Space_Grotesk } from 'next/font/google'
import './globals.css'
import type { Viewport } from 'next'

export const viewport: Viewport = { themeColor: '#10b981' }

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' })
const display = Space_Grotesk({ subsets: ['latin'], variable: '--font-display', weight: ['500', '600', '700'] })

export const metadata: Metadata = {
  manifest: '/manifest.webmanifest',
  appleWebApp: { capable: true, title: 'Conferidos', statusBarStyle: 'default' },
  icons: { icon: '/icons/icone-192.png', apple: '/icons/apple-touch-icon.png' },
  title: 'Conferidos · Central dos grupos',
  description: 'Painel dos grupos de ofertas do Conferidos',
  robots: { index: false, follow: false },
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" className={`${inter.variable} ${display.variable}`}>
      <body className="font-sans">{children}</body>
    </html>
  )
}
