// Everything the web app asks the API for lives here, with the shape of each answer.

export type Summary = {
  company: string
  year: number
  total_cents: number
  trip_count: number
  expense_count: number
  traveler_count: number
  by_category: { category: string; amount_cents: number }[]
  by_month: { month: number; amount_cents: number }[]
}

export type ExpenseRow = {
  id: number
  date: string
  employee: string
  merchant: string
  category: string
  city: string
  amount_cents: number
  has_receipt: boolean
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) throw new Error(`${path} returned ${res.status}`)
  return res.json() as Promise<T>
}

export const api = {
  summary: (year = 2026) => getJson<Summary>(`/api/summary?year=${year}`),
  expenses: (limit = 12) => getJson<ExpenseRow[]>(`/api/expenses?limit=${limit}`),
}

// Money is stored in cents; this turns 123456 into "$1,234.56" (or "$1,235" when short).
export function money(cents: number, short = false): string {
  return (cents / 100).toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: short ? 0 : 2,
    minimumFractionDigits: short ? 0 : 2,
  })
}

export const CATEGORY_LABELS: Record<string, string> = {
  airfare: 'Airfare',
  lodging: 'Hotels',
  ground: 'Rides',
  meals: 'Meals',
  client_entertainment: 'Client entertainment',
  car_rental: 'Car rentals',
  other: 'Other',
}
