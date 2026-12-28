import { useEffect, useLayoutEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import "./App.css";

gsap.registerPlugin(ScrollTrigger);

const API_BASE = "http://127.0.0.1:8000";
const STORAGE_KEY = "findit_user";

const reduceMotion = () =>
  typeof window !== "undefined" &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const formatSeen = (value) => {
  const d = new Date(value);
  if (!value || Number.isNaN(d.getTime())) return value || "";
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
};

// ───────────── Logo ─────────────
function Logo({ size = 34 }) {
  return (
    <span className="brand brand-light">
      <svg width={size} height={size} viewBox="0 0 48 48" role="img" aria-label="FindIt AI logo">
        <rect width="48" height="48" rx="12" fill="#0b1622" stroke="#2a3d52" />
        <g fill="none" stroke="#0d7a85" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
          <path className="logo-corner" d="M8 15V10a2 2 0 0 1 2-2h5" />
          <path className="logo-corner" d="M33 8h5a2 2 0 0 1 2 2v5" />
          <path className="logo-corner" d="M8 33v5a2 2 0 0 0 2 2h5" />
        </g>
        <circle cx="22" cy="22" r="10.5" fill="none" stroke="#5fd0d9" strokeWidth="3.5" />
        <line x1="30" y1="30" x2="39" y2="39" stroke="#5fd0d9" strokeWidth="4.5" strokeLinecap="round" />
        <g className="logo-pin">
          <path d="M22 28c-3-3.2-4.6-5.4-4.6-7.6a4.6 4.6 0 0 1 9.2 0c0 2.2-1.6 4.4-4.6 7.6z" fill="#5fd0d9" />
          <circle cx="22" cy="20.4" r="1.9" fill="#0b1622" />
        </g>
      </svg>
      <span className="brand-name">
        FindIt <span className="brand-ai">AI</span>
      </span>
    </span>
  );
}

// ───────────── Footer ─────────────
function Footer() {
  const svgProps = {
    width: 26,
    height: 26,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": "true",
  };

  const items = [
    {
      title: "Find",
      text: "Last location, time and snapshot",
      icon: (
        <svg {...svgProps}>
          <circle cx="11" cy="11" r="7" />
          <line x1="21" y1="21" x2="16.65" y2="16.65" />
          <path d="M11 8.2a2.2 2.2 0 0 1 2.2 2.2c0 1.2-2.2 3.4-2.2 3.4s-2.2-2.2-2.2-3.4A2.2 2.2 0 0 1 11 8.2z" />
        </svg>
      ),
    },
    {
      title: "Get alerted",
      text: "Email when an item goes missing",
      icon: (
        <svg {...svgProps}>
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
      ),
    },
    {
      title: "Stay secure",
      text: "One-time code, no password",
      icon: (
        <svg {...svgProps}>
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <polyline points="9 12 11 14 15 10" />
        </svg>
      ),
    },
  ];

  return (
    <footer className="site-footer">
      <div className="container-xl">
        <div className="row g-4 justify-content-center text-center">
          {items.map((it) => (
            <div className="col-12 col-sm-4 footer-item" key={it.title}>
              <span className="footer-icon">{it.icon}</span>
              <div className="fw-semibold text-white">{it.title}</div>
              <div className="small footer-text">{it.text}</div>
            </div>
          ))}
        </div>
        <hr className="footer-rule" />
        <div className="text-center small footer-text">
          © {new Date().getFullYear()} FindIt AI · Real-time object tracking and lost-item alerts
        </div>
      </div>
    </footer>
  );
}

// ───────────── Logo bar ─────────────
function LogoBar({ children, left }) {
  return (
    <header className="logo-bar">
      <div className="logo-bar-inner container-xl">
        <div className="logo-bar-side justify-content-start">{left}</div>
        <div className="logo-bar-center d-flex justify-content-center">
          <Logo />
        </div>
        <div className="logo-bar-side justify-content-end">{children}</div>
      </div>
    </header>
  );
}

// ───────────── Animated number ─────────────
function CountUp({ value }) {
  const ref = useRef(null);
  const prev = useRef(0);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (reduceMotion()) {
      el.textContent = value;
      prev.current = value;
      return;
    }
    const obj = { v: prev.current };
    el.textContent = Math.round(obj.v);
    prev.current = value;
    const tween = gsap.to(obj, {
      v: value,
      duration: 0.9,
      ease: "power2.out",
      onUpdate: () => {
        el.textContent = Math.round(obj.v);
      },
    });
    return () => tween.kill();
  }, [value]);

  return <span ref={ref}>{value}</span>;
}

export default function App() {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  // Sign up & OTP states
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [authMsg, setAuthMsg] = useState("");
  const [authError, setAuthError] = useState("");
  const [authLoading, setAuthLoading] = useState(false);

  // Dashboard states
  const [query, setQuery] = useState("");
  const [searchResult, setSearchResult] = useState(null);
  const [searchError, setSearchError] = useState("");
  const [searching, setSearching] = useState(false);
  const [recent, setRecent] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [online, setOnline] = useState(true);
  const [loaded, setLoaded] = useState(false);

  const rootRef = useRef(null);
  const prevOtpSent = useRef(otpSent);

  async function handleSendOtp(e) {
    e.preventDefault();
    setAuthError("");
    setAuthMsg("");
    setAuthLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/signup-send-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName, email }),
      });
      const data = await res.json();
      if (!res.ok) {
        setAuthError(data.detail || "Could not send OTP");
        return;
      }
      setEmail(data.email);
      setOtpSent(true);
      setAuthMsg(`OTP sent to ${data.email}. Check your inbox (or backend terminal).`);
    } catch {
      setAuthError("Cannot connect to backend on port 8000. Make sure uvicorn is running.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleVerifyOtp(e) {
    e.preventDefault();
    setAuthError("");
    setAuthMsg("");
    setAuthLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/verify-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, otp }),
      });
      const data = await res.json();
      if (!res.ok) {
        setAuthError(data.detail || "OTP verification failed");
        return;
      }

      const sessionUser = {
        user_id: data.user_id,
        full_name: data.full_name,
        email: data.email,
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessionUser));
      setUser(sessionUser);
      setOtp("");
      setOtpSent(false);
    } catch {
      setAuthError("Cannot connect to backend on port 8000.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleLogout() {
    try {
      await fetch(`${API_BASE}/auth/logout`, { method: "POST" });
    } catch {
      // Ignore network errors on logout
    }
    localStorage.removeItem(STORAGE_KEY);
    setUser(null);

    // Clear the sign-up form so old values don't stay in the text fields
    setFullName("");
    setEmail("");
    setOtp("");
    setOtpSent(false);
    setAuthMsg("");
    setAuthError("");

    // Clear dashboard state
    setQuery("");
    setSearchResult(null);
    setSearchError("");
    setRecent([]);
    setAlerts([]);
    setLoaded(false);
  }

  async function loadDashboardData(activeUserId) {
    try {
      const [recentRes, alertsRes] = await Promise.all([
        fetch(`${API_BASE}/detections/recent?limit=12&user_id=${activeUserId}`),
        fetch(`${API_BASE}/alerts/lost`),
      ]);
      const recentData = await recentRes.json();
      const alertsData = await alertsRes.json();
      setRecent(recentData.items || []);
      setAlerts(alertsData.alerts || []);
      setOnline(true);
    } catch {
      // Keep existing state if backend is momentarily reloading
      setOnline(false);
    } finally {
      setLoaded(true);
    }
  }

  async function handleSearch(e) {
    e.preventDefault();
    if (!user) return;
    setSearchError("");
    setSearchResult(null);
    const trimmed = query.trim();
    if (!trimmed) return;

    setSearching(true);
    try {
      const res = await fetch(
        `${API_BASE}/search?name=${encodeURIComponent(trimmed)}&user_id=${user.user_id}`
      );
      const data = await res.json();
      if (!res.ok) {
        setSearchError(data.detail || "Item not found");
        return;
      }
      setSearchResult(data);
    } catch {
      setSearchError("Could not reach backend API on port 8000");
    } finally {
      setSearching(false);
    }
  }

  // Data polling
  useEffect(() => {
    if (!user) return;
    loadDashboardData(user.user_id);
    const timer = setInterval(() => loadDashboardData(user.user_id), 4000);
    return () => clearInterval(timer);
  }, [user]);

  // ───────────── GSAP: screen intro (runs on load, login and logout) ─────────────
  useLayoutEffect(() => {
    if (reduceMotion()) return;
    const ctx = gsap.context(() => {
      const tl = gsap.timeline({ defaults: { ease: "power3.out" } });

      // Logo bar + animated logo mark
      tl.from(".logo-bar", { yPercent: -100, duration: 0.6 })
        .from(".logo-corner", { opacity: 0, scale: 0.6, svgOrigin: "24 24", stagger: 0.08, duration: 0.4 }, "-=0.3")
        .from(".logo-pin", { scale: 0, svgOrigin: "22 22", duration: 0.6, ease: "back.out(2.5)" }, "-=0.3")
        .from(".brand-name", { opacity: 0, x: -10, duration: 0.4 }, "-=0.4");

      // Gentle idle float on the pin
      gsap.to(".logo-pin", { y: -1.2, duration: 1.3, repeat: -1, yoyo: true, ease: "sine.inOut", delay: 1.2 });

      if (!user) {
        tl.from(".auth-anim", { y: 24, opacity: 0, stagger: 0.12, duration: 0.6 }, "-=0.2")
          .from(".auth-card", { y: 36, opacity: 0, scale: 0.96, duration: 0.7 }, "-=0.45");
      } else {
        tl.from(".stat-card", { y: 26, opacity: 0, stagger: 0.1, duration: 0.5 }, "-=0.2")
          .from(".finder-panel", { y: 30, opacity: 0, duration: 0.6 }, "-=0.3")
          .from(".finder-anim", { y: 16, opacity: 0, stagger: 0.1, duration: 0.5 }, "-=0.4");

        // Panels below the fold reveal as you scroll to them
        gsap.utils.toArray(".reveal").forEach((el) => {
          gsap.from(el, {
            y: 36,
            opacity: 0,
            duration: 0.7,
            ease: "power3.out",
            scrollTrigger: { trigger: el, start: "top 92%", once: true },
          });
        });
      }

      // Footer icons
      gsap.from(".footer-item", {
        y: 24,
        opacity: 0,
        stagger: 0.12,
        duration: 0.6,
        ease: "power3.out",
        scrollTrigger: { trigger: ".site-footer", start: "top 98%", once: true },
      });
    }, rootRef);

    return () => ctx.revert();
  }, [user]);

  // ───────────── GSAP: slide between sign-up step 1 and step 2 ─────────────
  useLayoutEffect(() => {
    if (prevOtpSent.current === otpSent) return;
    prevOtpSent.current = otpSent;
    if (user || reduceMotion()) return;
    gsap.fromTo(
      ".auth-form",
      { x: otpSent ? 40 : -40, opacity: 0 },
      { x: 0, opacity: 1, duration: 0.45, ease: "power2.out", clearProps: "transform" }
    );
    gsap.fromTo(
      ".step-pill.is-active",
      { scale: 0.6 },
      { scale: 1, duration: 0.5, ease: "back.out(3)", clearProps: "transform" }
    );
  }, [otpSent, user]);

  // ───────────── GSAP: auth messages ─────────────
  useLayoutEffect(() => {
    if (!authError || reduceMotion()) return;
    gsap.fromTo(".auth-alert-error", { x: -12 }, { x: 0, duration: 0.7, ease: "elastic.out(1, 0.3)", clearProps: "transform" });
  }, [authError]);

  useLayoutEffect(() => {
    if (!authMsg || reduceMotion()) return;
    gsap.from(".auth-alert-ok", { y: -10, opacity: 0, duration: 0.4, ease: "power2.out" });
  }, [authMsg]);

  // ───────────── GSAP: search result + errors ─────────────
  useLayoutEffect(() => {
    if (!searchResult || reduceMotion()) return;
    const pct = (searchResult.confidence * 100).toFixed(1);
    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });
    tl.from(".result-box", { y: 24, opacity: 0, scale: 0.97, duration: 0.5 })
      .from(".result-img", { scale: 0.8, opacity: 0, duration: 0.5, ease: "back.out(1.6)" }, "-=0.3")
      .from(".facts > div", { y: 12, opacity: 0, stagger: 0.07, duration: 0.35 }, "-=0.3")
      .fromTo(".result-box .progress-bar", { width: "0%" }, { width: `${pct}%`, duration: 0.9, ease: "power2.out" }, "-=0.2");
  }, [searchResult]);

  useLayoutEffect(() => {
    if (!searchError || reduceMotion()) return;
    gsap.fromTo(".search-alert", { x: -12 }, { x: 0, duration: 0.7, ease: "elastic.out(1, 0.3)", clearProps: "transform" });
  }, [searchError]);

  // ───────────── GSAP: animate only NEW cards/alerts as polling brings them in ─────────────
  useLayoutEffect(() => {
    const root = rootRef.current;
    if (!user || !root) return;
    const fresh = Array.from(
      root.querySelectorAll(".det-card:not([data-in]), .alert-card:not([data-in])")
    );
    if (!fresh.length) return;
    fresh.forEach((el) => el.setAttribute("data-in", "1"));
    if (reduceMotion()) return;

    gsap.from(fresh, {
      y: 24,
      opacity: 0,
      scale: 0.94,
      duration: 0.5,
      stagger: 0.05,
      ease: "back.out(1.4)",
      clearProps: "transform,opacity",
    });

    const icons = fresh.filter((el) => el.matches(".alert-card")).map((el) => el.querySelector(".alert-icon"));
    if (icons.length) {
      gsap.fromTo(icons, { rotation: -14 }, { rotation: 0, duration: 0.9, delay: 0.3, ease: "elastic.out(1, 0.3)" });
    }
    ScrollTrigger.refresh();
  }, [recent, alerts, user]);

  const initials = (user?.full_name || "")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

  // ───────────── Screen 1: Sign up + OTP verification ─────────────
  if (!user) {
    return (
      <div className="page" ref={rootRef}>
        <LogoBar>
          <span className="small text-white-50 d-none d-sm-inline">Secure sign in</span>
        </LogoBar>

        <main className="auth-main">
          <div className="text-center mb-4 px-3">
            <h1 className="auth-headline auth-anim">Know where everything was last seen</h1>
            <p className="text-secondary mx-auto mb-0 hero-copy auth-anim">
              FindIt AI watches your cameras, remembers every object, and alerts you the
              moment something is left behind.
            </p>
          </div>

          <div className="auth-card card" data-bs-theme="dark">
            <div className="card-body p-4 p-md-5">
              <h2 className="h4 fw-bold text-center mb-1">
                {otpSent ? "Check your email" : "Create your account"}
              </h2>
              <p className="text-secondary text-center mb-4">
                {otpSent
                  ? "Enter the 6-digit code we sent to finish signing in."
                  : "Verify your email with a one-time code to receive lost-item alerts."}
              </p>

              <div className="d-flex align-items-center justify-content-center gap-2 mb-4 small">
                <span className={`step-pill ${!otpSent ? "is-active" : "is-done"}`}>
                  {otpSent ? <i className="bi bi-check-lg" /> : "1"}
                </span>
                <span className={!otpSent ? "fw-semibold" : "text-secondary"}>Your details</span>
                <span className="step-line" />
                <span className={`step-pill ${otpSent ? "is-active" : ""}`}>2</span>
                <span className={otpSent ? "fw-semibold" : "text-secondary"}>Verify</span>
              </div>

              {authError && (
                <div className="alert alert-danger auth-alert-error d-flex align-items-start gap-2 py-2" role="alert">
                  <i className="bi bi-exclamation-triangle-fill mt-1" />
                  <div>{authError}</div>
                </div>
              )}
              {authMsg && (
                <div className="alert alert-success auth-alert-ok d-flex align-items-start gap-2 py-2" role="status">
                  <i className="bi bi-check-circle-fill mt-1" />
                  <div>{authMsg}</div>
                </div>
              )}

              {!otpSent ? (
                <form onSubmit={handleSendOtp} className="auth-form vstack gap-3">
                  <div>
                    <label htmlFor="fullName" className="form-label fw-semibold small">Full name</label>
                    <input id="fullName" type="text" className="form-control form-control-lg"
                      placeholder="Enter your full name"
                      value={fullName} onChange={(e) => setFullName(e.target.value)}
                      autoComplete="name" required />
                  </div>
                  <div>
                    <label htmlFor="email" className="form-label fw-semibold small">Email address</label>
                    <input id="email" type="email" className="form-control form-control-lg"
                      placeholder="you@example.com"
                      value={email} onChange={(e) => setEmail(e.target.value)}
                      autoComplete="email" required />
                  </div>
                  <button type="submit" className="btn btn-brand btn-lg" disabled={authLoading}>
                    {authLoading ? (<><span className="spinner-border spinner-border-sm me-2" aria-hidden="true" />Sending code…</>) : "Send code"}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleVerifyOtp} className="auth-form vstack gap-3">
                  <div>
                    <label htmlFor="otp" className="form-label fw-semibold small">
                      6-digit code sent to {email}
                    </label>
                    <input id="otp" type="text" inputMode="numeric" maxLength={6}
                      className="form-control form-control-lg otp-input text-center"
                      placeholder="000000"
                      value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                      autoComplete="one-time-code" required />
                  </div>
                  <button type="submit" className="btn btn-brand btn-lg" disabled={authLoading}>
                    {authLoading ? (<><span className="spinner-border spinner-border-sm me-2" aria-hidden="true" />Verifying…</>) : "Verify and continue"}
                  </button>
                  <button type="button" className="btn btn-outline-light"
                    onClick={() => { setOtpSent(false); setOtp(""); setAuthMsg(""); setAuthError(""); }}>
                    <i className="bi bi-arrow-left me-1" />Use a different email
                  </button>
                </form>
              )}
            </div>
          </div>
        </main>

        <Footer />
      </div>
    );
  }

  // ───────────── Screen 2: Dashboard ─────────────
  return (
    <div className="page" ref={rootRef}>
      <LogoBar
        left={
          <span className={`status ${online ? "is-online" : "is-offline"} d-none d-md-flex`}>
            <span className="status-dot" />
            {online ? "Backend connected" : "Backend offline"}
          </span>
        }
      >
        <div className="dropdown">
          <button className="btn btn-user dropdown-toggle d-flex align-items-center gap-2"
            type="button" data-bs-toggle="dropdown" aria-expanded="false">
            <span className="avatar">{initials || "U"}</span>
            <span className="d-none d-md-inline">{user.full_name}</span>
          </button>
          <ul className="dropdown-menu dropdown-menu-end shadow-sm">
            <li className="px-3 py-2">
              <div className="fw-semibold">{user.full_name}</div>
              <div className="small text-secondary">{user.email}</div>
              <div className="small text-secondary">User ID #{user.user_id}</div>
            </li>
            <li><hr className="dropdown-divider" /></li>
            <li>
              <button className="dropdown-item text-danger" onClick={handleLogout}>
                <i className="bi bi-box-arrow-right me-2" />Sign out
              </button>
            </li>
          </ul>
        </div>
      </LogoBar>

      <main className="container-xl content">
        {!online && (
          <div className="alert alert-warning d-flex align-items-center gap-2" role="alert">
            <i className="bi bi-wifi-off fs-5" />
            <div>Can't reach the backend on port 8000. Showing the last data we received.</div>
          </div>
        )}

        {/* Summary stats */}
        <div className="row g-3 mb-4">
          <div className="col-12 col-md-4">
            <div className="stat-card">
              <span className="stat-icon"><i className="bi bi-camera-video" /></span>
              <div>
                <div className="stat-value"><CountUp value={recent.length} /></div>
                <div className="stat-label">Recent detections</div>
              </div>
            </div>
          </div>
          <div className="col-12 col-md-4">
            <div className="stat-card">
              <span className={`stat-icon ${alerts.length ? "is-danger" : ""}`}><i className="bi bi-bell" /></span>
              <div>
                <div className="stat-value"><CountUp value={alerts.length} /></div>
                <div className="stat-label">Missing item alerts</div>
              </div>
            </div>
          </div>
          <div className="col-12 col-md-4">
            <div className="stat-card">
              <span className={`stat-icon ${online ? "is-ok" : "is-danger"}`}>
                <i className={`bi ${online ? "bi-hdd-network" : "bi-wifi-off"}`} />
              </span>
              <div>
                <div className="stat-value stat-value-sm">{online ? "Online" : "Offline"}</div>
                <div className="stat-label">Backend status</div>
              </div>
            </div>
          </div>
        </div>

        {/* Finder */}
        <section className="card panel finder-panel mb-4">
          <div className="card-body p-4 p-lg-5 text-center">
            <h1 className="finder-title finder-anim">Where did I last see it?</h1>
            <p className="text-secondary mx-auto hero-copy mb-0 finder-anim">
              Search for an object your cameras have detected, such as a cell phone, backpack or cup.
            </p>

            <form onSubmit={handleSearch} className="search-form mx-auto finder-anim">
              <div className="input-group input-group-lg">
                <span className="input-group-text bg-white">
                  <i className="bi bi-search text-secondary" />
                </span>
                <input type="text" className="form-control"
                  placeholder="e.g. person, cup, cell phone, backpack"
                  aria-label="Search item" value={query}
                  onChange={(e) => setQuery(e.target.value)} />
                <button type="submit" className="btn btn-brand" disabled={searching}>
                  {searching ? <span className="spinner-border spinner-border-sm" aria-label="Searching" /> : "Find last seen"}
                </button>
              </div>
              <button type="button" className="btn btn-outline-secondary btn-sm mt-3"
                onClick={() => loadDashboardData(user.user_id)}>
                <i className="bi bi-arrow-clockwise me-1" />Refresh dashboard
              </button>
            </form>

            {searchError && (
              <div className="alert alert-danger search-alert d-flex align-items-center gap-2 text-start mt-3 mb-0 mx-auto search-form" role="alert">
                <i className="bi bi-exclamation-triangle-fill" />
                <div>{searchError}</div>
              </div>
            )}

            {searchResult && (
              <div className="result-box mx-auto mt-4 text-start">
                <div className="row g-4 align-items-center">
                  <div className="col-12 col-sm-auto text-center">
                    {searchResult.snapshot_url ? (
                      <img className="result-img"
                        src={`${API_BASE}${searchResult.snapshot_url}`} alt={searchResult.object_name} />
                    ) : (
                      <div className="result-img result-noimg">No snapshot</div>
                    )}
                  </div>
                  <div className="col">
                    <div className="d-flex align-items-center gap-2 flex-wrap mb-3">
                      <h2 className="result-title mb-0">{searchResult.object_name}</h2>
                      <span className="badge text-bg-light border">Detection #{searchResult.detection_id}</span>
                    </div>

                    <dl className="facts row g-3 mb-3">
                      <div className="col-6"><dt>Last seen</dt><dd>{searchResult.last_seen}</dd></div>
                      <div className="col-6"><dt>Camera</dt><dd>{searchResult.camera_name}</dd></div>
                      <div className="col-6"><dt>Location</dt><dd>{searchResult.location_label}</dd></div>
                      <div className="col-6"><dt>Track ID</dt><dd>#{searchResult.track_id}</dd></div>
                    </dl>

                    <div className="d-flex justify-content-between small text-secondary mb-1">
                      <span>Detection confidence</span>
                      <strong className="text-body">{(searchResult.confidence * 100).toFixed(1)}%</strong>
                    </div>
                    <div className="progress" role="progressbar"
                      aria-valuenow={Math.round(searchResult.confidence * 100)} aria-valuemin="0" aria-valuemax="100">
                      <div className="progress-bar bg-brand"
                        style={{ width: `${(searchResult.confidence * 100).toFixed(1)}%` }} />
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </section>

        {/* Alerts */}
        <section className="card panel reveal mb-4">
          <div className="card-body p-4">
            <div className="section-head">
              <h2 className="panel-title mb-0">Missing item alerts</h2>
              <span className={`badge rounded-pill ${alerts.length ? "text-bg-danger" : "text-bg-secondary"}`}>
                {alerts.length}
              </span>
            </div>
            <p className="text-secondary small text-center mb-3">
              Raised when an item is gone for 6.5 seconds or more.
            </p>

            {!loaded ? (
              <div className="row g-3 placeholder-glow">
                {[0, 1].map((i) => (
                  <div className="col-12 col-lg-6" key={i}>
                    <span className="placeholder col-12 rounded" style={{ height: 84 }} />
                  </div>
                ))}
              </div>
            ) : alerts.length === 0 ? (
              <div className="alert alert-success d-flex align-items-center justify-content-center gap-2 mb-0" role="status">
                <i className="bi bi-check-circle-fill" />
                <div>All items accounted for. Alerts will appear here as soon as something goes missing.</div>
              </div>
            ) : (
              <div className="row g-3">
                {alerts.map((a) => (
                  <div className="col-12 col-lg-6" key={a.id}>
                    <div className="alert alert-card d-flex align-items-center gap-3 mb-0 h-100" role="alert">
                      <i className="alert-icon bi bi-exclamation-octagon-fill fs-3 flex-shrink-0" />
                      <div className="flex-grow-1 min-w-0">
                        <h3 className="alert-heading h6 text-capitalize mb-1">
                          {a.object_name} missing for {a.missing_seconds}s
                        </h3>
                        <div className="small">
                          Item #{a.item_id || a.track_id} · Last seen {a.last_seen}
                        </div>
                        <div className="small">Alerted {a.alerted_at}</div>
                        <span className={`badge mt-2 ${a.email_sent ? "text-bg-success" : "text-bg-secondary"}`}>
                          <i className={`bi ${a.email_sent ? "bi-envelope-check" : "bi-terminal"} me-1`} />
                          {a.email_sent ? "Email sent" : "Console only"}
                        </span>
                      </div>
                      {a.snapshot_url && (
                        <img className="thumb-sm" src={`${API_BASE}${a.snapshot_url}`} alt={a.object_name} />
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Recent detections */}
        <section className="card panel reveal">
          <div className="card-body p-4">
            <div className="section-head mb-3">
              <h2 className="panel-title mb-0">Recent detections</h2>
              <span className="badge rounded-pill text-bg-light border">{recent.length}</span>
            </div>

            {!loaded ? (
              <div className="row g-3 placeholder-glow">
                {[0, 1, 2, 3, 4, 5].map((i) => (
                  <div className="col-6 col-md-4 col-lg-3 col-xl-2" key={i}>
                    <span className="placeholder col-12 rounded" style={{ height: 170 }} />
                  </div>
                ))}
              </div>
            ) : recent.length === 0 ? (
              <div className="alert alert-info d-flex align-items-center justify-content-center gap-2 mb-0" role="status">
                <i className="bi bi-camera-video" />
                <div>No detections yet. Start the camera service and detected objects will show up here.</div>
              </div>
            ) : (
              <div className="row g-3">
                {recent.map((item) => (
                  <div className="col-6 col-md-4 col-lg-3 col-xl-2" key={item.detection_id}>
                    <article className="card det-card h-100">
                      <div className="det-media">
                        {item.snapshot_url ? (
                          <img src={`${API_BASE}${item.snapshot_url}`} alt={item.object_name} />
                        ) : (
                          <span className="det-noimg">No snapshot</span>
                        )}
                        <span className="det-id">#{item.detection_id}</span>
                      </div>
                      <div className="det-body">
                        <h3 className="det-title text-truncate">{item.object_name}</h3>
                        <div className="det-meta text-truncate">
                          <i className="bi bi-geo-alt-fill" />
                          <span>{item.location_label}</span>
                        </div>
                        <div className="det-time">
                          <i className="bi bi-clock" />
                          <span>{formatSeen(item.last_seen)}</span>
                        </div>
                      </div>
                    </article>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}