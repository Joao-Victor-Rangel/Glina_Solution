import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { Shell } from '../components/shell';
import '@fontsource-variable/archivo/wdth.css';
import './globals.css';

export const metadata: Metadata = {
  title: { default: 'Glina Nexus', template: '%s | Glina Nexus' },
  description: 'Cotas e câmbio de teste com regras verificáveis e explicações em português.',
};

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="pt-BR"><body><Shell>{children}</Shell></body></html>;
}
