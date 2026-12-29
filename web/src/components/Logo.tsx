import { Plane } from 'lucide-react'

// The FareWay logo, used on every page.
export default function Logo() {
  return (
    <span className="logo">
      <span className="logo-mark">
        <Plane size={16} strokeWidth={2.5} />
      </span>
      Fare<span className="logo-accent">Way</span>
    </span>
  )
}
