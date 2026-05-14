import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import './AIShoppingEnhanced.css';

// Enhanced AI Shopping / Finance Landing Page wired to existing EconoMind data
export default function AIShoppingEnhanced() {
  const [activeFeature, setActiveFeature] = useState(0);
  const [scrollY, setScrollY] = useState(0);
  const [dashboardData, setDashboardData] = useState(null);
  const [dealsCount, setDealsCount] = useState(null);
  const [productsCount, setProductsCount] = useState(0);
  const [loadingSummary, setLoadingSummary] = useState(true);
  const canvasRef = useRef(null);
  const navigate = useNavigate();
  const API_BASE = 'http://localhost:8000';

  // Fetch core summary (non-blocking fallbacks)
  useEffect(() => {
    const loadSummary = async () => {
      try {
        const resp = await fetch(`${API_BASE}/dashboard/overview`);
        if (resp.ok) {
          const data = await resp.json();
          setDashboardData(data);
        }
      } catch {
        setDashboardData(null);
      } finally {
        setLoadingSummary(false);
      }
    };

    // Products from localStorage
    try {
      const saved = localStorage.getItem('economind_products');
      if (saved) {
        const arr = JSON.parse(saved);
        if (Array.isArray(arr)) setProductsCount(arr.length);
      }
    } catch {}

    // Deals preview (fire & forget)
    const loadDeals = async () => {
      try {
        const resp = await fetch(`${API_BASE}/enhanced/interest-feed/1?limit=1`);
        if (resp.ok) {
          const data = await resp.json();
          const count = Array.isArray(data.notifications) ? data.notifications.length : 0;
          setDealsCount(count > 0 ? count : null); // minimal indicator
        }
      } catch {
        setDealsCount(null);
      }
    };

    loadSummary();
    loadDeals();
  }, []);

  // Animated decorative background (particles)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const resize = () => { canvas.width = window.innerWidth; canvas.height = window.innerHeight; };
    resize();
    window.addEventListener('resize', resize);

    class Particle {
      constructor() {
        this.type = Math.random() > 0.6 ? 'coin' : Math.random() > 0.3 ? 'cart' : 'chart';
        this.x = Math.random() * canvas.width;
        this.y = Math.random() * canvas.height;
        this.size = Math.random() * 25 + 15;
        this.angle = Math.random() * Math.PI * 2;
        this.alpha = Math.random() * 0.25 + 0.05;
        this.color = this.pickColor();
      }
      pickColor() {
        const colors = {
          coin: ['#FFD93D', '#FF6B6B', '#4ECDC4'],
          cart: ['#6BCF7F', '#45B7D1', '#96CEB4'],
          chart: ['#9D4EDD', '#C77DFF', '#E0AAFF']
        };
        const arr = colors[this.type];
        return arr[Math.floor(Math.random() * arr.length)];
      }
      update() {
        this.angle += 0.01;
        this.y += Math.sin(this.angle) * 0.4;
        this.x += Math.cos(this.angle) * 0.3;
        if (this.x > canvas.width + 60) this.x = -60;
        if (this.x < -60) this.x = canvas.width + 60;
        if (this.y > canvas.height + 60) this.y = -60;
        if (this.y < -60) this.y = canvas.height + 60;
      }
      draw() {
        ctx.save();
        ctx.globalAlpha = this.alpha;
        ctx.fillStyle = this.color;
        if (this.type === 'coin') {
          ctx.beginPath(); ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2); ctx.fill();
        } else if (this.type === 'cart') {
          ctx.fillRect(this.x - this.size/2, this.y - this.size/2, this.size, this.size);
        } else {
          const w = this.size / 3;
          for (let i = 0; i < 3; i++) {
            const h = this.size * (0.3 + Math.random() * 0.6);
            ctx.fillRect(this.x - this.size/2 + i * w, this.y + this.size/2 - h, w - 2, h);
          }
        }
        ctx.restore();
      }
    }
    const particles = Array.from({ length: 25 }, () => new Particle());
    const animate = () => {
      ctx.fillStyle = 'rgba(10,10,30,0.25)';
      ctx.fillRect(0,0,canvas.width,canvas.height);
      particles.forEach(p => { p.update(); p.draw(); });
      requestAnimationFrame(animate);
    };
    animate();
    const onScroll = () => setScrollY(window.scrollY);
    window.addEventListener('scroll', onScroll);
    return () => { window.removeEventListener('scroll', onScroll); window.removeEventListener('resize', resize); };
  }, []);

  // Navigation helpers
  const goTab = (tab) => navigate('/app', { state: { tab } });
  const navItems = [
    { label: 'Overview', tab: 'overview' },
    { label: 'Search', tab: 'search' },
    { label: 'Deals', tab: 'deals' },
    { label: 'Products', tab: 'products' },
    { label: 'Integrations', tab: 'integrations' }
  ];

  const features = [
    { icon: '💰', title: 'Smart Expense Tracking', desc: 'Categorize and analyze spending patterns instantly', tab: 'transactions', color: '#00F5FF' },
    { icon: '🛒', title: 'Product Search Intelligence', desc: 'Compare platforms and surface the cheapest offer', tab: 'search', color: '#9D4EDD' },
    { icon: '🔥', title: 'Interest-Based Deals', desc: 'Personalized deals derived from your purchase signals', tab: 'deals', color: '#FF6B6B' },
    { icon: '🔗', title: 'Seamless Integrations', desc: 'Connect Gmail & Chrome scans to enrich insights', tab: 'integrations', color: '#6BCF7F' }
  ];

  // Derived metrics
  const totalSpent = dashboardData?.summary?.total_spent;
  const txCount = dashboardData?.summary?.transaction_count;
  const avgTx = dashboardData?.summary?.avg_transaction;
  const heroStats = [
    {
      label: 'Total Spent (period)',
      value: totalSpent !== undefined ? `₹${Number(totalSpent).toLocaleString()}` : '—'
    },
    {
      label: 'Transactions',
      value: txCount !== undefined ? txCount : '—'
    },
    {
      label: 'Avg Transaction',
      value: avgTx !== undefined ? `₹${Number(avgTx).toLocaleString()}` : '—'
    }
  ];

  return (
    <div className="ai-shopping-enhanced">
      <canvas ref={canvasRef} className="enhanced-background" />
      <div className="background-overlay" />

      <nav className={`enhanced-nav ${scrollY > 50 ? 'scrolled' : ''}`}>
        <div className="nav-container">
          <div className="logo" onClick={() => goTab('overview')} style={{cursor:'pointer'}}>
            <div className="logo-orb"><div className="orb-core" /><div className="orb-glow" /></div>
            <span className="logo-text">Econo<span>Mind</span></span>
          </div>
          <div className="nav-links">
            {navItems.map(item => (
              <button key={item.tab} className="nav-link" onClick={() => goTab(item.tab)}>{item.label}<div className="link-underline" /></button>
            ))}
          </div>
          <div className="nav-actions">
            <button className="nav-btn login" onClick={() => goTab('overview')}>App</button>
            <button className="nav-btn primary" onClick={() => goTab('overview')}>
              <span>Get Started</span>
              <div className="btn-glow" />
            </button>
          </div>
        </div>
      </nav>

      <section className="enhanced-hero">
        <div className="hero-background">
          <div className="hero-glow glow-1" />
          <div className="hero-glow glow-2" />
          <div className="hero-glow glow-3" />
        </div>
        <div className="hero-container">
          <div className="hero-content">
            <div className="hero-badge"><div className="pulse-dot" /><span>AI FINANCIAL COMPANION</span></div>
            <h1 className="hero-title">
              <span className="title-line title-primary">Stop Overspending.</span>
              <span className="title-line gradient-text">Start Smart Shopping.</span>
            </h1>
            <p className="hero-description">Unified AI that understands your purchases, surfaces better deals, and amplifies savings — all inside your EconoMind dashboard.</p>
            <div className="hero-stats">
              {heroStats.map((s,i)=>(
                <div key={i} className="stat-card">
                  <div className="stat-icon">{['💹','🧾','📐'][i]}</div>
                  <div className="stat-content"><div className="stat-value">{s.value}</div><div className="stat-label">{s.label}</div></div>
                </div>
              ))}
            </div>
            <div className="hero-actions">
              <button className="cta-btn primary" onClick={()=>goTab('search')}><span>Try Product Search</span><div className="btn-sparkle" /></button>
              <button className="cta-btn secondary" onClick={()=>goTab('deals')}><div className="play-icon">▶</div><span>View Personalized Deals{dealsCount!==null?` (${dealsCount})`:''}</span></button>
            </div>
          </div>
          <div className="hero-visual">
            <div className="dashboard-showcase">
              <div className="showcase-card main-dashboard">
                <div className="card-glow" />
                <div className="card-header">
                  <div className="header-left"><div className="card-icon">🛍️</div><div className="card-title">Top Offers</div></div>
                  <div className="ai-status"><div className="status-dot" /><span>LIVE</span></div>
                </div>
                <div className="chart-area">
                  <div className="offers-grid">
                    <a className="offer-card" href="https://www.flipkart.com/search?q=hot%20deals&otracker=search&otracker1=search&marketplace=FLIPKART&as-show=on&as=off" target="_blank" rel="noopener noreferrer">
                      <div className="offer-left">
                        <div className="offer-icon">🌀</div>
                        <div className="offer-brand">Flipkart</div>
                      </div>
                      <div className="offer-pill">Top Deals</div>
                    </a>
                    <a className="offer-card" href="https://www.amazon.in/deals" target="_blank" rel="noopener noreferrer">
                      <div className="offer-left">
                        <div className="offer-icon">🅰️</div>
                        <div className="offer-brand">Amazon</div>
                      </div>
                      <div className="offer-pill">Today's Deals</div>
                    </a>
                    <a className="offer-card" href="https://www.myntra.com/deals-of-the-day?rawQuery=deals%20of%20the%20day" target="_blank" rel="noopener noreferrer">
                      <div className="offer-left">
                        <div className="offer-icon">🅼</div>
                        <div className="offer-brand">Myntra</div>
                      </div>
                      <div className="offer-pill">Deals of the Day</div>
                    </a>
                    <a className="offer-card" href="https://www.jiomart.com/?tab=smart-buys" target="_blank" rel="noopener noreferrer">
                      <div className="offer-left">
                        <div className="offer-icon">🅹</div>
                        <div className="offer-brand">JioMart</div>
                      </div>
                      <div className="offer-pill">All Deals</div>
                    </a>
                  </div>
                </div>
              </div>
              <div className="showcase-card shopping-assistant" onClick={()=>goTab('search')}>
                <div className="card-header"><div className="card-icon">🛒</div><div className="card-title">Product Search</div></div>
                <div className="deals-container">
                  <div className="deal-item highlighted"><div className="deal-badge">Best Price</div><div className="deal-info"><div className="deal-store">Amazon</div><div className="deal-product">Wireless Headphones</div><div className="deal-pricing"><span className="current-price">₹5,999</span><span className="original-price">₹8,499</span></div></div></div>
                  <div className="deal-item"><div className="deal-info"><div className="deal-store">Flipkart</div><div className="deal-product">Smartwatch</div><div className="deal-savings">Save 22%</div></div></div>
                </div>
              </div>
              <div className="showcase-card savings-tracker" onClick={()=>goTab('deals')}>
                <div className="card-header"><div className="card-icon">🔥</div><div className="card-title">Deals Feed</div></div>
                <div className="savings-display"><div className="savings-amount">{dealsCount!==null?`${dealsCount}+`:'Live'}</div><div className="savings-label">Signals</div><div className="progress-ring"><div className="progress-fill" /></div></div>
                <div className="savings-breakdown">
                  <div className="breakdown-item"><span>Personalized</span><span className="amount">AI</span></div>
                  <div className="breakdown-item"><span>Sources</span><span className="amount">Gmail+Chrome</span></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="enhanced-features">
        <div className="features-background"><div className="features-glow" /></div>
        <div className="container">
          <div className="section-header"><div className="header-badge">FEATURES</div><h2>Your Financial Toolkit</h2><p>Jump straight into the module you need — everything is one click away.</p></div>
          <div className="features-showcase">
            {features.map((f,i)=>(
              <div key={f.title} className={`feature-card ${activeFeature===i?'active':''}`} style={{'--accent-color':f.color}} onMouseEnter={()=>setActiveFeature(i)} onClick={()=>goTab(f.tab)}>
                <div className="card-background" />
                <div className="feature-content">
                  <div className="feature-icon">{f.icon}<div className="icon-orb" /></div>
                  <h3>{f.title}</h3>
                  <p>{f.desc}</p>
                  <div className="feature-cta"><span>Open</span><div className="arrow">→</div></div>
                </div>
                <div className="feature-glow" />
              </div>
            ))}
          </div>
        </div>
      </section>
      

      <section className="enhanced-cta">
        <div className="cta-background"><div className="cta-glow-1" /><div className="cta-glow-2" /></div>
        <div className="cta-container">
          <div className="cta-content">
            <h2>Ready to Explore EconoMind?</h2>
            <p>Access AI-driven product search, interest-based deals, and unified purchase intelligence now.</p>
            <div className="cta-stats">
              <div className="cta-stat"><div className="number">{productsCount||'—'}</div><div className="label">Products Tracked</div></div>
              <div className="cta-stat"><div className="number">{txCount||'—'}</div><div className="label">Transactions</div></div>
              <div className="cta-stat"><div className="number">{dealsCount!==null?dealsCount:'—'}</div><div className="label">Deal Signals</div></div>
            </div>
            <div className="cta-actions">
              <button className="cta-btn primary-large" onClick={()=>goTab('products')}><span>View Products</span><div className="cta-sparkles"><div className="sparkle" /><div className="sparkle" /><div className="sparkle" /></div></button>
              <button className="cta-btn outline-large" onClick={()=>goTab('integrations')}><span>Connect Integrations</span></button>
            </div>
            <div className="security-badge"><div className="lock-icon">🔒</div><span>Shop Smartly -  Save More </span></div>
          </div>
        </div>
      </section>
    </div>
  );
}
