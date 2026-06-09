import type { Metadata } from 'next';
import { AdminDashboard } from '@/components/admin/admin-dashboard';

export const metadata: Metadata = {
  title: 'MKU Admin Console',
  description: 'Review knowledge-base uploads, verification results, and audit logs.',
};

export default function AdminPage() {
  return <AdminDashboard />;
}
