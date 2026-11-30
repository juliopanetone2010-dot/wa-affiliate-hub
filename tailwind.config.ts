import type { Config } from 'tailwindcss'

export default {
  content: ['./src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        fundo: '#e8e9ec',
        lima: { DEFAULT: '#c6f432', escuro: '#365314' },
        noite: '#18181b',
        painel: '#f6f6f7',
        tinta: '#0f172a',
        apagado: '#5a6a82',
        borda: '#e1e2e6',
        esmeralda: { DEFAULT: '#10b981', escuro: '#0f9f73', claro: '#d1fae5', fundo: '#ecfdf5' },
        casa: '#0f9f73',
        mercado: '#4f5bd5',
        perfume: '#d4891c',
        alerta: '#b45309',
        perigo: '#dc2626',
      },
      fontFamily: { sans: ['var(--font-inter)', 'system-ui', 'sans-serif'], display: ['var(--font-display)', 'var(--font-inter)', 'sans-serif'] },
      boxShadow: { cartao: '0 1px 1px rgba(24,24,27,.03), 0 10px 30px -18px rgba(24,24,27,.18)' },
    },
  },
  plugins: [],
} satisfies Config
