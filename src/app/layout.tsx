import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import './globals.css'

const inter = Inter({ subsets: ['latin'] })

export const metadata: Metadata = {
  title: 'WA Affiliate Hub — Monitore, espelhe e venda nos grupos WhatsApp',
  description: 'Monitoramento de grupos, espelhamento de ofertas e links de afiliado (Mercado Livre e Amazon)',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className={inter.className}>{children}</body>
    </html>
  )
}
