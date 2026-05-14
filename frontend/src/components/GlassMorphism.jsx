import React from 'react';
import { useNavigate } from 'react-router-dom';
import './GlassMorphism.css';

export default function GlassMorphism() {
  const navigate = useNavigate();

  const goToApp = (tab) => {
    if (tab) {
      navigate('/app', { state: { tab } });
    } else {
      navigate('/app');
    }
  };

  const menuItems = [
    { label: 'Dashboard', tab: 'overview' },
    { label: 'Product Search', tab: 'search' },
    { label: 'Deals', tab: 'deals' },
    { label: 'Integrations', tab: 'integrations' },
  ];

  return (
    <div className="glass-app">
      <div className="glass-background">
        <div className="floating-shape shape-1"></div>
        <div className="floating-shape shape-2"></div>
        <div className="floating-shape shape-3"></div>
      </div>

      <nav className="glass-nav">
        <div className="nav-container">
          <div className="logo" onClick={() => goToApp('overview')} style={{cursor:'pointer'}}>
            <div className="logo-circle"></div>
            <span>EconoMind</span>
          </div>
          <div className="nav-menu">
            {menuItems.map((item) => (
              <button
                key={item.label}
                className="nav-item"
                onClick={() => goToApp(item.tab)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <button className="glass-button" onClick={() => goToApp('overview')}>
            Get Started
          </button>
        </div>
      </nav>

      <section className="glass-hero">
        <div className="hero-container">
          <div className="hero-content">
            <div className="badge">AI FINANCE PLATFORM</div>
            <h1>
              <span>Intelligent Wealth</span>
              <span className="gradient-text">Management</span>
              <span>Reimagined</span>
            </h1>
            <p>
              Experience the future of personal finance with our glass-clear AI platform
              that brings transparency and intelligence to every financial decision.
            </p>
            <div className="hero-actions">
              <button className="primary-glass" onClick={() => goToApp('overview')}>
                Start Free Trial
              </button>
              <a
                className="secondary-glass"
                href="https://github.com/" target="_blank" rel="noopener noreferrer"
                title="Watch a demo"
              >
                <div className="play-icon">▶</div>
                Watch Demo
              </a>
            </div>
          </div>

          <div className="hero-visual">
            <div className="glass-dashboard">
              <div className="dashboard-header">
                <div className="header-dots">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
              <div className="dashboard-content">
                <div className="metric-cards">
                  <div className="metric-card" onClick={() => goToApp('products')} style={{cursor:'pointer'}}>
                    <div className="metric-icon">📈</div>
                    <div className="metric-data">
                      <div className="value">+32.5%</div>
                      <div className="label">Savings Growth</div>
                    </div>
                  </div>
                  <div className="metric-card" onClick={() => goToApp('search')} style={{cursor:'pointer'}}>
                    <div className="metric-icon">💰</div>
                    <div className="metric-data">
                      <div className="value">₹2,847</div>
                      <div className="label">Monthly Saved</div>
                    </div>
                  </div>
                </div>
                <div className="chart-placeholder"></div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
