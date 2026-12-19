
import { ArrowRight, ShieldCheck, FileText, HeartPulse, Stethoscope } from "lucide-react";
import "./App.css";
import { useSmoothScroll } from "./hooks/useSmoothScroll";
function App() {
  useSmoothScroll();
  return (
    <div className="app">
      <nav className="navbar">
        <a className="logo" href="#">
  <img
    src="/veyra-icon.png"
    alt="VEYRA logo"
    className="logo-image"
  />
  VEYRA
</a>

        <div className="nav-links">
          <a href="#about">About</a>
          <a href="#features">Features</a>
          <a href="#security">Security</a>
        </div>

        <button className="nav-button">
          Get Started <ArrowRight size={16} />
        </button>
      </nav>

      <main>
        <section className="hero">
          <div className="hero-content">
            <div className="eyebrow">
              <span className="status-dot" />
              A smarter way to manage your health
            </div>

            <h1>
              Your health,
              <br />
              <span>all in one place.</span>
            </h1>

            <p className="hero-description">
              Your medical history deserves more than scattered papers
              and disconnected records. Veyra brings your health
              information together, securely and intelligently.
            </p>

            <div className="hero-actions">
              <button className="primary-button">
                Explore Veyra <ArrowRight size={17} />
              </button>
              <button className="secondary-button">
                Discover how it works
              </button>
            </div>

            <div className="trust-line">
              <ShieldCheck size={17} />
              Your records. Your control. Your consent.
            </div>
          </div>

          <div className="hero-visual">
            <div className="visual-card">
              <div className="visual-top">
                <span>YOUR HEALTH OVERVIEW</span>
                <span className="live-dot">● LIVE</span>
              </div>

              <div className="health-icon">
                <HeartPulse size={34} />
              </div>

              <h3>Your health journey, connected.</h3>
              <p>
                Prescriptions, reports and health records
                in one organised space.
              </p>

              <div className="feature-row">
                <div className="feature-icon"><FileText /></div>
                <div>
                  <strong>Medical Records</strong>
                  <small>Organised and accessible</small>
                </div>
                <ArrowRight size={17} />
              </div>

              <div className="feature-row">
                <div className="feature-icon"><ShieldCheck /></div>
                <div>
                  <strong>Medicine Safety</strong>
                  <small>Evidence-backed checks</small>
                </div>
                <ArrowRight size={17} />
              </div>

              <div className="feature-row">
                <div className="feature-icon"><Stethoscope /></div>
                <div>
                  <strong>Connected Care</strong>
                  <small>Share records with consent</small>
                </div>
                <ArrowRight size={17} />
              </div>
            </div>
            <div className="decor decor-one" />
            <div className="decor decor-two" />
          </div>
        </section>

        <section className="portal-section" id="features">
          <div className="section-heading">
            <span>ONE PLATFORM. TWO EXPERIENCES.</span>
            <h2>Healthcare works better together.</h2>
            <p>
              Purpose-built spaces for the people who give care
              and the people who receive it.
            </p>
          </div>

          <div className="portal-grid">
            <div className="portal-card">
              <div className="portal-card-icon"><HeartPulse /></div>
              <span>PATIENT PORTAL</span>
              <h3>Your health, in your hands.</h3>
              <p>
                Manage records, review prescriptions and
                control who can access your health information.
              </p>
              <button>Enter as Patient <ArrowRight size={16} /></button>
            </div>

            <div className="portal-card doctor-card">
              <div className="portal-card-icon"><Stethoscope /></div>
              <span>DOCTOR PORTAL</span>
              <h3>Better context. Better care.</h3>
              <p>
                Review patient-authorised records, understand
                medical history and manage consultations.
              </p>
              <button>Enter as Doctor <ArrowRight size={16} /></button>
            </div>
          </div>
        </section>

        <footer>
          <a className="logo" href="#">
            <span className="logo-icon">V</span> VEYRA
          </a>
          <p>Thoughtful technology for connected healthcare.</p>
          <span>© 2026 VEYRA</span>
        </footer>
      </main>
    </div>
  );
}

export default App;
