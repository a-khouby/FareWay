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

export type FlaggedExpense = Pick<ExpenseRow, 'id' | 'merchant' | 'amount_cents' | 'date' | 'category'> & {
  findings: {
    issue_type: string
    message: string
    possible_meal_total_cents: number | null
    actual_cents: number | null
    limit_cents: number | null
  }[]
}

export type Metrics = { precision: number | null; recall: number | null; f1: number | null }

export type Preferences = {
  seat: 'window' | 'aisle' | 'no_preference'
  exit_row: boolean
  avoid_middle: boolean
  cabin_position: 'front' | 'any'
}

export type TravelPrograms = {
  known_traveler: { last4: string } | null
  has_clear: boolean
  frequent_flyer: { id: number; program: string; program_name: string; last4: string }[]
  programs: Record<string, string>
}

export type Draft = {
  id: number
  source: 'photo' | 'spreadsheet'
  original_name: string
  has_photo: boolean
  file_type: string | null
  flags: string[]
  flag_note: string
  merchant: string
  date: string | null
  amount_cents: number | null
  category: string
  city: string
  memo: string
}

export type UploadResult = { drafts: Draft[]; skipped: string[]; ai_reading: boolean }

export type ConfirmDraft = {
  merchant: string
  date: string
  amount_cents: number
  category: string
  city: string
  memo: string
}

// Upload files with a readable error message if the API says no.
async function sendFiles<T>(path: string, form: FormData): Promise<T> {
  const res = await fetch(path, { method: 'POST', body: form })
  if (!res.ok) {
    let detail = `Upload failed (${res.status})`
    try {
      const data = await res.json()
      detail = typeof data.detail === 'string' ? data.detail : detail
    } catch {
      /* keep the default message */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export type TripStop = { city: string; meeting_date: string; note?: string }
export type TripRequestBody = { home: string; stops: TripStop[]; return_date: string | null }
export type PlanItem = { kind: string; label: string; detail: string; price_cents: number; more: [string, string][] }
export type PlanLeg = {
  offer_id: string | null
  label: string
  day: string
  flight: string
  fare_cents: number
  currency: string
  seat: string
}
export type TripPlan = {
  items: PlanItem[]
  total_cents: number
  notes: string[]
  fare_type: string
  flight_source: string
  currency_note: string
  bookable: boolean
  legs: PlanLeg[]
  preferences: { seat: string; exit_row: boolean; avoid_middle: boolean; loyalty_airlines: string[] }
}
export type Booking = { booking_reference: string; route: string; day: string; airline: string; amount_cents: number; currency: string }
export type Profile = {
  complete: boolean
  title: string
  given_name: string
  family_name: string
  gender: string
  email: string
  phone_last4: string
  born_on_saved: boolean
}
export type ProfileIn = {
  title: string
  given_name: string
  family_name: string
  gender: string
  born_on: string
  phone_number: string
  email: string
}
export type TripParse = { request: TripRequestBody | null; unsupported_cities: string[]; message: string }

export type AIStatus = { enabled: boolean; model: string | null }

export type AIReview = {
  expense_id: number
  verdict: 'likely_business' | 'likely_personal' | 'needs_more_info'
  confidence: 'low' | 'medium' | 'high'
  reason: string
  model: string
  cached: boolean
}

// POST with a readable error message from the API when something goes wrong.
async function postJson<T>(path: string, method = 'POST', body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const data = await res.json()
      detail = Array.isArray(data.detail)
        ? String(data.detail[0]?.msg ?? detail).replace(/^Value error, /, '')
        : (data.detail ?? detail)
    } catch {
      /* keep the default message */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  preferences: () => getJson<Preferences & { traveler: string }>('/api/preferences'),
  savePreferences: (prefs: Preferences) =>
    postJson<Preferences & { traveler: string }>('/api/preferences', 'PUT', prefs),
  travelPrograms: () => getJson<TravelPrograms>('/api/travel-programs'),
  saveKnownTraveler: (number: string) =>
    postJson<TravelPrograms>('/api/travel-programs/known-traveler', 'PUT', { number }),
  removeKnownTraveler: () => postJson<TravelPrograms>('/api/travel-programs/known-traveler', 'DELETE'),
  setClear: (enabled: boolean) => postJson<TravelPrograms>('/api/travel-programs/clear', 'PUT', { enabled }),
  addFrequentFlyer: (program: string, number: string) =>
    postJson<TravelPrograms>('/api/travel-programs/frequent-flyer', 'POST', { program, number }),
  removeFrequentFlyer: (id: number) =>
    postJson<TravelPrograms>(`/api/travel-programs/frequent-flyer/${id}`, 'DELETE'),
  drafts: () => getJson<Draft[]>('/api/drafts'),
  uploadPhotos: (photos: File[]) => {
    const form = new FormData()
    photos.forEach((p) => form.append('photos', p))
    return sendFiles<UploadResult>('/api/drafts/photos', form)
  },
  uploadSpreadsheet: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return sendFiles<UploadResult>('/api/drafts/spreadsheet', form)
  },
  confirmDraft: (id: number, body: ConfirmDraft) =>
    postJson<{ expense_id: number; trip_id: number | null }>(`/api/drafts/${id}/confirm`, 'POST', body),
  discardDraft: (id: number) => postJson<{ discarded: number }>(`/api/drafts/${id}`, 'DELETE'),
  tripSetup: () =>
    getJson<{ cities: string[]; airports: Record<string, string>; ai_reading: boolean; live_flights: boolean }>('/api/trips/setup'),
  bookTrip: (request: TripRequestBody, legs: { offer_id: string; fare_cents: number }[]) =>
    postJson<{ trip_id: number; bookings: Booking[] }>('/api/trips/book', 'POST', { request, legs, confirm: true }),
  profile: () => getJson<Profile>('/api/profile'),
  saveProfile: (p: ProfileIn) => postJson<Profile>('/api/profile', 'PUT', p),
  parseTrip: (text: string, today: string) => postJson<TripParse>('/api/trips/parse', 'POST', { text, today }),
  planTrip: (request: TripRequestBody, fare_type: string) =>
    postJson<TripPlan>('/api/trips/plan', 'POST', { request, fare_type }),
  aiStatus: () => getJson<AIStatus>('/api/ai/status'),
  aiReview: (expenseId: number) => postJson<AIReview>(`/api/expenses/${expenseId}/ai-review`),
  flagged: (limit: number, offset: number) =>
    getJson<FlaggedExpense[]>(`/api/expenses/flagged?limit=${limit}&offset=${offset}`),
  scorecard: () => getJson<{ overall: Metrics }>('/api/scorecard'),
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
