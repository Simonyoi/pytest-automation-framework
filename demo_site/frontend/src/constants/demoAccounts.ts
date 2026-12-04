/**
 * Fixed test accounts (must match backend/app/seed.py and docs/test-data.md).
 *
 * Kept out of the JSX so the login hint cannot drift from the seeded users.
 */
export const DEMO_ACCOUNTS = [
  { email: 'admin@test.com', password: 'Admin@123', role: 'ADMIN' },
  { email: 'operator@test.com', password: 'Operator@123', role: 'OPERATOR' },
  { email: 'viewer@test.com', password: 'Viewer@123', role: 'VIEWER' },
] as const
