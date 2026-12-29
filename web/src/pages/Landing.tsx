// The public landing page, shown at /.
// It explains what FareWay does and plays an example conversation with the trip bot.

import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  Plane,
  Receipt,
  ShieldCheck,
  Upload,
  Users,
  type LucideIcon,
} from 'lucide-react'
import Logo from '../components/Logo'
import ChatDemo from '../components/ChatDemo'
import './Landing.css'

const features: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: Plane,
    title: 'Whole-trip planning',
    text: 'Flights, hotel, rental car or rides, and getting to and from the airport, planned together from one request.',
  },
  {
    icon: Clock,
    title: 'Sensible itineraries',
    text: 'Nonstop flights and reasonable departure times come first. No 6 a.m. flights just to save a few dollars.',
  },
  {
    icon: BarChart3,
    title: 'True total cost',
    text: 'Compares full trip costs, like a hotel by the venue versus a cheaper one plus a car and parking.',
  },
  {
    icon: Upload,
    title: 'Bulk receipt upload',
    text: 'Drag in a stack of receipt photos. Each becomes a draft expense, with duplicates and blurry shots flagged.',
  },
  {
    icon: Receipt,
    title: 'Expenses that fill themselves',
    text: 'Bookings, card charges, ride receipts, and mileage land in your report with a receipt on every line.',
  },
  {
    icon: CheckCircle2,
    title: 'Simple approvals',
    text: 'Reports go to your manager and finance, who approve them or send them back with notes.',
  },
  {
    icon: Users,
    title: 'Roles for everyone',
    text: 'Travelers, travel bookers, managers, finance admins, and owners each see what they need.',
  },
  {
    icon: ShieldCheck,
    title: 'Policy built in',
    text: 'Company travel rules are checked automatically, before anything is booked or submitted.',
  },
]

const steps = [
  { title: 'Describe your trip', text: 'Tell FareWay where you need to be and when, in plain language.' },
  { title: 'Review the plan', text: 'See every leg, the total cost, and why each option was picked. Change anything.' },
  { title: 'Confirm and go', text: 'FareWay books it and starts your expense report automatically.' },
]

export default function Landing() {
  return (
    <div className="landing">
      <header className="landing-nav">
        <Logo />
        <nav className="landing-links">
          <a href="#demo">How it works</a>
          <a href="#features">Features</a>
          <Link to="/app" className="btn btn-primary">
            Open app <ArrowRight size={16} />
          </Link>
        </nav>
      </header>

      <section className="hero">
        <div className="hero-text">
          <span className="eyebrow">Travel and expenses for people on the road</span>
          <h1>
            Book the trip.
            <br />
            <span className="accent">Expense as you go.</span>
          </h1>
          <p className="hero-sub">
            FareWay plans complete business trips from a single message, then turns every booking, receipt,
            and ride into an expense report that's ready for approval.
          </p>
          <div className="hero-buttons">
            <Link to="/app" className="btn btn-primary btn-lg">
              Try the app <ArrowRight size={18} />
            </Link>
            <a href="#demo" className="btn btn-secondary btn-lg">
              See an example
            </a>
          </div>
        </div>
        <div id="demo" className="hero-demo">
          <ChatDemo />
        </div>
      </section>

      <section className="steps">
        {steps.map((s, i) => (
          <div className="step" key={s.title}>
            <span className="step-num">{i + 1}</span>
            <div>
              <h3>{s.title}</h3>
              <p className="muted">{s.text}</p>
            </div>
          </div>
        ))}
      </section>

      <section id="features" className="features-section">
        <h2>Everything a work trip needs</h2>
        <p className="muted section-sub">From the first flight search to the approved expense report.</p>
        <div className="features">
          {features.map(({ icon: Icon, title, text }) => (
            <div className="card feature" key={title}>
              <span className="icon-chip large">
                <Icon size={20} />
              </span>
              <h3>{title}</h3>
              <p className="muted">{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="cta">
        <h2>Spend less time on travel admin.</h2>
        <Link to="/app" className="btn btn-primary btn-lg">
          Open FareWay <ArrowRight size={18} />
        </Link>
      </section>

      <footer className="landing-footer">
        <Logo />
        <span className="muted small">A portfolio project by Ashcon. Bookings shown are examples.</span>
      </footer>
    </div>
  )
}
