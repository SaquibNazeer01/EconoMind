import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useLocation } from 'react-router-dom';
import '../App.css';
import '../futuristic.css';
import { fetchInterestDeals, loadCachedDeals } from '../utils/dealsFetcher';
import FloatingChatbotWidget from './FloatingChatbotWidget';

const MS_IN_MINUTE = 60000;
const MS_IN_HOUR = MS_IN_MINUTE * 60;
const MS_IN_DAY = MS_IN_HOUR * 24;
const WARRANTY_NOTIFICATION_LEAD_DAYS = 7;

const formatRelativeTime = (value) => {
  if (!value) return 'Just now';
  const ts = new Date(value).getTime();
  if (Number.isNaN(ts)) return 'Just now';
  const diff = Date.now() - ts;
  if (diff < MS_IN_MINUTE) return 'Just now';
  if (diff < MS_IN_HOUR) return `${Math.floor(diff / MS_IN_MINUTE)}m ago`;
  if (diff < MS_IN_DAY) return `${Math.floor(diff / MS_IN_HOUR)}h ago`;
  const days = Math.floor(diff / MS_IN_DAY);
  if (days < 7) return `${days}d ago`;
  return new Date(ts).toLocaleDateString();
};

const daysUntil = (value) => {
  if (!value) return null;
  const diff = new Date(value).getTime() - Date.now();
  if (Number.isNaN(diff)) return null;
  return Math.ceil(diff / MS_IN_DAY);
};

const toIsoOrNull = (value) => {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
};

const addMonthsToDate = (value, months) => {
  if (!value || !months) return null;
  const baseDate = new Date(value);
  const duration = Number(months);
  if (Number.isNaN(baseDate.getTime()) || Number.isNaN(duration)) return null;
  const result = new Date(baseDate);
  const currentDay = result.getDate();
  result.setMonth(result.getMonth() + duration, 1);
  const monthDays = new Date(result.getFullYear(), result.getMonth() + 1, 0).getDate();
  result.setDate(Math.min(currentDay, monthDays));
  return result.toISOString().split('T')[0];
};

const formatDisplayDate = (value, fallback = 'Not set') => {
  if (!value) return fallback;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return fallback;
  return date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
};

const formatCurrencyInr = (value) => {
  if (value === null || value === undefined || value === '') return '—';
  const amount = Number(value);
  if (Number.isNaN(amount)) return value;
  try {
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(amount);
  } catch {
    return `₹${amount.toFixed(2)}`;
  }
};

const normalizeText = (value) => (value || '').toString().trim().toLowerCase();

const createDefaultWarrantyForm = () => ({
  name: '',
  description: '',
  purchaseDate: new Date().toISOString().split('T')[0],
  warrantyDurationMonths: '',
  warrantyExpiresAt: '',
  returnWindowEnd: '',
  replacementContact: '',
  invoiceNumber: '',
  invoiceUrl: '',
  invoiceTotal: ''
});

const Dashboard = () => {
  const [amazonFetchCount, setAmazonFetchCount] = useState(5);
  const [showAmazonInstruction, setShowAmazonInstruction] = useState(false);
  const [activeTab, setActiveTab] = useState('overview');
  const [aiInsights, setAiInsights] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [vendorFilter, setVendorFilter] = useState('all');
  const [emailLimit, setEmailLimit] = useState(100);
  const [isFetchingOrders, setIsFetchingOrders] = useState(false);
  const [isFetchingAmazonOrders, setIsFetchingAmazonOrders] = useState(false);
  const [products, setProducts] = useState([]);
  const [productSearch, setProductSearch] = useState('');
  const [showProductForm, setShowProductForm] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [isProductModalOpen, setIsProductModalOpen] = useState(false);
  const [productCategoryFilter, setProductCategoryFilter] = useState('all');
  const [showAddForm, setShowAddForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [dashboardData, setDashboardData] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [amazonOrders, setAmazonOrders] = useState([]);
  const [showAmazonOrders, setShowAmazonOrders] = useState(false);
  const [gmailConnected, setGmailConnected] = useState(false);
  const [gmailOrders, setGmailOrders] = useState([]);
  const [gmailOffersEvents, setGmailOffersEvents] = useState(null);
  const [productSearchQuery, setProductSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState('');
  const [selectedPlatform, setSelectedPlatform] = useState('all');
  const [customPlatforms, setCustomPlatforms] = useState(['amazon', 'flipkart', 'meesho', 'jiomart']);
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [minDiscount, setMinDiscount] = useState('');
  const [maxDeliveryDays, setMaxDeliveryDays] = useState('');
  const [minPurchaseCount, setMinPurchaseCount] = useState('');
  const [searchMeta, setSearchMeta] = useState(null);
  const [personalizedOffers, setPersonalizedOffers] = useState([]);
  const [interestsProfile, setInterestsProfile] = useState(null);
  const [settings, setSettings] = useState({ chrome_daily_scan_enabled: false, chrome_profile: 'Default', chrome_scan_limit: 5000 });
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [scanRunning, setScanRunning] = useState(false);
  const [scanNote, setScanNote] = useState('');
  const [profiles, setProfiles] = useState([]);
  const [profilesLoading, setProfilesLoading] = useState(false);
  const [profileUrlCount, setProfileUrlCount] = useState(null);
  const [profileInfoLoading, setProfileInfoLoading] = useState(false);
  const [interestFeed, setInterestFeed] = useState([]);
  const [interestFeedLoading, setInterestFeedLoading] = useState(false);
  const [isIngestingOrders, setIsIngestingOrders] = useState(false);
  const [isIngestingOffers, setIsIngestingOffers] = useState(false);
  const [interestDeals, setInterestDeals] = useState([]);
  const [dealsLoading, setDealsLoading] = useState(false);
  const [dealsError, setDealsError] = useState(null);
  const [dealsLastRefreshed, setDealsLastRefreshed] = useState(null);
  const [dealsTermsUsed, setDealsTermsUsed] = useState([]);
  const [theme, setTheme] = useState('future');
  const [productCareSummary, setProductCareSummary] = useState({ upcoming: [], recent_invoices: [] });
  const [productCareLoading, setProductCareLoading] = useState(false);
  const [productCareError, setProductCareError] = useState('');
  const [productCareLastLoaded, setProductCareLastLoaded] = useState(null);
  const [serverProducts, setServerProducts] = useState([]);
  const [serverProductsError, setServerProductsError] = useState('');
  const [notifications, setNotifications] = useState([]);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notificationsLoading, setNotificationsLoading] = useState(false);
  const [notificationsError, setNotificationsError] = useState('');
  const [seenNotificationIds, setSeenNotificationIds] = useState(() => {
    try { return JSON.parse(localStorage.getItem('economind_seen_notifications') || '[]'); }
    catch { return []; }
  });
  const [warrantyForm, setWarrantyForm] = useState(createDefaultWarrantyForm);
  const [warrantySaving, setWarrantySaving] = useState(false);
  const [warrantyMessage, setWarrantyMessage] = useState('');
  const [warrantyError, setWarrantyError] = useState('');
  // Alpha Product Search state (SERP direct)
  const [alphaQuery, setAlphaQuery] = useState('');
  const [alphaResults, setAlphaResults] = useState([]);
  const [alphaLoading, setAlphaLoading] = useState(false);
  const [alphaError, setAlphaError] = useState('');
  const [alphaBest, setAlphaBest] = useState(null);
  const [alphaBestReason, setAlphaBestReason] = useState('');
  const [alphaBestExplanation, setAlphaBestExplanation] = useState(null);
  const [alphaShowWhy, setAlphaShowWhy] = useState(false);
  const [alphaSelectedPlatform, setAlphaSelectedPlatform] = useState('all');
  const [alphaCustomPlatforms, setAlphaCustomPlatforms] = useState(['amazon','flipkart','meesho','jiomart']);
  const [alphaMinPrice, setAlphaMinPrice] = useState('');
  const [alphaMaxPrice, setAlphaMaxPrice] = useState('');
  const [alphaMinDiscount, setAlphaMinDiscount] = useState('');
  const [alphaMaxDeliveryDays, setAlphaMaxDeliveryDays] = useState('');
  const [alphaMinRating, setAlphaMinRating] = useState('');
  const [alphaMinReviewCount, setAlphaMinReviewCount] = useState('');
  const [alphaRequireImage, setAlphaRequireImage] = useState(false);
  const [alphaMeta, setAlphaMeta] = useState(null);
  const [newTransaction, setNewTransaction] = useState({ amount: '', description: '', category: 'Shopping', date: new Date().toISOString().split('T')[0] });
  // Enhanced transaction form state
  const [customCategory, setCustomCategory] = useState('');
  const [txErrors, setTxErrors] = useState({}); // {field: message}
  // Income tracking & balance prediction
  const [incomeEntries, setIncomeEntries] = useState(() => {
    try { return JSON.parse(localStorage.getItem('economind_income_entries')||'[]'); } catch { return []; }
  });
  const [newIncome, setNewIncome] = useState({ amount:'', source:'Salary', date: new Date().toISOString().split('T')[0] });
  const [startingBalance, setStartingBalance] = useState(() => {
    try { return localStorage.getItem('economind_starting_balance') || ''; } catch { return ''; }
  });
  const [balanceThreshold, setBalanceThreshold] = useState(() => {
    try { return localStorage.getItem('economind_balance_threshold') || ''; } catch { return ''; }
  });
  // Gamification
  const [coins, setCoins] = useState(() => { try { return parseInt(localStorage.getItem('economind_coins')||'0',10); } catch { return 0; } });
  const [lastCheckIn, setLastCheckIn] = useState(() => { try { return localStorage.getItem('economind_last_checkin') || ''; } catch { return ''; } });
  const [checkInStreak, setCheckInStreak] = useState(() => { try { return parseInt(localStorage.getItem('economind_checkin_streak')||'0',10); } catch { return 0; } });
  const [activeChallenges, setActiveChallenges] = useState(() => { try { return JSON.parse(localStorage.getItem('economind_active_challenges')||'[]'); } catch { return []; } });
  const [challengeStatus, setChallengeStatus] = useState(() => { try { return JSON.parse(localStorage.getItem('economind_challenge_status')||'{}'); } catch { return {}; } });
  // Dynamic suggestions & alerts
  const [personalizedShoppingSuggestions, setPersonalizedShoppingSuggestions] = useState([]);
  const [smartAlerts, setSmartAlerts] = useState([]);
  const [newProduct, setNewProduct] = useState({ name: '', category: '', vendor: '', price: '', description: '', purchase_date: new Date().toISOString().split('T')[0] });
  // ---- Transactions Enhancements (budgets, limits, chat, charts) ----
  const [overallBudget, setOverallBudget] = useState(() => {
    try { return localStorage.getItem('economind_overall_budget') || ''; } catch { return ''; }
  });
  const [categoryLimits, setCategoryLimits] = useState(() => {
    try {
      const raw = localStorage.getItem('economind_category_limits');
      return raw ? JSON.parse(raw) : {};
    } catch { return {}; }
  });
  const [budgetNote, setBudgetNote] = useState('');
  const [smartRecs, setSmartRecs] = useState([]);
  const [chatQuestion, setChatQuestion] = useState('');
  const [chatAnswer, setChatAnswer] = useState('');
  const [chatOpen, setChatOpen] = useState(false);
  const budgetNoteTone = useMemo(() => {
    if (!budgetNote) return 'status-note--muted';
    if (budgetNote.toLowerCase().includes('overspend')) return 'status-note--warn';
    if (budgetNote.toLowerCase().includes('on track')) return 'status-note--success';
    return 'status-note--info';
  }, [budgetNote]);
  const alertTone = (text) => {
    const t = (text || '').toLowerCase();
    if (t.includes('overspend') || t.includes('higher') || t.includes('bill shock')) return 'alert-warn';
    if (t.includes('low balance') || t.includes('below threshold')) return 'alert-critical';
    if (t.includes('mtd') || t.includes('projected')) return 'alert-info';
    return 'alert-neutral';
  };
  // Professional chat enhancements
  const [chatMessages, setChatMessages] = useState([]); // {role:'user'|'assistant', text:string}
  const [helpSuggestions, setHelpSuggestions] = useState([]); // array of analytic lines produced by help
  const [helpMode, setHelpMode] = useState(false);
  const [chatTheme, setChatTheme] = useState('dark'); // 'dark' | 'light'
  const location = useLocation();
  const themeOptions = ['future','neo','aurora'];
  const themeClass = theme === 'future' ? 'future-theme' : theme === 'neo' ? 'neo-theme' : 'aurora-theme';
  const API_BASE = 'http://localhost:8000';
  const USER_ID = 1; // TODO: replace with real user id once auth is integrated
  const platformOptions = [
    { value: 'amazon', label: 'Amazon' },
    { value: 'flipkart', label: 'Flipkart' },
    { value: 'meesho', label: 'Meesho' },
    { value: 'jiomart', label: 'JioMart' }
  ];
  const productNameLookup = useMemo(() => {
    const lookup = {};
    (serverProducts || []).forEach((p) => {
      lookup[p.id] = p.name || `Product #${p.id}`;
    });
    return lookup;
  }, [serverProducts]);
  const upcomingCare = productCareSummary?.upcoming || [];
  const recentInvoices = productCareSummary?.recent_invoices || [];
  const careSeverity = (days) => {
    if (typeof days !== 'number') return 'info';
    if (days < 0) return 'danger';
    if (days <= 7) return 'warning';
    return 'info';
  };
  const warrantyRecords = useMemo(() => {
    return Array.isArray(upcomingCare) ? upcomingCare : [];
  }, [upcomingCare]);

  const sortedWarrantyRecords = useMemo(() => {
    return [...warrantyRecords].sort((a, b) => {
      const aDate = a.warranty_expires_at || a.return_window_end || a.purchase_date || a.created_at;
      const bDate = b.warranty_expires_at || b.return_window_end || b.purchase_date || b.created_at;
      return new Date(aDate || 0) - new Date(bDate || 0);
    });
  }, [warrantyRecords]);

  const expiringSoonCount = useMemo(() => {
    return warrantyRecords.reduce((acc, item) => {
      const dueDate = item.warranty_expires_at || item.return_window_end;
      const days = daysUntil(dueDate);
      return typeof days === 'number' && days <= 30 ? acc + 1 : acc;
    }, 0);
  }, [warrantyRecords]);

  const localWarrantyNotifications = useMemo(() => {
    return sortedWarrantyRecords.flatMap((record) => {
      const recordProductId = record.product_id || record.id;
      const productLabel = record.product_name || productNameLookup[recordProductId] || `Product #${recordProductId || 'N/A'}`;
      const checkpoints = [
        { type: 'warranty', date: record.warranty_expires_at, label: 'Warranty expiry' },
        { type: 'return', date: record.return_window_end, label: 'Return window' }
      ];
      return checkpoints.flatMap(({ type, date, label }) => {
        const days = daysUntil(date);
        if (typeof days !== 'number' || days < 0 || days > WARRANTY_NOTIFICATION_LEAD_DAYS) return [];
        const dateKey = date ? new Date(date).toISOString().split('T')[0] : 'upcoming';
        return [{
          id: `local-${type}-${recordProductId || productLabel}-${dateKey}`,
          title: `${label} ${days === 0 ? 'today' : `in ${days} day${days === 1 ? '' : 's'}`}`,
          body: `${productLabel} ${days === 0 ? 'needs attention now' : `is due on ${formatDisplayDate(date, 'the selected date')}`}.`,
          severity: days <= 1 ? 'danger' : 'warning',
          category: type,
          created_at: date || new Date().toISOString(),
          action_label: 'Review warranty',
          action_payload: { tab: 'warranty', product_id: recordProductId }
        }];
      });
    });
  }, [sortedWarrantyRecords, productNameLookup]);

  const combinedNotifications = useMemo(() => {
    const ordered = [...localWarrantyNotifications, ...notifications];
    const unique = new Map();
    ordered.forEach((note) => {
      if (!note || !note.id) return;
      if (!unique.has(note.id)) unique.set(note.id, note);
    });
    return Array.from(unique.values());
  }, [localWarrantyNotifications, notifications]);

  const seenNotificationSet = useMemo(() => new Set(seenNotificationIds || []), [seenNotificationIds]);
  const unreadNotificationCount = useMemo(() => {
    return combinedNotifications.reduce((count, note) => count + (seenNotificationSet.has(note.id) ? 0 : 1), 0);
  }, [combinedNotifications, seenNotificationSet]);

  // Friendly navigation metadata (UI only)
  const navTabs = [
    { key: 'overview', icon: '📊', label: 'Overview', hint: 'Summary & snapshots' },
    { key: 'transactions', icon: '💰', label: 'Transactions', hint: 'Add & manage expenses' },
    { key: 'products', icon: '🛒', label: 'Products', hint: 'Your tracked items' },
    { key: 'warranty', icon: '🛡️', label: 'Warranty', hint: 'Reminders & invoices' },
    { key: 'ecommerce', icon: '🛍️', label: 'E‑Commerce', hint: 'Imported orders' },
    { key: 'search', icon: '🔍', label: 'Search', hint: 'Find cheapest offers' },
    { key: 'searchAlpha', icon: '🧪', label: 'Search Alpha', hint: 'Direct SERP results' },
    { key: 'deals', icon: '🔥', label: 'Deals', hint: 'Interest-based offers' },
    { key: 'ai', icon: '🧠', label: 'For You', hint: 'AI & insights' },
    { key: 'integrations', icon: '🔗', label: 'Integrations', hint: 'Gmail & Chrome' },
  ];

  const rememberNotifications = useCallback((ids) => {
    if (!ids || ids.length === 0) return;
    setSeenNotificationIds((prev) => {
      const merged = new Set(prev || []);
      ids.forEach((id) => merged.add(id));
      const next = Array.from(merged);
      try { localStorage.setItem('economind_seen_notifications', JSON.stringify(next)); } catch {}
      return next;
    });
  }, []);

  const loadServerProducts = useCallback(async () => {
    try {
      setServerProductsError('');
      const resp = await fetch(`${API_BASE}/products?skip_deleted=true`);
      if (!resp.ok) throw new Error('Failed to load products');
      const data = await resp.json();
      const list = Array.isArray(data) ? data : [];
      setServerProducts(list);
      return list;
    } catch (err) {
      setServerProductsError(err.message || 'Unable to load products');
      return [];
    }
  }, [API_BASE]);

  const findExistingProductByName = useCallback((productName, collection) => {
    if (!productName) return null;
    const normalizedTarget = normalizeText(productName);
    if (!normalizedTarget) return null;
    const source = Array.isArray(collection) ? collection : serverProducts;
    if (!source || source.length === 0) return null;
    const manualMatch = source.find((item) => {
      if (!item) return false;
      const sameName = normalizeText(item.name) === normalizedTarget;
      const vendorTag = normalizeText(item.vendor);
      return sameName && (vendorTag.includes('manual') || vendorTag.includes('warranty'));
    });
    if (manualMatch) return manualMatch;
    return source.find((item) => normalizeText(item?.name) === normalizedTarget) || null;
  }, [serverProducts]);

  const resolveExistingProductId = useCallback(async (productName) => {
    const cached = findExistingProductByName(productName);
    if (cached) return cached.id;
    const refreshed = await loadServerProducts();
    const match = findExistingProductByName(productName, refreshed);
    return match ? match.id : null;
  }, [findExistingProductByName, loadServerProducts]);

  const loadProductCareSummary = useCallback(async () => {
    setProductCareLoading(true);
    setProductCareError('');
    try {
      const resp = await fetch(`${API_BASE}/products/care/summary?days=60`);
      if (!resp.ok) throw new Error('Failed to load care summary');
      const data = await resp.json();
      setProductCareSummary({
        upcoming: Array.isArray(data?.upcoming) ? data.upcoming : [],
        recent_invoices: Array.isArray(data?.recent_invoices) ? data.recent_invoices : []
      });
      setProductCareLastLoaded(new Date().toISOString());
    } catch (err) {
      setProductCareError(err.message || 'Unable to load care summary');
    } finally {
      setProductCareLoading(false);
    }
  }, [API_BASE]);

  const fetchDashboardNotifications = useCallback(async () => {
    setNotificationsLoading(true);
    setNotificationsError('');
    try {
      const resp = await fetch(`${API_BASE}/dashboard/notifications`);
      if (!resp.ok) throw new Error('Failed to load notifications');
      const data = await resp.json();
      setNotifications(Array.isArray(data) ? data : []);
    } catch (err) {
      setNotificationsError(err.message || 'Unable to load notifications');
    } finally {
      setNotificationsLoading(false);
    }
  }, [API_BASE]);
  const handleNotificationAction = useCallback(async (notification) => {
    if (!notification) return;
    const payload = notification.action_payload || {};
    if (payload.url) {
      window.open(payload.url, '_blank', 'noopener,noreferrer');
      rememberNotifications([notification.id]);
      return;
    }
    if (payload.tab === 'warranty' || notification.category === 'warranty' || notification.category === 'return') {
      setActiveTab('warranty');
      setNotificationsOpen(false);
      rememberNotifications([notification.id]);
      return;
    }
  }, [rememberNotifications]);

  const submitWarrantyEntry = useCallback(async (e) => {
    e?.preventDefault?.();
    setWarrantyError('');
    setWarrantyMessage('');
    const name = (warrantyForm.name || '').trim();
    if (!name) {
      setWarrantyError('Product name is required.');
      return;
    }
    if (!warrantyForm.purchaseDate) {
      setWarrantyError('Purchase date is required.');
      return;
    }
    const derivedExpiry = warrantyForm.warrantyExpiresAt
      || addMonthsToDate(warrantyForm.purchaseDate, warrantyForm.warrantyDurationMonths);
    if (!derivedExpiry) {
      setWarrantyError('Provide either warranty expiry date or duration in months.');
      return;
    }
    setWarrantySaving(true);
    try {
      const existingProduct = findExistingProductByName(name);
      let productId = existingProduct?.id || null;
      if (!productId) {
        const manualOrderId = `manual-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
        const productPayload = {
          name,
          description: warrantyForm.description || 'Warranty tracked product',
          vendor: 'Manual Warranty',
          platform: 'manual',
          order_id: manualOrderId
        };
        const productResp = await fetch(`${API_BASE}/products/`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(productPayload)
        });
        if (productResp.ok) {
          const productData = await productResp.json();
          productId = productData?.id || null;
        } else {
          const errBody = await productResp.json().catch(() => ({}));
          const duplicate = productResp.status === 400 && String(errBody?.detail || '').toLowerCase().includes('already exists');
          if (duplicate) {
            productId = await resolveExistingProductId(name);
          }
          if (!productId) {
            throw new Error(errBody?.detail || 'Failed to create product');
          }
        }
      }
      if (!productId) {
        throw new Error('Unable to determine product record for this warranty.');
      }
      const lifecyclePayload = {
        purchase_date: toIsoOrNull(warrantyForm.purchaseDate),
        warranty_expires_at: toIsoOrNull(derivedExpiry),
        return_window_end: toIsoOrNull(warrantyForm.returnWindowEnd),
        replacement_contact: warrantyForm.replacementContact || undefined,
        reminders_enabled: true
      };
      const lifecycleResp = await fetch(`${API_BASE}/products/${productId}/lifecycle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(lifecyclePayload)
      });
      if (!lifecycleResp.ok) {
        const errBody = await lifecycleResp.json().catch(() => ({}));
        throw new Error(errBody?.detail || 'Failed to save lifecycle');
      }
      if (warrantyForm.invoiceNumber || warrantyForm.invoiceUrl || warrantyForm.invoiceTotal) {
        const invoicePayload = {
          invoice_number: warrantyForm.invoiceNumber || undefined,
          invoice_url: warrantyForm.invoiceUrl || undefined,
          invoice_total: warrantyForm.invoiceTotal ? Number(warrantyForm.invoiceTotal) : undefined,
          invoice_date: toIsoOrNull(warrantyForm.purchaseDate)
        };
        const invoiceResp = await fetch(`${API_BASE}/products/${productId}/invoices`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(invoicePayload)
        });
        if (!invoiceResp.ok) {
          const errBody = await invoiceResp.json().catch(() => ({}));
          throw new Error(errBody?.detail || 'Failed to save invoice');
        }
      }
      setWarrantyMessage('Warranty reminder saved!');
      setWarrantyForm(createDefaultWarrantyForm());
      loadProductCareSummary();
      loadServerProducts();
      fetchDashboardNotifications();
    } catch (err) {
      setWarrantyError(err.message || 'Failed to save warranty reminder.');
    } finally {
      setWarrantySaving(false);
    }
  }, [API_BASE, warrantyForm, loadProductCareSummary, loadServerProducts, fetchDashboardNotifications, findExistingProductByName, resolveExistingProductId]);

  const updateWarrantyField = useCallback((field, value) => {
    setWarrantyForm((prev) => ({ ...prev, [field]: value }));
  }, []);

  const handleWarrantyPurchaseDateChange = useCallback((value) => {
    setWarrantyForm((prev) => {
      const next = { ...prev, purchaseDate: value };
      if (prev.warrantyDurationMonths) {
        const derived = addMonthsToDate(value, prev.warrantyDurationMonths);
        if (derived) next.warrantyExpiresAt = derived;
      }
      return next;
    });
  }, []);

  const handleWarrantyExpiryDateChange = useCallback((value) => {
    setWarrantyForm((prev) => ({ ...prev, warrantyExpiresAt: value, warrantyDurationMonths: '' }));
  }, []);

  const handleWarrantyDurationMonthsChange = useCallback((value) => {
    setWarrantyForm((prev) => {
      const derived = addMonthsToDate(prev.purchaseDate, value);
      return {
        ...prev,
        warrantyDurationMonths: value,
        warrantyExpiresAt: derived || prev.warrantyExpiresAt
      };
    });
  }, []);

  const purgeWarrantyCacheKeys = useCallback(() => {
    try {
      localStorage.removeItem('economind_manual_warranty_product_id');
      localStorage.removeItem('economind_manual_warranty_product_name');
      localStorage.removeItem('economind_manual_warranty_lifecycle_id');
      localStorage.removeItem('economind_manual_warranty_invoice_id');
      localStorage.removeItem('economind_manual_warranty_payload');
    } catch (err) {
      console.warn('Unable to clear local warranty cache', err);
    }
  }, []);

  useEffect(() => {
    purgeWarrantyCacheKeys();
  }, [purgeWarrantyCacheKeys]);

  const clearWarrantyCache = useCallback(() => {
    purgeWarrantyCacheKeys();
    setWarrantyForm(createDefaultWarrantyForm());
    setWarrantyMessage('Warranty cache cleared.');
    setWarrantyError('');
  }, [purgeWarrantyCacheKeys]);


  // ---- Helpers & computations for Transactions tab ----
  const persistBudgets = (limits) => {
    try { localStorage.setItem('economind_category_limits', JSON.stringify(limits || {})); } catch {}
  };
  const persistOverallBudget = (value) => {
    try { if (value === '' || value === null) localStorage.removeItem('economind_overall_budget'); else localStorage.setItem('economind_overall_budget', String(value)); } catch {}
  };

  const monthKey = (d) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;
  const startOfMonth = (d) => new Date(d.getFullYear(), d.getMonth(), 1);
  const daysInMonth = (d) => new Date(d.getFullYear(), d.getMonth()+1, 0).getDate();
  const isSameMonth = (a,b) => a.getFullYear()===b.getFullYear() && a.getMonth()===b.getMonth();

  const toDateObj = (t) => {
    try { return new Date(t.date || t.created_at || t.timestamp || t.purchase_date || t.order_date || new Date()); } catch { return new Date(); }
  };

  const computeMonthlyTotals = (tx) => {
    const byMonth = {};
    tx.forEach(t => {
      const d = toDateObj(t);
      const k = monthKey(d);
      byMonth[k] = (byMonth[k]||0) + Number(t.amount || t.total || 0);
    });
    return byMonth;
  };

  const computeCategoryMonthTotals = (tx) => {
    const map = {};
    tx.forEach(t => {
      const d = toDateObj(t);
      const m = monthKey(d);
      const c = t.category || 'Uncategorized';
      map[m] = map[m] || {};
      map[m][c] = (map[m][c]||0) + Number(t.amount || 0);
    });
    return map;
  };

  const computeCurrentMonthProjection = () => {
    const now = new Date();
    const current = transactions.filter(t => isSameMonth(toDateObj(t), now));
    const spent = current.reduce((s,t)=>s+Number(t.amount||0),0);
    const day = now.getDate();
    const totalDays = daysInMonth(now);
    const dailyAvg = day>0 ? spent / day : 0;
    const projected = dailyAvg * totalDays;
    return { spent, projected, totalDays, day };
  };

  const computeWeeklyBins = (tx, lookbackDays=28) => {
    const now = new Date();
    const bins = [0,0,0,0];
    tx.forEach(t => {
      const d = toDateObj(t);
      const diff = Math.floor((now - d)/(1000*60*60*24));
      if (diff>=0 && diff<lookbackDays) {
        const idx = Math.floor(diff/7);
        bins[idx] += Number(t.amount||0);
      }
    });
    return bins.reverse();
  };

  const allCategories = () => {
    const set = new Set((transactions||[]).map(t => t.category || 'Uncategorized'));
    return Array.from(set);
  };

  const monthToDateByCategory = () => {
    const now = new Date();
    const acc = {};
    transactions.forEach(t => {
      const d = toDateObj(t);
      if (isSameMonth(d, now)) {
        const c = t.category || 'Uncategorized';
        acc[c] = (acc[c]||0) + Number(t.amount||0);
      }
    });
    return acc;
  };

  const recomputeBudgetSignals = () => {
    const { projected } = computeCurrentMonthProjection();
    const bud = parseFloat(overallBudget);
    if (overallBudget && !Number.isNaN(bud)) {
      if (projected > bud) {
        setBudgetNote(`⚠️ You may overspend this month. Projected: ₹${Math.round(projected).toLocaleString()} vs Budget: ₹${Math.round(bud).toLocaleString()}`);
      } else {
        setBudgetNote(`✅ On track. Projected: ₹${Math.round(projected).toLocaleString()} vs Budget: ₹${Math.round(bud).toLocaleString()}`);
      }
    } else {
      setBudgetNote('Set a monthly budget to receive overspend alerts.');
    }

    const recs = [];
    const cm = computeCategoryMonthTotals(transactions);
    const keys = Object.keys(cm).sort();
    if (keys.length >= 3) {
      const last = cm[keys[keys.length-1]];
      const prev = cm[keys[keys.length-2]];
      const utilNow = (last && last['Utilities']) || 0;
      const utilPrev = (prev && prev['Utilities']) || 0;
      if (utilPrev>0 && utilNow > utilPrev*1.2) {
        recs.push('Your electricity/utilities bill is increasing. Consider switching to an optimized plan.');
      }
      const foodNow = (last && (last['Food']||last['food'])) || 0;
      const foodPrev = (prev && (prev['Food']||prev['food'])) || 0;
      if (foodPrev>0 && foodNow > foodPrev*1.15) {
        recs.push('Your monthly food expense is rising; consider setting a lower limit.');
      }
    }
    setSmartRecs(recs);
  };

  // ---- New Helpers: Shopping Suggestions, Alerts, Income & Gamification ----
  const generateShoppingSuggestions = () => {
    try {
      const suggestions = [];
      const now = Date.now();
      // Heuristic: items bought > 300 days ago (category Shopping) => renewal suggestion
      const oldShopping = transactions.filter(t => {
        const d = toDateObj(t); return (t.category||'').toLowerCase()==='shopping' && (now - d.getTime())/(1000*60*60*24) > 300;
      });
      const uniqueOld = new Set();
      oldShopping.forEach(t => { const key = (t.description||'').split(' ').slice(0,2).join(' ').toLowerCase(); if (!uniqueOld.has(key) && key.trim()) { uniqueOld.add(key); suggestions.push(`You bought "${t.description}" about ${(Math.round((now - new Date(t.date).getTime())/(1000*60*60*24))/30)||12} months ago – you might consider a refresh.`); } });
      // Cheaper similar phone suggestion: look for word 'phone' in description; compare with personalizedOffers
      const phoneTx = transactions.filter(t => (t.description||'').toLowerCase().includes('phone'));
      if (phoneTx.length && personalizedOffers && personalizedOffers.length) {
        const avgPhoneSpend = phoneTx.reduce((s,t)=>s+Number(t.amount||0),0)/phoneTx.length;
        const cheaper = personalizedOffers.find(o => o.price && Number(o.price) < avgPhoneSpend*0.85);
        if (cheaper) suggestions.push(`A similar phone is available at ₹${cheaper.price} (~${Math.round((1 - (cheaper.price/avgPhoneSpend))*100)}% cheaper than your previous average).`);
      }
      setPersonalizedShoppingSuggestions(suggestions.slice(0,5));
    } catch { setPersonalizedShoppingSuggestions([]); }
  };

  const generateSmartAlerts = () => {
    const alerts = [];
    const now = new Date();
    const weekStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()-6);
    const prevWeekStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()-13);
    const prevWeekEnd = new Date(now.getFullYear(), now.getMonth(), now.getDate()-7);
    const catWeek = {}; const catPrevWeek = {};
    transactions.forEach(t => {
      const d = toDateObj(t);
      const cat = (t.category||'Uncategorized');
      if (d>=weekStart && d<=now) catWeek[cat]=(catWeek[cat]||0)+Number(t.amount||0);
      if (d>=prevWeekStart && d<=prevWeekEnd) catPrevWeek[cat]=(catPrevWeek[cat]||0)+Number(t.amount||0);
    });
    Object.entries(catWeek).forEach(([cat,val])=>{
      const prev = catPrevWeek[cat]||0;
      if (prev>0) {
        const inc = ((val-prev)/prev)*100;
        if (inc >= 30) alerts.push(`Your ${cat.toLowerCase()} expenses are ${inc.toFixed(1)}% higher this week.`);
      }
    });
    // Bill shock: utilities or mobile vs last month
    const monthlyTotals = computeCategoryMonthTotals(transactions);
    const months = Object.keys(monthlyTotals).sort();
    if (months.length>=2) {
      const last = monthlyTotals[months[months.length-1]];
      const prev = monthlyTotals[months[months.length-2]];
      const mobileCats = ['Mobile','Utilities','Electricity','Phone'];
      mobileCats.forEach(mc => {
        const l = (last&&last[mc])||0; const p=(prev&&prev[mc])||0;
        if (p>0 && l>p*1.25) alerts.push(`Bill shock: Your ${mc.toLowerCase()} spend is unusually high compared to last month.`);
      });
    }
    // Low balance prediction
    const balStart = parseFloat(startingBalance);
    const threshold = parseFloat(balanceThreshold);
    if (!Number.isNaN(balStart) && !Number.isNaN(threshold) && threshold>0) {
      const monthSpend = computeCurrentMonthProjection().projected;
      const totalIncome = incomeEntries.reduce((s,i)=>s+Number(i.amount||0),0);
      const projectedBalance = balStart + totalIncome - monthSpend;
      if (projectedBalance < threshold) alerts.push(`Low balance forecast: projected end-of-month balance ₹${Math.round(projectedBalance).toLocaleString()} below threshold ₹${Math.round(threshold).toLocaleString()}.`);
    }
    setSmartAlerts(alerts);
  };

  const addIncomeEntry = (e) => {
    e.preventDefault();
    const amt = parseFloat(newIncome.amount);
    if (Number.isNaN(amt) || amt<=0) return alert('Income amount must be positive.');
    const entry = { id: Date.now(), amount: amt, source: newIncome.source, date: newIncome.date };
    const next = [...incomeEntries, entry];
    setIncomeEntries(next);
    localStorage.setItem('economind_income_entries', JSON.stringify(next));
    setNewIncome({ amount:'', source:'Salary', date: new Date().toISOString().split('T')[0] });
  };

  const persistBalanceSettings = (bal, thresh) => {
    try { if (bal!==undefined) localStorage.setItem('economind_starting_balance', String(bal)); if (thresh!==undefined) localStorage.setItem('economind_balance_threshold', String(thresh)); } catch {}
  };

  const toggleChallenge = (key) => {
    let next;
    if (activeChallenges.includes(key)) next = activeChallenges.filter(c=>c!==key); else next = [...activeChallenges, key];
    setActiveChallenges(next);
    localStorage.setItem('economind_active_challenges', JSON.stringify(next));
    // Initialize status
    setChallengeStatus(cs => { const updated = { ...cs, [key]: { started: Date.now(), succeeded: null, failed: null } }; localStorage.setItem('economind_challenge_status', JSON.stringify(updated)); return updated; });
  };

  const evaluateChallenges = () => {
    // Simple evaluation: If No Food Delivery Day active and any transaction today with category Food => fail
    const todayStr = new Date().toISOString().slice(0,10);
    setChallengeStatus(cs => {
      const updated = { ...cs };
      if (activeChallenges.includes('no_food_delivery_day')) {
        const foodToday = transactions.some(t => (t.category||'').toLowerCase().includes('food') && (t.date||'').startsWith(todayStr));
        if (foodToday && !updated['no_food_delivery_day']?.failed) updated['no_food_delivery_day'] = { ...(updated['no_food_delivery_day']||{}), failed: Date.now() };
      }
      if (activeChallenges.includes('zero_spending_weekend')) {
        const today = new Date();
        const isWeekend = [0,6].includes(today.getDay());
        if (isWeekend) {
          const anySpend = transactions.some(t => (t.date||'').startsWith(todayStr));
          if (anySpend && !updated['zero_spending_weekend']?.failed) updated['zero_spending_weekend'] = { ...(updated['zero_spending_weekend']||{}), failed: Date.now() };
        }
      }
      localStorage.setItem('economind_challenge_status', JSON.stringify(updated));
      return updated;
    });
  };

  const rewardDailyCheckIn = () => {
    const todayStr = new Date().toISOString().slice(0,10);
    if (lastCheckIn !== todayStr) {
      // Update streak: increment if yesterday was last check-in, else reset to 1
      const yesterdayStr = new Date(Date.now() - 24*60*60*1000).toISOString().slice(0,10);
      const nextStreak = lastCheckIn === yesterdayStr ? (Number(checkInStreak)||0) + 1 : 1;
      setCheckInStreak(nextStreak);
      localStorage.setItem('economind_checkin_streak', String(nextStreak));
      const nextCoins = coins + 5; // 5 coins reward
      setCoins(nextCoins); setLastCheckIn(todayStr);
      localStorage.setItem('economind_coins', String(nextCoins));
      localStorage.setItem('economind_last_checkin', todayStr);
    }
  };

  // Recompute dynamic sections when transactions or related states change
  useEffect(() => {
    if (activeTab==='transactions') {
      generateShoppingSuggestions();
      generateSmartAlerts();
      evaluateChallenges();
    }
  }, [transactions, personalizedOffers, activeTab, startingBalance, balanceThreshold, incomeEntries, overallBudget, categoryLimits]);

  useEffect(() => {
    if (activeTab === 'transactions') {
      recomputeBudgetSignals();
    }
  }, [activeTab, transactions, overallBudget, categoryLimits]);

  const handleSetCategoryLimit = (cat, value) => {
    const v = value === '' ? '' : Number(value);
    const next = { ...(categoryLimits||{}), [cat]: value === '' ? '' : v };
    setCategoryLimits(next);
    persistBudgets(next);
  };

  const handleAsk = () => {
    const qRaw = (chatQuestion||'').trim();
    if (!qRaw) return;
    const lower = qRaw.toLowerCase();
    // Append user message
    setChatMessages(prev => [...prev, { role:'user', text:qRaw }]);
    const answer = getAnswerForQuestion(qRaw);
    // Help mode special handling
    if (/^help[.?]*$/.test(lower)) {
      // Parse dynamic lines (skip header line)
      const lines = answer.split('\n').filter((_,i)=>i>0); // index 0 is header
      setHelpSuggestions(lines);
      setHelpMode(true);
      setChatAnswer('');
      return;
    }
    setHelpMode(false);
    setHelpSuggestions([]);
    setChatAnswer(answer);
    setChatMessages(prev => [...prev, { role:'assistant', text: answer }]);
  };

  const getAnswerForQuestion = (qRaw) => {
    const q = (qRaw||'').toLowerCase().trim();
    if (!q) return 'Ask me about your spending.';
    let m;
    // HELP: provide extended Q&A set when user types help / help.. / help? etc.
    if (/^help[.?]*$/.test(q)) {
      // Collect dynamic metrics once
      const now = new Date();
      const monthTx = transactions.filter(t=> isSameMonth(toDateObj(t), now));
      const byDay = {};
      monthTx.forEach(t=>{ const d = toDateObj(t); const k = d.toISOString().slice(0,10); byDay[k]=(byDay[k]||0)+Number(t.amount||0); });
      const dailyTotals = Object.values(byDay);
      const monthTotal = dailyTotals.reduce((s,v)=>s+v,0);
      const meanDaily = dailyTotals.length? monthTotal/dailyTotals.length : 0;
      const variance = dailyTotals.length? dailyTotals.reduce((s,v)=>s+Math.pow(v-meanDaily,2),0)/dailyTotals.length : 0;
      const stdDev = Math.sqrt(variance);
      // Last 6 months trend
      const monthlyTotals = (()=>{ const map={}; transactions.forEach(t=>{ const d=toDateObj(t); const k=monthKey(d); map[k]=(map[k]||0)+Number(t.amount||0); }); return map; })();
      const sortedMonths = Object.keys(monthlyTotals).sort().slice(-6);
      const trendLine = sortedMonths.map(mk=> `${mk}: ₹${Math.round(monthlyTotals[mk]).toLocaleString()}`).join(' | ');
      // Biggest transaction this month
      const biggestTx = monthTx.reduce((best,t)=> Number(t.amount||0) > Number(best.amount||0)? t: best, {});
      // Average daily spend (calendar days elapsed this month)
      const daysElapsed = now.getDate();
      const avgDailyCalendar = daysElapsed? monthTotal/daysElapsed : 0;
      // Budget exhaustion estimation
      let budgetExhaustMsg = 'No overall budget set.';
      if (overallBudget && !Number.isNaN(parseFloat(overallBudget)) && avgDailyCalendar>0) {
        const remaining = parseFloat(overallBudget) - monthTotal;
        if (remaining <= 0) budgetExhaustMsg = 'Budget exceeded already.'; else {
          const daysUntil = Math.ceil(remaining / avgDailyCalendar);
          budgetExhaustMsg = `${daysUntil} day(s) until budget exhaustion at current pace.`;
        }
      }
      // Category overspending risks (>=80% of limit)
      const riskCats = [];
      if (categoryLimits) {
        const monthCatMap = {};
        monthTx.forEach(t=>{ const c=t.category||'Uncategorized'; monthCatMap[c]=(monthCatMap[c]||0)+Number(t.amount||0); });
        Object.entries(categoryLimits).forEach(([c,lim])=>{
          if (lim && monthCatMap[c] && monthCatMap[c] >= 0.8 * lim) {
            riskCats.push(`${c} (${Math.round((monthCatMap[c]/lim)*100)}%)`);
          }
        });
      }
      const riskMsg = riskCats.length? riskCats.join(', ') : 'None approaching limits.';
      // Lowest spending category this month (among categories with >0)
      const catSpendPairs = (()=>{ const map={}; monthTx.forEach(t=>{ const c=t.category||'Uncategorized'; map[c]=(map[c]||0)+Number(t.amount||0); }); return Object.entries(map).filter(([,v])=>v>0).sort((a,b)=>a[1]-b[1]); })();
      const lowestCat = catSpendPairs[0];
      // Compare food vs utilities
      const foodSpend = monthTx.filter(t=>(t.category||'').toLowerCase().includes('food')).reduce((s,t)=>s+Number(t.amount||0),0);
      const utilSpend = monthTx.filter(t=>(t.category||'').toLowerCase().includes('util')).reduce((s,t)=>s+Number(t.amount||0),0);
      // Project end-of-month total (reuse computeCurrentMonthProjection)
      const { projected } = computeCurrentMonthProjection();
      // Median transaction value this month
      const sortedAmts = monthTx.map(t=>Number(t.amount||0)).sort((a,b)=>a-b);
      const median = sortedAmts.length? (sortedAmts.length%2? sortedAmts[(sortedAmts.length-1)/2] : (sortedAmts[sortedAmts.length/2 -1] + sortedAmts[sortedAmts.length/2])/2) : 0;
      // Volatility score: stdDev / meanDaily (normalized)
      const volatility = meanDaily>0? stdDev/meanDaily : 0;
      const volLabel = volatility>1.2? 'High' : volatility>0.6? 'Moderate' : 'Low';
      // Build multi-line help response
      const lines = [
        'Help topics (auto-generated):',
        `1. Spending trend last 6 months -> ${trendLine || 'Insufficient data'}`,
        `2. Biggest transaction this month -> ${biggestTx.amount? `₹${Math.round(biggestTx.amount).toLocaleString()} (${biggestTx.description||'No description'})` : 'No data'}`,
        `3. Average daily spend (calendar) -> ₹${Math.round(avgDailyCalendar).toLocaleString()}`,
        `4. Days until budget exhaustion -> ${budgetExhaustMsg}`,
        `5. Category overspending risks -> ${riskMsg}`,
        `6. Lowest spending category -> ${lowestCat? `${lowestCat[0]} (₹${Math.round(lowestCat[1]).toLocaleString()})` : 'No data'}`,
        `7. Food vs Utilities this month -> Food ₹${Math.round(foodSpend).toLocaleString()} | Utilities ₹${Math.round(utilSpend).toLocaleString()}`,
        `8. Projected end-of-month total -> ₹${Math.round(projected).toLocaleString()}`,
        `9. Median transaction value (month) -> ₹${Math.round(median).toLocaleString()}`,
        `10. Spending volatility score -> ${volLabel} (${volatility.toFixed(2)})`
      ];
      return lines.join('\n');
    }
    // Q1
    if ((m = q.match(/how much did i spend on ([a-z\s]+) last week\??/))) {
      const cat = m[1].trim().replace(/\s+/g,' ');
      const now = new Date();
      const lastWeekStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()-7);
      const total = transactions.reduce((s,t)=>{
        const d = toDateObj(t);
        const c = (t.category||'').toLowerCase();
        return (d>=lastWeekStart && d<=now && c.includes(cat)) ? s + Number(t.amount||0) : s;
      },0);
      return `You spent ₹${Math.round(total).toLocaleString()} on ${cat} last week.`;
    }
    // Q2
    if (q.includes('most expensive month')) {
      const thisYear = new Date().getFullYear();
      const byMonth = {};
      transactions.forEach(t=>{
        const d = toDateObj(t);
        if (d.getFullYear()===thisYear) {
          const k = monthKey(d);
          byMonth[k]=(byMonth[k]||0)+Number(t.amount||0);
        }
      });
      let bestK=null, bestV=-Infinity;
      Object.entries(byMonth).forEach(([k,v])=>{ if (v>bestV){bestV=v; bestK=k;} });
      if (bestK) {
        return `Most expensive month: ${bestK} with ₹${Math.round(bestV).toLocaleString()}.`;
      }
      return 'Not enough data to determine the most expensive month.';
    }
    // Q3: top categories this month
    if (q.includes('top 3 categories') || q.includes('top three categories')) {
      const now = new Date();
      const map = {};
      transactions.forEach(t=>{
        const d = toDateObj(t);
        if (isSameMonth(d, now)) {
          const c = t.category || 'Uncategorized';
          map[c] = (map[c]||0) + Number(t.amount||0);
        }
      });
      const ranked = Object.entries(map).sort((a,b)=>b[1]-a[1]).slice(0,3);
      if (ranked.length===0) return 'No spending recorded this month.';
      return 'Top categories this month: ' + ranked.map(([c,v])=>`${c} (₹${Math.round(v).toLocaleString()})`).join(', ') + '.';
    }
    // Q4: budget track
    if (q.includes('on track with my budget') || q.includes('on track for my budget')) {
      const { projected } = computeCurrentMonthProjection();
      const bud = parseFloat(overallBudget);
      if (!overallBudget || Number.isNaN(bud)) return 'Please set a monthly budget to assess your track.';
      if (projected > bud) return `Projected spend ₹${Math.round(projected).toLocaleString()} exceeds budget ₹${Math.round(bud).toLocaleString()}. Consider reducing discretionary categories.`;
      return `Projected spend ₹${Math.round(projected).toLocaleString()} is within budget ₹${Math.round(bud).toLocaleString()}.`;
    }
    // Q5: weekly breakdown
    if (q.includes('weekly breakdown')) {
      const bins = computeWeeklyBins(transactions);
      return 'Weekly breakdown (last 4 weeks): ' + bins.map((v,i)=>`W${i+1} ₹${Math.round(v).toLocaleString()}`).join(' • ');
    }
    return "I can answer: 'How much did I spend on food last week?', 'Show my most expensive month this year', 'Top 3 categories this month', 'Am I on track with my budget?', or 'Weekly breakdown (last 4 weeks)'.";
  };

  const exportCsv = () => {
    const rows = [['id','amount','description','category','date']].concat(
      (transactions||[]).map(t=>[t.id, t.amount, t.description, t.category, toDateObj(t).toISOString().slice(0,10)])
    );
    const csv = rows.map(r=>r.map(x=>`"${String(x??'').replace(/"/g,'""')}"`).join(',')).join('\n');
    const blob = new Blob([csv], {type:'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href=url; a.download='transactions.csv'; a.click();
    URL.revokeObjectURL(url);
  };

  const exportCategorySummaryCsv = () => {
    const byMonth = computeCategoryMonthTotals(transactions);
    const months = Object.keys(byMonth).sort();
    const cats = Array.from(new Set([].concat(...months.map(m=>Object.keys(byMonth[m])))));
    const header = ['month', ...cats];
    const rows = [header];
    months.forEach(m=>{ rows.push([m, ...cats.map(c=>byMonth[m][c]||0)]); });
    const csv = rows.map(r=>r.map(x=>`"${String(x??'').replace(/"/g,'""')}"`).join(',')).join('\n');
    const blob = new Blob([csv], {type:'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href=url; a.download='category_summary.csv'; a.click();
    URL.revokeObjectURL(url);
  };

  const printReport = () => {
    // Enhanced professional PDF-ready report (month-wise & week-wise with transaction detail)
    const monthTotals = computeMonthlyTotals(transactions);
    const months = Object.keys(monthTotals).sort();
    const grandTotal = Object.values(monthTotals).reduce((s,v)=>s+v,0);

    // Helper: group transactions by month and week-in-month
    const grouped = (() => {
      const map = {};
      transactions.forEach(t => {
        const d = toDateObj(t);
        const mKey = monthKey(d);
        const weekNum = Math.floor((d.getDate()-1)/7)+1; // Week 1 starts day 1
        map[mKey] = map[mKey] || { weeks: {}, monthTotal: 0 };
        map[mKey].weeks[weekNum] = map[mKey].weeks[weekNum] || [];
        map[mKey].weeks[weekNum].push(t);
        map[mKey].monthTotal += Number(t.amount||0);
      });
      return map;
    })();

    // Open printable window
    const w = window.open('', '_blank');
    if (!w) return;
    const esc = (s) => String(s||'').replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
    w.document.write(`<html><head><title>EconoMind Financial Report</title>
      <style>
        body { font-family: system-ui, -apple-system, Segoe UI, Roboto, Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif; margin:32px; color:#1f2937; }
        h1 { margin:0 0 4px; font-size:28px; letter-spacing:.5px; }
        h2 { margin:32px 0 12px; font-size:20px; color:#111827; }
        h3 { margin:20px 0 8px; font-size:16px; color:#111827; }
        p.meta { margin:4px 0 18px; font-size:13px; color:#4b5563; }
        .summary-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(180px,1fr)); gap:14px; margin:20px 0 8px; }
        .card { background:#ffffff; border:1px solid #e5e7eb; border-radius:10px; padding:14px 16px; box-shadow:0 3px 9px rgba(0,0,0,0.04); }
        table { width:100%; border-collapse:collapse; margin:12px 0 16px; font-size:13px; }
        th, td { border:1px solid #e5e7eb; padding:6px 8px; vertical-align:top; }
        th { background:#f3f4f6; text-align:left; font-weight:600; }
        .month-header { display:flex; justify-content:space-between; align-items:center; margin-top:28px; }
        .badge { display:inline-block; background:#1d4ed8; color:#fff; padding:2px 8px; border-radius:14px; font-size:11px; }
        .week-block { border:1px solid #e5e7eb; border-radius:8px; padding:10px 12px; margin:10px 0 14px; background:#f9fafb; }
        .week-title { font-size:13px; font-weight:600; color:#374151; margin-bottom:6px; }
        .totals-row { background:#f9fafb; font-weight:600; }
        .footer { margin-top:40px; font-size:11px; text-align:center; color:#6b7280; }
        @media print { button#printBtn { display:none; } body { margin:8mm; } }
        .tx-desc { font-weight:500; color:#111827; }
        .tx-cat { font-size:11px; color:#6b7280; }
      </style>
    </head><body>`);
    w.document.write(`<button id="printBtn" onclick="window.print()" style="position:fixed;top:12px;right:12px;padding:8px 14px;background:#1d4ed8;color:#fff;border:none;border-radius:6px;cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,.25)">⬇️ Save / Print PDF</button>`);
    w.document.write(`<h1>EconoMind Financial Report</h1>`);
    w.document.write(`<p class="meta">Generated ${new Date().toLocaleString()} • Total Transactions: ${transactions.length} • Grand Total: ₹${Math.round(grandTotal).toLocaleString()}</p>`);

    // High-level monthly totals table
    w.document.write('<h2>Monthly Totals Overview</h2>');
    w.document.write('<table><thead><tr><th>Month</th><th>Total (₹)</th><th>Percentage of Grand Total</th><th>Transaction Count</th></tr></thead><tbody>');
    months.forEach(m => {
      const total = monthTotals[m];
      const count = (grouped[m]?.monthTotal ? grouped[m].weeks : {});
      const txCount = Object.values(grouped[m].weeks).reduce((s,arr)=>s+arr.length,0);
      w.document.write(`<tr><td>${m}</td><td>₹${Math.round(total).toLocaleString()}</td><td>${grandTotal?((total/grandTotal)*100).toFixed(1):'0.0'}%</td><td>${txCount}</td></tr>`);
    });
    w.document.write('</tbody></table>');

    // Detailed month & week sections
    months.forEach(m => {
      const monthData = grouped[m];
      if (!monthData) return;
      w.document.write(`<div class="month-header"><h2>${m}</h2><span class="badge">₹${Math.round(monthData.monthTotal).toLocaleString()}</span></div>`);
      const weekNums = Object.keys(monthData.weeks).sort((a,b)=>Number(a)-Number(b));
      weekNums.forEach(wn => {
        const weekTx = monthData.weeks[wn];
        const weekTotal = weekTx.reduce((s,t)=>s+Number(t.amount||0),0);
        w.document.write(`<div class="week-block"><div class="week-title">Week ${wn} • ₹${Math.round(weekTotal).toLocaleString()} • ${weekTx.length} tx</div>`);
        w.document.write('<table><thead><tr><th>Date</th><th>Description</th><th>Category</th><th>Amount (₹)</th></tr></thead><tbody>');
        weekTx.sort((a,b)=> new Date(a.date) - new Date(b.date)).forEach(t => {
          w.document.write(`<tr><td>${esc(toDateObj(t).toISOString().slice(0,10))}</td><td><span class="tx-desc">${esc(t.description)}</span><br/><span class="tx-cat">${esc(t.category||'Uncategorized')}</span></td><td>${esc(t.category||'Uncategorized')}</td><td style="text-align:right">₹${Math.round(Number(t.amount||0)).toLocaleString()}</td></tr>`);
        });
        w.document.write(`<tr class="totals-row"><td colspan="3">Week ${wn} Total</td><td style="text-align:right">₹${Math.round(weekTotal).toLocaleString()}</td></tr>`);
        w.document.write('</tbody></table></div>');
      });
    });

    w.document.write('<div class="footer">Report generated by EconoMind • Browser Print to save as PDF.</div>');
    w.document.write('</body></html>');
    w.document.close();
  };

  // Initialize tab from route state or query (one-time)
  useEffect(() => {
    try {
      const allowed = new Set(['overview','transactions','products','ecommerce','search','searchAlpha','deals','ai','integrations']);
      const stateTab = location?.state && location.state.tab;
      const urlTab = (() => {
        try { return new URLSearchParams(location.search).get('tab'); } catch { return null; }
      })();
      const initialTab = stateTab || urlTab;
      if (initialTab && allowed.has(initialTab)) {
        setActiveTab(initialTab);
      }
    } catch {}
  }, []);

  // Build lightweight AI-style insights from local state
  const generateAiInsights = () => {
    try {
      const insights = [];

      // Products snapshot
      if (products && products.length > 0) {
        const totalValue = products.reduce((sum, p) => sum + (Number(p.price) * Number(p.quantity || 1)), 0);
        const vendorCount = new Set(products.map(p => p.vendor).filter(Boolean)).size;
        const categoryCount = new Set(products.map(p => p.category).filter(Boolean)).size;
        insights.push(`You track ${products.length} products across ${vendorCount} vendors and ${categoryCount} categories (≈ ₹${Math.round(totalValue).toLocaleString()} value).`);

        const topVendor = (() => {
          const counts = products.reduce((acc, p) => { const v = p.vendor || 'Other'; acc[v] = (acc[v]||0)+1; return acc; }, {});
          return Object.entries(counts).sort((a,b)=>b[1]-a[1])[0]?.[0];
        })();
        if (topVendor) insights.push(`Most of your items come from ${topVendor}. We’ll prioritize matching deals from this vendor.`);
      } else {
        insights.push('Start by adding a few products or importing Gmail purchases to unlock smarter suggestions.');
      }

      // Interest signals
      if (interestsProfile && ((interestsProfile.categories||[]).length>0 || (interestsProfile.brands||[]).length>0)) {
        const topCat = (interestsProfile.categories||[])[0]?.category;
        const topBrand = (interestsProfile.brands||[])[0]?.brand;
        if (topCat) insights.push(`You’re trending toward ${topCat}. Expect more category-focused recommendations.`);
        if (topBrand) insights.push(`Brand affinity detected for ${topBrand}. We’ll surface better brand-specific offers.`);
      } else if (interestFeed && interestFeed.length > 0) {
        insights.push('New interest signals detected from your activity. Personalized offers will refine over time.');
      } else {
        insights.push('Tip: Run a Chrome scan or connect Gmail to boost personalization accuracy.');
      }

      // Search/personalized context
      if (searchResults && searchResults.length > 0) {
        insights.push(`Found ${searchResults.length} matching deals for your recent search. Use filters to narrow results.`);
      }
      if (personalizedOffers && personalizedOffers.length > 0) {
        insights.push(`We prepared ${personalizedOffers.length} personalized offers in the For You section.`);
      }

      setAiInsights(insights);
    } catch {
      // Fallback message on any unexpected issue
      setAiInsights(['Insights are warming up. Try again in a moment.']);
    }
  };

  // ----- Deals: Refresh interest-based deals -----
  const refreshInterestDeals = async () => {
    if (dealsLoading) return;
    setDealsLoading(true);
    setDealsError(null);
    try {
      const res = await fetchInterestDeals({ apiBase: API_BASE, userId: USER_ID, maxTerms: 6, maxPerInterest: 6 });
      setInterestDeals(res.deals || []);
      setDealsTermsUsed(res.termsUsed || []);
      setDealsLastRefreshed(res.lastRefreshed || new Date().toISOString());
      if (res.error) setDealsError(res.error);
    } catch (err) {
      setDealsError((err && err.message) || 'Failed to refresh deals');
    } finally {
      setDealsLoading(false);
    }
  };

  // Preload cached deals when opening the Deals tab
  useEffect(() => {
    if (activeTab === 'deals') {
      const cached = loadCachedDeals();
      if (cached && Array.isArray(cached.deals) && cached.deals.length > 0) {
        setInterestDeals(cached.deals);
        setDealsTermsUsed(cached.terms || []);
        setDealsLastRefreshed(cached.lastRefreshed || null);
      } else {
        refreshInterestDeals();
      }
    }
  }, [activeTab]);

  // ----- Personalization & Interests -----
  const loadPersonalization = async () => {
    try {
      const resp = await fetch(`${API_BASE}/enhanced/personalized-offers/${USER_ID}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      setPersonalizedOffers(data.personalized_offers || data.personalized || []);
      setInterestsProfile(data.interests || null);
    } catch (e) {
      // Non-fatal
      setPersonalizedOffers([]);
    }
  };

  const loadInterestFeed = async () => {
    try {
      const limit = 8;
      const resp = await fetch(`${API_BASE}/enhanced/interest-feed/${USER_ID}?limit=${limit}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      setInterestFeed(data.notifications || []);
    } catch (e) {
      setInterestFeed([]);
    } finally {
      setInterestFeedLoading(false);
    }
  };

  // ----- Settings / Chrome Scan helpers -----
  const loadSettings = async () => {
    setSettingsLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/enhanced/settings/${USER_ID}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      setSettings({
        chrome_daily_scan_enabled: !!data.chrome_daily_scan_enabled,
        chrome_profile: data.chrome_profile || 'Default',
        chrome_scan_limit: data.chrome_scan_limit || 5000,
      });
    } catch (e) {
      // Keep defaults on failure
    } finally {
      setSettingsLoading(false);
    }
  };

  const updateSettings = async (changes) => {
    setSettingsLoading(true);
    try {
      const payload = { ...settings, ...changes };
      const resp = await fetch(`${API_BASE}/enhanced/settings/${USER_ID}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const s = data.settings || payload;
      setSettings({
        chrome_daily_scan_enabled: !!s.chrome_daily_scan_enabled,
        chrome_profile: s.chrome_profile || 'Default',
        chrome_scan_limit: s.chrome_scan_limit || 5000,
      });
    } catch (e) {
      // Non-fatal UI update failure
    } finally {
      setSettingsLoading(false);
    }
  };

  const detectChromeProfiles = async () => {
    setProfilesLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/enhanced/chrome-profiles`);
      if (resp.ok) {
        const data = await resp.json();
        const list = Array.isArray(data.profiles) ? data.profiles : [];
        setProfiles(list);
        if (!settings.chrome_profile && list.length > 0) {
          const first = list[0].name || 'Default';
          setSettings((s) => ({ ...s, chrome_profile: first }));
        }
      } else {
        // Fallback defaults when backend not available
        const candidates = ['Default', 'Profile 1', 'Profile 2'];
        setProfiles(candidates.map((n) => ({ name: n })));
      }
    } catch (e) {
      const candidates = ['Default', 'Profile 1', 'Profile 2'];
      setProfiles(candidates.map((n) => ({ name: n })));
    } finally {
      setProfilesLoading(false);
    }
  };

  const fetchProfileInfo = async (profileName) => {
    setProfileInfoLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/enhanced/chrome-profile-info?profile=${encodeURIComponent(profileName || settings.chrome_profile || 'Default')}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      setProfileUrlCount(typeof data.url_count === 'number' ? data.url_count : null);
    } catch (e) {
      setProfileUrlCount(null);
    } finally {
      setProfileInfoLoading(false);
    }
  };

  const runScanNow = async () => {
    if (scanRunning) return;
    setScanRunning(true);
    setScanNote('');
    try {
      const profile = settings.chrome_profile || 'Default';
      const limit = Number(settings.chrome_scan_limit) || 5000;
      const url = `${API_BASE}/enhanced/scan-chrome-history?user_id=${USER_ID}&profile=${encodeURIComponent(profile)}&limit=${limit}`;
      const resp = await fetch(url, { method: 'POST' });
      const data = await resp.json();
      if (resp.ok) {
        const added = typeof data.added === 'number' ? data.added : 0;
        const urls = typeof data.url_count === 'number' ? data.url_count : null;
        const note = data.note ? ` • ${data.note}` : '';
        setScanNote(`Added ${added} events${urls !== null ? ` • URLs: ${urls}` : ''}${note}`);
        // Refresh personalization after scan
        loadPersonalization();
        loadInterestFeed();
      } else {
        setScanNote(data?.detail || 'Scan failed');
      }
    } catch (e) {
      setScanNote('Scan failed');
    } finally {
      setScanRunning(false);
    }
  };

  const handlePlatformChange = (value) => {
    setSelectedPlatform(value);
    if (value === 'custom' && customPlatforms.length === 0) {
      setCustomPlatforms(platformOptions.map(p => p.value));
    }
  };

  const handleCustomPlatformToggle = (value) => {
    setCustomPlatforms(prev => (
      prev.includes(value)
        ? prev.filter(p => p !== value)
        : [...prev, value]
    ));
  };

  const handleProductSearch = async (e) => {
    e.preventDefault();
    if (!productSearchQuery.trim()) return;

    setSearchLoading(true);
    setSearchError('');
    setSearchResults([]);
    setSearchMeta(null);

    try {
      // Track search event (fire-and-forget)
      try {
        const paramsTrack = new URLSearchParams();
        paramsTrack.set('user_id', String(USER_ID));
        paramsTrack.set('event_type', 'search_query');
        paramsTrack.set('source', 'in-app');
        paramsTrack.set('query', productSearchQuery.trim());
        fetch(`${API_BASE}/enhanced/track-event?${paramsTrack.toString()}`, {
          method: 'POST',
          keepalive: true
        }).catch(() => {});
      } catch (trackingError) {
        console.warn('Search tracking failed:', trackingError);
      }

      const params = new URLSearchParams();
      params.set('product_name', productSearchQuery.trim());

      const isCustomSelection = selectedPlatform === 'custom';
      const isAllMode = selectedPlatform === 'all' || isCustomSelection;
      const platformParam = isCustomSelection ? 'all' : selectedPlatform;
      params.set('platform', platformParam);

      if (isCustomSelection) {
        const selections = customPlatforms.length > 0 ? customPlatforms : platformOptions.map(p => p.value);
        selections.forEach(p => params.append('platforms', p));
      }

      if (minPrice !== '' && !Number.isNaN(Number(minPrice))) {
        params.set('min_price', String(minPrice));
      }
      if (maxPrice !== '' && !Number.isNaN(Number(maxPrice))) {
        params.set('max_price', String(maxPrice));
        params.set('budget', String(maxPrice));
      }
      if (minDiscount !== '' && !Number.isNaN(Number(minDiscount))) {
        params.set('min_discount_percent', String(minDiscount));
      }
      if (maxDeliveryDays !== '' && !Number.isNaN(Number(maxDeliveryDays))) {
        params.set('max_delivery_days', String(maxDeliveryDays));
      }
      if (minPurchaseCount !== '' && !Number.isNaN(Number(minPurchaseCount))) {
        params.set('min_purchase_count', String(minPurchaseCount));
      }

      params.set('user_id', String(USER_ID));
      const url = isAllMode
        ? `${API_BASE}/enhanced/compare?${params.toString()}`
        : `${API_BASE}/enhanced/search-product?${params.toString()}`;

      const resp = await fetch(url);
      if (!resp.ok) {
        throw new Error('Failed to fetch offers');
      }

      const data = await resp.json();
      const results = data.ranked_offers || data.cheapest_offers || [];
      if (results.length > 0) {
        const meta = {
          totalOffers: data.total_offers ?? results.length,
          filteredCount: data.filtered_count ?? results.length,
          appliedFilters: data.applied_filters || {},
          bestOffer: data.best_offer || results[0] || null,
          bestExplanation: data.best_explanation || null,
        };
        setSearchResults(results);
        setSearchMeta(meta);
      } else {
        setSearchError(data.error || 'No offers found for this product.');
        setSearchMeta(null);
      }
    } catch (err) {
      setSearchError('Error searching for offers. Please try again.');
      setSearchMeta(null);
    } finally {
      setSearchLoading(false);
    }
  };

  // ----- Product Search Alpha (Direct SERP) -----
  const handleAlphaSearch = async (e) => {
    e.preventDefault();
    if (!alphaQuery.trim()) return;
    setAlphaLoading(true);
    setAlphaError('');
    setAlphaResults([]);
    setAlphaBest(null);
    setAlphaBestReason('');
    setAlphaBestExplanation(null);
    setAlphaShowWhy(false);
    try {
      const params = new URLSearchParams();
      params.set('q', alphaQuery.trim());
      params.set('limit', '12');
      // Platform selection
      const isCustomSel = alphaSelectedPlatform === 'custom';
      const platformParam = isCustomSel ? 'all' : alphaSelectedPlatform;
      params.set('platform', platformParam);
      if (isCustomSel) {
        const sels = alphaCustomPlatforms.length > 0 ? alphaCustomPlatforms : platformOptions.map(p => p.value);
        sels.forEach(p => params.append('platforms', p));
      }
      // Filters
      if (alphaMinPrice !== '' && !Number.isNaN(Number(alphaMinPrice))) params.set('min_price', String(alphaMinPrice));
      if (alphaMaxPrice !== '' && !Number.isNaN(Number(alphaMaxPrice))) params.set('max_price', String(alphaMaxPrice));
      if (alphaMinDiscount !== '' && !Number.isNaN(Number(alphaMinDiscount))) params.set('min_discount_percent', String(alphaMinDiscount));
      if (alphaMaxDeliveryDays !== '' && !Number.isNaN(Number(alphaMaxDeliveryDays))) params.set('max_delivery_days', String(alphaMaxDeliveryDays));
      if (alphaMinRating !== '' && !Number.isNaN(Number(alphaMinRating))) params.set('min_rating', String(alphaMinRating));
      if (alphaMinReviewCount !== '' && !Number.isNaN(Number(alphaMinReviewCount))) params.set('min_review_count', String(alphaMinReviewCount));
      if (alphaRequireImage) params.set('require_image', '1');

      const url = `${API_BASE}/enhanced/product-search-alpha?${params.toString()}`;
      const resp = await fetch(url);
      if (!resp.ok) throw new Error('Failed alpha search');
      const data = await resp.json();
      if (data.results && Array.isArray(data.results) && data.results.length > 0) {
        setAlphaResults(data.results);
        if (data.best_recommendation) setAlphaBest(data.best_recommendation);
        if (data.best_reason) setAlphaBestReason(data.best_reason);
        if (data.best_explanation) setAlphaBestExplanation(data.best_explanation);
        setAlphaMeta({
          filteredCount: data.filtered_count ?? data.total ?? data.results.length,
          appliedFilters: data.applied_filters || {},
        });
      } else {
        setAlphaError(data.error || 'No results found.');
        setAlphaMeta(null);
      }
    } catch (err) {
      setAlphaError((err && err.message) || 'Alpha search failed.');
      setAlphaMeta(null);
    } finally {
      setAlphaLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
    fetchTransactions();
    generateAiInsights();
    checkGmailStatus();
    loadProducts();
    initializeTracking();
    loadPersonalization();
    loadInterestFeed();
  }, []);

  useEffect(() => {
    loadProductCareSummary();
    loadServerProducts();
    fetchDashboardNotifications();
  }, [loadProductCareSummary, loadServerProducts, fetchDashboardNotifications]);

  useEffect(() => {
    const interval = setInterval(() => {
      fetchDashboardNotifications();
    }, 60000);
    return () => clearInterval(interval);
  }, [fetchDashboardNotifications]);

  useEffect(() => {
    if (notificationsOpen && combinedNotifications.length > 0) {
      rememberNotifications(combinedNotifications.map((n) => n.id));
    }
  }, [notificationsOpen, combinedNotifications, rememberNotifications]);

  useEffect(() => {
    if (activeTab === 'products') {
      const lastLoadedMs = productCareLastLoaded ? new Date(productCareLastLoaded).getTime() : 0;
      if (!productCareLastLoaded || Number.isNaN(lastLoadedMs) || (Date.now() - lastLoadedMs) > 5 * MS_IN_MINUTE) {
        loadProductCareSummary();
        loadServerProducts();
      }
    }
  }, [activeTab, productCareLastLoaded, loadProductCareSummary, loadServerProducts]);

  // Load settings when Integrations tab is opened
  useEffect(() => {
    if (activeTab === 'integrations') {
      loadSettings();
    }
  }, [activeTab]);

  // Close floating chat when leaving Transactions tab
  useEffect(() => {
    if (activeTab !== 'transactions' && chatOpen) setChatOpen(false);
  }, [activeTab]);

  // Refresh insights when key signals change
  useEffect(() => {
    generateAiInsights();
  }, [products, interestsProfile, interestFeed, searchResults, personalizedOffers]);

  // Initialize tracking state
  const initializeTracking = () => {
    const tracking = localStorage.getItem('economind_products_tracking');
    if (!tracking) {
      localStorage.setItem('economind_products_tracking', JSON.stringify({
        lastDeleted: null,
        canRefetch: true,
        lastFetched: null
      }));
    }
  };

  // Load products from localStorage
  const loadProducts = () => {
    try {
      const savedProducts = localStorage.getItem('economind_products');
      if (savedProducts) {
        setProducts(JSON.parse(savedProducts));
      }
    } catch (error) {
      console.error('Error loading products:', error);
    }
  };

  // Save products to localStorage
  const saveProducts = (newProducts) => {
    try {
      localStorage.setItem('economind_products', JSON.stringify(newProducts));
    } catch (error) {
      console.error('Error saving products:', error);
    }
  };

  // Generate deterministic product ID based on content (no timestamp)
  const generateProductId = (product) => {
    const uniqueString = `${product.vendor || ''}-${product.name || ''}-${product.price || 0}-${product.order_id || 'manual'}`;
    try {
      return btoa(encodeURIComponent(uniqueString)).substring(0, 32);
    } catch (e) {
      // Fallback: simple hash when btoa fails
      let hash = 0;
      for (let i = 0; i < uniqueString.length; i++) {
        const chr = uniqueString.charCodeAt(i);
        hash = ((hash << 5) - hash) + chr;
        hash |= 0;
      }
      return Math.abs(hash).toString(36).substring(0, 32);
    }
  };

  // Check if product already exists
  const productExists = (newProduct) => {
    const newId = generateProductId(newProduct);
    return products.some(existingProduct => {
      const existingId = generateProductId(existingProduct);
      return existingId === newId;
    });
  };

  const fetchDashboardData = async () => {
    try {
      setError(null);
      const response = await fetch('http://localhost:8000/dashboard/overview');
      
      if (!response.ok) throw new Error('API connection failed');
      
      const data = await response.json();
      setDashboardData(data);
    } catch (error) {
      console.error('Error fetching dashboard:', error);
      setError('Failed to load dashboard data. Using demo data...');
      setDashboardData(getMockData());
    }
  };

  const fetchTransactions = async () => {
    try {
      const response = await fetch('http://localhost:8000/dashboard/transactions');
      if (response.ok) {
        const data = await response.json();
        setTransactions(data.transactions || []);
      }
    } catch (error) {
      console.error('Error fetching transactions:', error);
      setTransactions(getMockTransactions());
    } finally {
      setLoading(false);
    }
  };

  const deleteTransaction = async (id) => {
    if (window.confirm('Are you sure you want to delete this transaction?')) {
      try {
        const response = await fetch(`http://localhost:8000/dashboard/transactions/${id}`, {
          method: 'DELETE',
        });
        
        if (response.ok) {
          setTransactions(transactions.filter(t => t.id !== id));
          fetchDashboardData();
          alert('Transaction deleted successfully!');
        } else {
          alert('Failed to delete transaction. Please try again.');
        }
      } catch (error) {
        console.error('Error deleting transaction:', error);
        alert('Error deleting transaction. Please check console for details.');
      }
    }
  };

  const addTransaction = async (e) => {
    e.preventDefault();
    // Client-side validation & custom category handling
    const errs = {};
    const amt = parseFloat(newTransaction.amount);
    if (Number.isNaN(amt) || amt <= 0) errs.amount = 'Amount must be a positive number.';
    if (!newTransaction.description || newTransaction.description.trim().length < 3) errs.description = 'Description must be at least 3 characters.';
    const chosenCat = newTransaction.category === 'Custom' ? customCategory.trim() : (newTransaction.category || '').trim();
    if (!chosenCat) errs.category = 'Select or enter a category.';
    if (!newTransaction.date) errs.date = 'Date is required.';

    setTxErrors(errs);
    if (Object.keys(errs).length > 0) return; // Abort submit

    try {
      const payload = {
        amount: amt,
        description: newTransaction.description.trim(),
        category: chosenCat || null,
        date: newTransaction.date || new Date().toISOString().split('T')[0]
      };

      const resp = await fetch(`${API_BASE}/dashboard/transactions/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!resp.ok) {
        const t = await resp.text().catch(() => '');
        throw new Error(t || `HTTP ${resp.status}`);
      }

      const data = await resp.json();
      const created = data.transaction || null;
      if (created) {
        setTransactions([created, ...transactions]);
      } else {
        fetchTransactions();
      }

      // Gamification daily check-in reward
      rewardDailyCheckIn();

      // Reset form
      setNewTransaction({ amount: '', description: '', category: 'Shopping', date: new Date().toISOString().split('T')[0] });
      setCustomCategory('');
      setTxErrors({});
      setShowAddForm(false);
      fetchDashboardData();
      alert('Transaction added successfully!');
    } catch (err) {
      console.error('Error adding transaction:', err);
      alert('Failed to add transaction. Please try again.');
    }
  };

  const addProduct = async (e) => {
    e.preventDefault();
    try {
      const product = {
        id: generateProductId({
          vendor: newProduct.vendor,
          name: newProduct.name,
          price: parseFloat(newProduct.price),
          order_id: 'manual'
        }),
        name: newProduct.name,
        category: newProduct.category,
        vendor: newProduct.vendor,
        price: parseFloat(newProduct.price),
        description: newProduct.description,
        purchase_date: newProduct.purchase_date,
        source: 'manual',
        product_link: `https://www.google.com/search?q=${encodeURIComponent(newProduct.name)}`,
        search_query: encodeURIComponent(newProduct.name),
        quantity: 1,
        total: parseFloat(newProduct.price),
        added_date: new Date().toISOString()
      };

      // Check if product already exists
      if (productExists(product)) {
        alert('This product already exists in your catalog!');
        return;
      }
      const updatedProducts = [...products, product];
      setProducts(updatedProducts);
      saveProducts(updatedProducts);
      
      setNewProduct({
        name: '',
        category: '',
        vendor: '',
        price: '',
        description: '',
        purchase_date: new Date().toISOString().split('T')[0]
      });
      setShowProductForm(false);
      
      alert('Product added successfully!');
    } catch (error) {
      console.error('Error adding product:', error);
      alert('Error adding product. Please check console for details.');
    }
  };

  const deleteProduct = (id) => {
    if (window.confirm('Are you sure you want to delete this product?')) {
      const updatedProducts = products.filter(p => p.id !== id);
      setProducts(updatedProducts);
      saveProducts(updatedProducts);
      alert('Product deleted successfully!');
    }
  };

  // Add this function to delete all products
  const deleteAllProducts = () => {
    if (window.confirm('Are you sure you want to delete ALL products? This will allow you to re-fetch them from Gmail. This action cannot be undone.')) {
      // Clear products from state and localStorage
      setProducts([]);
      saveProducts([]);
      
      // Update tracking state to allow re-fetching
      localStorage.setItem('economind_products_tracking', JSON.stringify({
        lastDeleted: new Date().toISOString(),
        canRefetch: true,
        lastFetched: null
      }));
      
      alert('All products have been deleted successfully! You can now fetch them again from Gmail.');
    }
  };

  const checkGmailStatus = async () => {
    try {
      const response = await fetch('http://localhost:8000/auth/google/status');
      const data = await response.json();
      if (data.connected) {
        setGmailConnected(true);
      }
    } catch (error) {
      console.error('Gmail status check failed:', error);
    }
  };

  const connectGmail = () => {
    const url = `${API_BASE}/auth/google`;
    const width = 520;
    const height = 680;
    const left = window.screenX + Math.max(0, (window.outerWidth - width) / 2);
    const top = window.screenY + Math.max(0, (window.outerHeight - height) / 2);
    const popup = window.open(url, 'gmail_oauth', `width=${width},height=${height},left=${left},top=${top}`);

    if (!popup) {
      alert('Please allow pop-ups in your browser to connect Gmail.');
      return;
    }

    const pollInterval = setInterval(async () => {
      if (popup.closed) {
        clearInterval(pollInterval);
        return;
      }

      try {
        const statusResp = await fetch(`${API_BASE}/auth/google/status`);
        const status = await statusResp.json();
        if (status.connected) {
          clearInterval(pollInterval);
          popup.close();
          setGmailConnected(true);
          loadInterestFeed();
          fetchGmailOrders();
        }
      } catch (err) {
        clearInterval(pollInterval);
        console.error('Failed to poll Gmail status:', err);
      }
    }, 1200);
  };

  // (duplicate personalization helpers removed — implementations exist earlier)

  // ----- Settings & Chrome History -----
  // (duplicate settings/scan helpers removed — implementations exist earlier)

  const handleFetchAmazonOrders = async () => {
    setIsFetchingAmazonOrders(true);
    setShowAmazonInstruction(true);
    try {
      const resp = await fetch(`${API_BASE}/enhanced/fetch-amazon-orders?count=${amazonFetchCount}`);
      if (!resp.ok) {
        throw new Error('Failed to fetch Amazon orders');
      }
      const data = await resp.json();
      const orders = data.orders || [];
      setAmazonOrders(orders);
      setShowAmazonOrders(true);
      if (orders.length === 0) {
        alert('No new Amazon orders found.');
      }
    } catch (err) {
      console.error('Amazon fetch failed:', err);
      alert('Could not fetch Amazon orders. Please retry after logging in.');
    } finally {
      setIsFetchingAmazonOrders(false);
      setShowAmazonInstruction(false);
    }
  };

  const fetchGmailOrders = async () => {
    if (!gmailConnected) {
      alert('Please connect Gmail first.');
      return;
    }

    setIsFetchingOrders(true);
    try {
      const resp = await fetch(`${API_BASE}/auth/google/fetch-orders-custom`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: USER_ID, max_results: emailLimit })
      });

      if (!resp.ok) {
        throw new Error(`Failed to fetch Gmail orders (${resp.status})`);
      }

      const data = await resp.json();
      const orders = data.orders || [];
      setGmailOrders(orders);

      if (!orders.length) {
        alert('No new Gmail orders were found.');
        return;
      }

      const now = new Date().toISOString();
      const newProducts = [];

      orders.forEach((order) => {
        const items = Array.isArray(order.items) ? order.items : [];
        if (items.length > 0) {
          items.forEach((item) => {
            const product = {
              id: generateProductId({
                vendor: (item.vendor || order.vendor || '').toLowerCase(),
                name: item.name,
                price: item.price,
                order_id: order.order_id || 'gmail'
              }),
              name: item.name,
              category: item.category || getCategoryFromVendor(order.vendor),
              vendor: item.vendor || order.vendor || 'Unknown Vendor',
              price: item.price,
              description: item.description || order.subject || '',
              purchase_date: order.order_date || new Date().toISOString().split('T')[0],
              source: 'gmail',
              product_link: item.product_link || (order.product_links && order.product_links[0]) || '',
              search_query: encodeURIComponent(item.name || ''),
              quantity: item.quantity || 1,
              total: item.price || order.amount || 0,
              added_date: now,
              email_extract: order.email_body_preview || order.email_extract || '',
              order_id: order.order_id || null,
              order_date: order.order_date || null
            };

            if (!productExists(product)) {
              newProducts.push(product);
            }
          });
        } else {
          const fallbackProduct = {
            id: generateProductId({
              vendor: (order.vendor || '').toLowerCase(),
              name: order.subject || 'Gmail Order',
              price: order.amount,
              order_id: order.order_id || 'gmail'
            }),
            name: order.subject || 'Gmail Order',
            vendor: order.vendor || 'Unknown Vendor',
            category: getCategoryFromVendor(order.vendor),
            price: order.amount || 0,
            total: order.amount || 0,
            product_link: (order.product_links && order.product_links[0]) || '',
            description: order.email_body_preview || 'Order import (fallback) - no itemized details available',
            purchase_date: order.order_date || new Date().toISOString().split('T')[0],
            source: 'email_fallback',
            email_extract: order.email_body_preview || '',
            order_id: order.order_id || null,
            order_date: order.order_date || null,
            added_date: now,
            specifications: {},
            seller_info: '',
            delivery_info: order.delivery_date || '',
            warranty: '',
            size: '',
            color: '',
            brand: '',
            model: ''
          };

          if (!productExists(fallbackProduct)) {
            newProducts.push(fallbackProduct);
          }
        }
      });

      if (!newProducts.length) {
        alert('All fetched Gmail orders already exist in your catalog.');
        return;
      }

      let serverAdded = 0;
      try {
        await Promise.all(newProducts.map(async (p) => {
          const payload = {
            name: p.name || 'Unnamed product',
            description: p.description || '',
            price: parseFloat(p.price || p.total || 0),
            email_extract: p.email_extract || '',
            product_link: p.product_link || ''
          };

          try {
            const respProduct = await fetch(`${API_BASE}/products/`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(payload)
            });
            if (respProduct.ok) {
              serverAdded += 1;
            }
          } catch (err) {
            console.warn('Failed to persist product to server:', err);
          }
        }));
      } catch (err) {
        console.error('Error during server persistence:', err);
      }

      const updatedProducts = [...products, ...newProducts];
      setProducts(updatedProducts);
      saveProducts(updatedProducts);

      try {
        const trackPayloads = newProducts.map((p) => {
          const paramsTrack = new URLSearchParams();
          paramsTrack.set('user_id', String(USER_ID));
          paramsTrack.set('event_type', 'purchase');
          paramsTrack.set('source', 'email');
          paramsTrack.set('domain', p.vendor || '');
          paramsTrack.set('query', p.name || '');
          const payload = {
            price: p.price || p.total || 0,
            category: p.category || null,
            brand: p.brand || null,
            order_id: p.order_id || null
          };
          return fetch(`${API_BASE}/enhanced/track-event?${paramsTrack.toString()}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
            keepalive: true
          }).catch(() => {});
        });
        Promise.allSettled(trackPayloads);
      } catch (err) {
        console.warn('Failed to track Gmail products:', err);
      }

      localStorage.setItem('economind_products_tracking', JSON.stringify({
        lastFetched: now,
        totalFetched: newProducts.length,
        lastDeleted: null
      }));

      alert(`✅ Added ${newProducts.length} Gmail products to your catalog! (server saved: ${serverAdded})`);
    } catch (error) {
      console.error('Error fetching Gmail orders:', error);
      alert('Could not fetch Gmail orders. Please retry.');
    } finally {
      setIsFetchingOrders(false);
    }
  };

  const ingestGmailOrdersToEvents = async () => {
    if (isIngestingOrders) return;
    setIsIngestingOrders(true);
    try {
      const resp = await fetch(`${API_BASE}/auth/google/ingest-orders-to-events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: USER_ID, max_results: emailLimit })
      });

      if (!resp.ok) {
        throw new Error('Failed to ingest Gmail orders');
      }

      const result = await resp.json();
      alert(`Orders ingest complete: ${result.events_added} events created from ${result.orders_found} emails.`);
      loadInterestFeed();
    } catch (err) {
      console.error('Error ingesting Gmail orders:', err);
      alert('Failed to ingest Gmail orders.');
    } finally {
      setIsIngestingOrders(false);
    }
  };

  const ingestGmailOffersToEvents = async () => {
    if (isIngestingOffers) return;
    setIsIngestingOffers(true);
    try {
      const resp = await fetch(`${API_BASE}/auth/google/ingest-offers-to-events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: USER_ID, max_results: emailLimit })
      });

      if (!resp.ok) {
        throw new Error('Failed to ingest Gmail offers');
      }

      const result = await resp.json();
      setGmailOffersEvents(result);
      alert(`Offers ingest complete: ${result.events_added} events from ${result.offers_found} emails.`);
      loadInterestFeed();
    } catch (err) {
      console.error('Error ingesting Gmail offers:', err);
      alert('Failed to ingest Gmail offers.');
    } finally {
      setIsIngestingOffers(false);
    }
  };

  const addOrderAsTransaction = (order) => {
    setNewTransaction({
      amount: order.amount,
      description: `${order.vendor} Order${order.order_id ? ': ' + order.order_id : ''}`,
      category: getCategoryFromVendor(order.vendor),
      date: new Date().toISOString().split('T')[0]
    });
    setShowAddForm(true);
    setActiveTab('transactions');
  };

  const trackProduct = (product) => {
    console.log('Tracking product for discounts:', product);
    alert(`🤖 AI will now track discounts for: ${product.name}\nVendor: ${product.vendor}\nCategory: ${product.category || 'Unknown'}`);
    
    if (product.product_link) {
      window.open(product.product_link, '_blank');
    }
  };

  const viewProductDetails = (product) => {
    setSelectedProduct(product);
    setIsProductModalOpen(true);
  };

  const analyzeOrder = (order) => {
    console.log('AI analysis for order:', order);
    alert(`🧠 AI analysis started for ${order.vendor} order\nTotal: ₹${order.amount}\nItems: ${order.items?.length || 0}`);
  };

  const getCategoryFromVendor = (vendor) => {
    const categoryMap = {
      'amazon': 'Shopping', 'flipkart': 'Shopping', 'myntra': 'Shopping',
      'zomato': 'Food', 'swiggy': 'Food', 'uber': 'Transport', 
      'ola': 'Transport', 'nykaa': 'Shopping', 'ajio': 'Shopping',
      'bigbasket': 'Groceries', 'dominos': 'Food', 'mcdonalds': 'Food',
      'zepto': 'Groceries', 'blinkit': 'Groceries', 'bookmyshow': 'Entertainment',
      'makemytrip': 'Travel', 'goibibo': 'Travel', 'rapido': 'Transport'
    };
    return categoryMap[vendor] || 'Shopping';
  };

  const decodeSubject = (encodedStr) => {
    if (encodedStr && encodedStr.includes('=?UTF-8?B?')) {
      try {
        const base64Part = encodedStr.split('?B?')[1]?.split('?=')[0];
        return base64Part ? atob(base64Part) : encodedStr;
      } catch (e) {
        return encodedStr;
      }
    }
    return encodedStr || 'No subject';
  };

  // Filter functions
  const filteredOrders = gmailOrders.filter(order => {
    const matchesSearch = order.subject.toLowerCase().includes(searchTerm.toLowerCase()) ||
                         order.vendor.toLowerCase().includes(searchTerm.toLowerCase()) ||
                         (order.items && order.items.some(item => 
                           item.name.toLowerCase().includes(searchTerm.toLowerCase())));
    
    const matchesVendor = vendorFilter === 'all' || order.vendor === vendorFilter;
    
    return matchesSearch && matchesVendor;
  });

  const filteredProducts = products.filter(product => {
    const matchesSearch = product.name.toLowerCase().includes(productSearch.toLowerCase()) ||
                         product.vendor.toLowerCase().includes(productSearch.toLowerCase()) ||
                         (product.category && product.category.toLowerCase().includes(productSearch.toLowerCase())) ||
                         (product.description && product.description.toLowerCase().includes(productSearch.toLowerCase()));
    
    const matchesCategory = productCategoryFilter === 'all' || product.category === productCategoryFilter;
    
    return matchesSearch && matchesCategory;
  });

  const getUniqueCategories = () => {
    const categories = [...new Set(products.map(p => p.category).filter(Boolean))];
    return ['all', ...categories].sort();
  };

  const getMockData = () => ({
    summary: {
      total_spent: 18500,
      avg_transaction: 925,
      transaction_count: 20,
      time_period: "Sep 01 - Sep 03, 2025"
    },
    category_analysis: {
      by_category: {
        "Food": { total: 7500, percentage: 40 },
        "Shopping": { total: 5200, percentage: 28 },
        "Transport": { total: 3000, percentage: 16 },
        "Entertainment": { total: 2000, percentage: 11 },
        "Utilities": { total: 800, percentage: 5 }
      }
    }
  });

  const getMockTransactions = () => [
    { id: 1, amount: 1500, description: "Amazon Shopping", category: "Shopping", date: "2025-09-03" },
    { id: 2, amount: 500, description: "Zomato Food Delivery", category: "Food", date: "2025-09-02" },
    { id: 3, amount: 300, description: "Uber Ride", category: "Transport", date: "2025-09-01" }
  ];

  // Order Card Component
  const OrderCard = ({ order, onAddTransaction, onTrackProduct, onAnalyzeOrder }) => {
    return (
      <div className="order-card enhanced">
        <div className="order-header">
          <span className="vendor-badge">{order.vendor}</span>
          <span className="amount-badge">₹{order.amount}</span>
        </div>
        
        <div className="order-details">
          <h4 className="order-subject">{decodeSubject(order.subject)}</h4>
          
          <div className="order-meta-grid">
            {order.order_id && order.order_id !== 'UNKNOWN' && (
              <div className="meta-item">
                <span className="meta-label">Order ID:</span>
                <span className="meta-value">{order.order_id}</span>
              </div>
            )}
            
            {order.order_date && order.order_date !== 'Not specified' && (
              <div className="meta-item">
                <span className="meta-label">Order Date:</span>
                <span className="meta-value">{order.order_date}</span>
              </div>
            )}
            
            {order.delivery_date && order.delivery_date !== 'Not specified' && (
              <div className="meta-item">
                <span className="meta-label">Delivery:</span>
                <span className="meta-value">{order.delivery_date}</span>
              </div>
            )}
            
            {order.payment_method && order.payment_method !== 'Unknown' && (
              <div className="meta-item">
                <span className="meta-label">Payment:</span>
                <span className="meta-value">{order.payment_method}</span>
              </div>
            )}
          </div>

          {/* Items List */}
          {order.items && order.items.length > 0 && (
            <div className="order-items">
              <h5>📦 Items ({order.items.length}):</h5>
              {order.items.map((item, index) => (
                <div key={index} className="item-row">
                  <div className="item-info">
                    <span className="item-name">{item.name}</span>
                    {item.category && item.category !== 'other' && (
                      <span className="item-category">{item.category}</span>
                    )}
                  </div>
                  <div className="item-actions">
                    <span className="item-price">
                      {item.quantity > 1 ? `${item.quantity} × ₹${item.price} = ` : ''}
                      ₹{item.total || item.price}
                    </span>
                    {item.product_link && (
                      <button 
                        onClick={() => onTrackProduct(item)}
                        className="btn-track"
                        title="Track discounts for this product"
                      >
                        🔍 Track
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Email Preview */}
          {order.email_body_preview && (
            <div className="email-preview">
              <h5>📄 Email Preview:</h5>
              <div className="preview-content">
                {order.email_body_preview}
              </div>
            </div>
          )}
        </div>

        <div className="order-actions">
          <button 
            onClick={() => onAddTransaction(order)}
            className="btn btn-success"
          >
            ➕ Add Transaction
          </button>
          <button 
            onClick={() => onAnalyzeOrder(order)}
            className="btn btn-ai"
          >
            🤖 AI Analysis
          </button>
        </div>
      </div>
    );
  };

  // Product Card Component
  const ProductCard = ({ product, onTrackProduct, onDelete, onViewDetails }) => {
    const formattedOrderDate = product.order_date
      ? (() => {
          const parsed = new Date(product.order_date);
          return isNaN(parsed) ? null : parsed.toLocaleDateString();
        })()
      : null;

    return (
      <div className="product-card">
        <div className="product-header">
          <span className="product-vendor">{product.vendor}</span>
          <div className="product-pricing">
            <span className="product-price">₹{product.price || product.total || 'N/A'}</span>
            {product.quantity > 1 && (
              <span className="product-quantity">Qty: {product.quantity}</span>
            )}
          </div>
        </div>
        
        <div className="product-details">
          <h4 className="product-name">{product.name}</h4>
          
          <div className="product-meta">
            <span className="product-category">{product.category || 'Uncategorized'}</span>
            <span className="product-date">
              {new Date(product.purchase_date).toLocaleDateString()}
            </span>
            <span className="product-source">{product.source}</span>
          </div>

          {/* Product Description */}
          {product.description && product.description !== 'No description available' && (
            <div className="product-description">
              <p>{product.description}</p>
            </div>
          )}

          {/* Product Specifications */}
          {(product.brand || product.model || product.size || product.color) && (
            <div className="product-specs">
              <h5>📋 Specifications:</h5>
              <div className="specs-grid">
                {product.brand && (
                  <div className="spec-item">
                    <span className="spec-label">Brand:</span>
                    <span className="spec-value">{product.brand}</span>
                  </div>
                )}
                {product.model && (
                  <div className="spec-item">
                    <span className="spec-label">Model:</span>
                    <span className="spec-value">{product.model}</span>
                  </div>
                )}
                {product.size && (
                  <div className="spec-item">
                    <span className="spec-label">Size:</span>
                    <span className="spec-value">{product.size}</span>
                  </div>
                )}
                {product.color && (
                  <div className="spec-item">
                    <span className="spec-label">Color:</span>
                    <span className="spec-value">{product.color}</span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Product Links */}
          {product.product_link && (
            <div className="product-links">
              <a 
                href={product.product_link}
                target="_blank"
                rel="noopener noreferrer"
                className="product-link"
                title="View product online"
              >
                🌐 View on {product.vendor}
              </a>
            </div>
          )}

          {product.order_id && (
            <div className="product-order-info">
              <div className="order-pill">
                <span className="meta-label">Order ID</span>
                <span className="meta-value">{product.order_id}</span>
              </div>
              {product.order_date && (
                <div className="order-pill">
                  <span className="meta-label">Date</span>
                  <span className="meta-value">{formattedOrderDate || 'Not available'}</span>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="product-actions">
          <button 
            onClick={() => onTrackProduct(product)}
            className="btn btn-primary"
            title="Track discounts for this product"
          >
            🔍 Track
          </button>
          <button 
            onClick={() => onViewDetails(product)}
            className="btn btn-secondary"
            title="View detailed product information"
          >
            📋 Details
          </button>
          <button 
            onClick={() => onDelete(product.id)}
            className="btn btn-danger"
            title="Delete product from catalog"
          >
            🗑️ Delete
          </button>
        </div>
      </div>
    );
  };

  // Product Modal Component
  const ProductModal = ({ product, isOpen, onClose }) => {
    if (!isOpen || !product) return null;

    return (
      <div className="modal-overlay" onClick={onClose}>
        <div className="modal-content" onClick={e => e.stopPropagation()}>
          <div className="modal-header">
            <h3>📦 Product Details</h3>
            <button className="modal-close" onClick={onClose}>×</button>
          </div>
          
          <div className="modal-body">
            <div className="product-detail-section">
              <h4>{product.name}</h4>
              <div className="detail-grid">
                <div className="detail-item">
                  <span className="detail-label">Vendor:</span>
                  <span className="detail-value">{product.vendor}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Price:</span>
                  <span className="detail-value">₹{product.price || product.total || 'N/A'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Category:</span>
                  <span className="detail-value">{product.category || 'Uncategorized'}</span>
                </div>
                {product.brand && (
                  <div className="detail-item">
                    <span className="detail-label">Brand:</span>
                    <span className="detail-value">{product.brand}</span>
                  </div>
                )}
                                {product.model && (
                  <div className="detail-item">
                    <span className="detail-label">Model:</span>
                    <span className="detail-value">{product.model}</span>
                  </div>
                )}
              </div>
            </div>

            {/* Product Description */}
            {product.description && product.description !== 'No description available' && (
              <div className="product-detail-section">
                <h5>📝 Description</h5>
                <div className="description-content">
                  <p>{product.description}</p>
                </div>
              </div>
            )}

            {/* Purchase Information */}
            <div className="product-detail-section">
              <h5>📅 Purchase Information</h5>
              <div className="detail-grid">
                <div className="detail-item">
                  <span className="detail-label">Purchase Date:</span>
                  <span className="detail-value">{new Date(product.purchase_date).toLocaleDateString()}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Added Date:</span>
                  <span className="detail-value">{new Date(product.added_date).toLocaleDateString()}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Source:</span>
                  <span className="detail-value">{product.source}</span>
                </div>
                {product.order_id && (
                  <div className="detail-item">
                    <span className="detail-label">Order ID:</span>
                    <span className="detail-value">{product.order_id}</span>
                  </div>
                )}
              </div>
            </div>

            {/* Specifications */}
            {Object.keys(product.specifications || {}).length > 0 && (
              <div className="product-detail-section">
                <h5>📋 Specifications</h5>
                <div className="specifications-grid">
                  {Object.entries(product.specifications).map(([key, value]) => (
                    <div key={key} className="spec-item">
                      <span className="spec-label">{key.charAt(0).toUpperCase() + key.slice(1)}:</span>
                      <span className="spec-value">{value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Additional Information */}
            <div className="product-detail-section">
              <h5>ℹ️ Additional Information</h5>
              <div className="additional-info">
                {product.seller_info && (
                  <p><strong>Seller:</strong> {product.seller_info}</p>
                )}
                {product.delivery_info && (
                  <p><strong>Delivery:</strong> {product.delivery_info}</p>
                )}
                {product.warranty && (
                  <p><strong>Warranty:</strong> {product.warranty}</p>
                )}
                {product.size && (
                  <p><strong>Size:</strong> {product.size}</p>
                )}
                {product.color && (
                  <p><strong>Color:</strong> {product.color}</p>
                )}
              </div>
            </div>

            {/* Product Links */}
            {product.product_link && (
              <div className="product-detail-section">
                <h5>🔗 Product Links</h5>
                <a 
                  href={product.product_link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="product-link-large"
                >
                  🌐 View on {product.vendor}
                </a>
              </div>
            )}

            {/* Email Extract */}
            {product.email_extract && (
              <div className="product-detail-section">
                <h5>📧 Email Extract</h5>
                <div className="email-extract">
                  <pre>{product.email_extract}</pre>
                </div>
              </div>
            )}
          </div>

          <div className="modal-footer">
            <button onClick={onClose} className="btn btn-primary">
              Close
            </button>
          </div>
        </div>
      </div>
    );
  };

  // Deal Card Component (styled like search result cards)
  const DealCard = ({ deal, userId, API_BASE }) => {
    const title = deal.name || deal.title || deal.product_name || 'Product';
    const vendor = deal.vendor || deal.platform || 'Vendor';
    const price = deal.price ? String(deal.price) : null;
    const originalPriceRaw = deal.original_price || deal.list_price || deal.mrp || null;
    const originalPrice = originalPriceRaw ? String(originalPriceRaw) : null;
    const discountPercent = typeof deal.discount_percent === 'number' ? Math.round(deal.discount_percent) : null;
    const discount = discountPercent !== null ? `${discountPercent}% off` : (deal.discount || null);
    const deliveryInfo = deal.delivery_info || deal.delivery || deal.shipping || null;
    const rating = deal.rating;
    const reviews = deal.review_count;
    const reasons = Array.isArray(deal.reasons) ? deal.reasons : [];
    const link = deal.link || deal.url || null;
    const rawImage = deal.image || deal.thumbnail || (Array.isArray(deal.images) ? deal.images[0] : null);
    const fallbackImage = `https://via.placeholder.com/300x190/ffffff/0f172a?text=${encodeURIComponent((vendor || 'Deal').slice(0, 10))}`;
    const displayImage = rawImage || fallbackImage;
    const scoreText = Number.isFinite(deal.score) ? Math.round(deal.score) : null;

    const trackClick = () => {
      try {
        const paramsTrack = new URLSearchParams();
        paramsTrack.set('user_id', String(userId));
        paramsTrack.set('event_type', 'offer_click');
        paramsTrack.set('source', 'in-app');
        if (link) paramsTrack.set('url', link);
        paramsTrack.set('domain', vendor || '');
        paramsTrack.set('query', title || '');
        fetch(`${API_BASE}/enhanced/track-event?${paramsTrack.toString()}`, { method: 'POST', keepalive: true }).catch(() => {});
      } catch {}
    };

    // Render using the same structure and classes as search result cards
    return (
      <div className="search-offer-card">
        {displayImage && (
          <div className="offer-image">
            <img src={displayImage} alt={title} loading="lazy" />
          </div>
        )}
        <h4>{title}</h4>
        {price && <div className="offer-price">₹ {price}</div>}

        {/* Primary tags: discount and delivery */}
        <div className="offer-tags">
          {discount && (
            <span className="offer-tag offer-tag--discount">🔖 {discount}</span>
          )}
          {deliveryInfo && (
            <span className="offer-tag offer-tag--delivery">🚚 {deliveryInfo}</span>
          )}
        </div>

        {/* Meta line: vendor, rating/reviews, score */}
        <div className="offer-meta-line">
          <span>{vendor}</span>
          {(rating || reviews) && (
            <span>
              {rating ? `⭐ ${rating}` : ''}
              {rating && reviews ? ' • ' : ''}
              {reviews ? `(${Number(reviews).toLocaleString()})` : ''}
            </span>
          )}
          {scoreText !== null && (
            <span className="chip chip-warning ml-auto">Score: {scoreText}</span>
          )}
        </div>

        {/* Reasons as chips if provided */}
        {reasons.length > 0 && (
          <div className="offer-tags spacing-sm">
            {reasons.map((r, i) => (
              <span key={i} className="chip chip-indigo">{r}</span>
            ))}
          </div>
        )}

        {/* CTA */}
        {link && (
          <a
            href={link}
            target="_blank"
            rel="noopener noreferrer"
            onClick={trackClick}
            className="ghost-link"
          >
            Buy Now
          </a>
        )}
      </div>
    );
  };

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="ai-loader">
          <div className="loader-icon">🤖</div>
          <h2>EconoMind AI is analyzing your finances...</h2>
          <div className="pulse-animation"></div>
        </div>
      </div>
    );
  }

  return (
  <div className={`dashboard-container ${themeClass}`}>
      <div className="bg-orbs">
        <span className="orb orb-a" />
        <span className="orb orb-b" />
        <span className="orb orb-c" />
      </div>
            {/* Header */}
            <header className="dashboard-header glass-header">
              <div className="glass-header-inner">
                <div className="header-title">
                  <h1 className="brand-gradient"><span className="hero-icon" aria-hidden="true">🤖</span> EconoMind AI</h1>
                  <p className="header-subtitle">Intelligent Financial Management Powered by AI</p>
                </div>
                <div className="header-actions">
                  <button
                    className={`btn btn-secondary header-btn notification-btn ${notificationsOpen ? 'active' : ''}`}
                    onClick={() => setNotificationsOpen(prev => !prev)}
                    title="View warranty and invoice alerts"
                  >
                    <span className="btn-icon">🔔</span>
                    Notifications
                    {unreadNotificationCount > 0 && (
                      <span className="notif-count">{Math.min(99, unreadNotificationCount)}</span>
                    )}
                  </button>
                  <button className="btn btn-secondary header-btn" onClick={fetchDashboardData}>
                    <span className="btn-icon">🔄</span>
                    Refresh
                  </button>
                  <button
                    className="btn btn-ai header-btn header-btn-glow"
                    onClick={() => setTheme(prev => themeOptions[(themeOptions.indexOf(prev) + 1) % themeOptions.length])}
                    title="Cycle theme (Future / Neo / Aurora)"
                  >
                    {theme === 'future' && '🌗 Neo Theme'}
                    {theme === 'neo' && '🌌 Aurora Theme'}
                    {theme === 'aurora' && '🔁 Future Theme'}
                  </button>
                </div>
              </div>
              <div className="header-accent" aria-hidden="true"></div>
            </header>
            {/* Header visual styles (theme-aware, no logic changes) */}
            <style>{`
              .glass-header{position:sticky; top:0; z-index:50}
              .glass-header .glass-header-inner{display:flex; align-items:center; justify-content:space-between; border-radius:18px; padding:14px 16px; backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);}
              .glass-header .header-title h1{margin:0; font-weight:800; letter-spacing:.2px}
              .glass-header .header-subtitle{margin:.15rem 0 0; font-size:12.5px; opacity:.75}
              .glass-header .header-actions{display:flex; gap:10px; flex-wrap:wrap}
              .glass-header .header-btn{border-radius:12px; border:1px solid transparent; transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease}
              .glass-header .header-btn:hover{transform:translateY(-1px)}
              .glass-header .header-btn-glow{position:relative}
              .glass-header .notification-btn{padding-right:36px; position:relative}
              .glass-header .notification-btn.active{box-shadow:0 0 0 2px rgba(99,102,241,.5)}
              .glass-header .notification-btn .notif-count{position:absolute; top:-6px; right:-6px; min-width:22px; height:22px; border-radius:999px; background:#ef4444; color:#fff; font-size:11px; font-weight:700; display:flex; align-items:center; justify-content:center; box-shadow:0 4px 10px rgba(0,0,0,.25)}
              .glass-header .brand-gradient{background:linear-gradient(90deg,#6366f1 0%,#06b6d4 50%,#22c55e 100%); -webkit-background-clip:text; background-clip:text; color:transparent}
              .glass-header .header-accent{height:3px; width:100%; border-radius:999px; margin-top:10px; background:linear-gradient(90deg,rgba(99,102,241,.9),rgba(6,182,212,.9),rgba(34,197,94,.9)); opacity:.85}
              /* Light */
              @media (prefers-color-scheme: light){
                .glass-header .glass-header-inner{background:rgba(255,255,255,.7); border:1px solid rgba(17,24,39,.08); box-shadow:0 10px 28px rgba(0,0,0,.08)}
                .glass-header .header-btn{border-color:#e5e7eb}
              }
              /* Dark */
              @media (prefers-color-scheme: dark){
                .glass-header .glass-header-inner{background:rgba(17,24,39,.35); border:1px solid rgba(255,255,255,.08); box-shadow:0 20px 40px rgba(0,0,0,.55)}
                .glass-header .header-btn{border-color:rgba(255,255,255,.1)}
              }
            `}</style>

      {notificationsOpen && (
        <div className="notification-panel glass-card" role="region" aria-live="polite">
          <div className="notification-panel-header">
            <div>
              <h3>Notification Center</h3>
              <p>Warranty reminders and invoice updates</p>
            </div>
            <div className="notification-panel-actions">
              <button className="btn btn-secondary" onClick={fetchDashboardNotifications} disabled={notificationsLoading}>
                {notificationsLoading ? 'Loading…' : 'Refresh'}
              </button>
              <button className="btn btn-secondary" onClick={() => setNotificationsOpen(false)}>Close</button>
            </div>
          </div>
          {notificationsError && (
            <div className="status-note status-note--error">{notificationsError}</div>
          )}
          {!notificationsLoading && combinedNotifications.length === 0 && (
            <div className="status-note status-note--muted">You're all caught up!</div>
          )}
          {notificationsLoading && combinedNotifications.length === 0 && (
            <div className="status-note status-note--info">Loading notifications…</div>
          )}
          <div className="notification-list">
            {combinedNotifications.map((note) => (
              <div key={note.id} className={`notification-row severity-${note.severity}`}>
                <div className="notification-body">
                  <div className="notification-title">{note.title}</div>
                  <p className="notification-text">{note.body}</p>
                  <div className="notification-meta">
                    <span>{note.category}</span>
                    <span>{formatRelativeTime(note.created_at)}</span>
                  </div>
                </div>
                {note.action_label && (
                  <button
                    className="btn btn-secondary"
                    onClick={() => handleNotificationAction(note)}
                  >
                    {note.action_label}
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <style>{`
        .notification-panel{margin-top:16px; padding:18px; border-radius:16px}
        .notification-panel-header{display:flex; justify-content:space-between; align-items:flex-start; gap:12px; margin-bottom:12px}
        .notification-panel-header h3{margin:0; font-size:18px}
        .notification-panel-header p{margin:4px 0 0; font-size:13px; opacity:.75}
        .notification-panel-actions{display:flex; gap:8px}
        .notification-list{display:flex; flex-direction:column; gap:12px; max-height:420px; overflow-y:auto; padding-right:2px}
        .notification-row{display:flex; justify-content:space-between; gap:16px; border:1px solid rgba(99,102,241,.2); border-radius:14px; padding:12px 14px; align-items:flex-start}
        .notification-body{flex:1}
        .notification-title{font-weight:600; margin-bottom:4px}
        .notification-text{margin:0 0 6px; font-size:14px; line-height:1.35}
        .notification-meta{display:flex; gap:12px; font-size:12px; opacity:.75}
        .notification-row button{align-self:center}
        .notification-row.severity-warning{border-color:#fbbf24}
        .notification-row.severity-danger{border-color:#f87171}
        .notification-row.severity-info{border-color:#38bdf8}
        @media (max-width: 768px){
          .notification-panel-header{flex-direction:column; align-items:flex-start}
          .notification-panel-actions{width:100%; justify-content:flex-start; flex-wrap:wrap}
          .notification-row{flex-direction:column}
          .notification-row button{width:100%}
        }
      `}</style>

      {/* Navigation Tabs */}
      <nav className="dashboard-nav glass-nav" role="tablist" aria-label="Main sections">
        <div className="nav-scroll">
          {navTabs.map(t => (
            <button
              key={t.key}
              role="tab"
              aria-selected={activeTab === t.key}
              title={t.hint}
              className={`nav-btn nav-pill ${activeTab === t.key ? 'active' : ''}`}
              onClick={() => setActiveTab(t.key)}
            >
              <span className="nav-ico" aria-hidden="true">{t.icon}</span>
              <span className="nav-label">{t.label}</span>
              {t.key === 'transactions' && Array.isArray(transactions) && transactions.length > 0 && (
                <span className="nav-badge">{Math.min(99, transactions.length)}</span>
              )}
              {t.key === 'products' && Array.isArray(products) && products.length > 0 && (
                <span className="nav-badge">{Math.min(99, products.length)}</span>
              )}
              {t.key === 'warranty' && warrantyRecords.length > 0 && (
                <span className="nav-badge">{Math.min(99, warrantyRecords.length)}</span>
              )}
              {t.key === 'deals' && Array.isArray(interestDeals) && interestDeals.length > 0 && (
                <span className="nav-badge">{Math.min(99, interestDeals.length)}</span>
              )}
            </button>
          ))}
        </div>
      </nav>
      {/* Menu visual styles (self-contained) */}
      <style>{`
        .glass-nav{margin-top:10px}
        .glass-nav .nav-scroll{display:flex; gap:8px; overflow-x:auto; padding:8px; border-radius:14px}
        .glass-nav .nav-scroll::-webkit-scrollbar{display:none}
        .nav-pill{display:inline-flex; align-items:center; gap:8px; padding:10px 12px; border-radius:12px; border:1px solid transparent; background:transparent; cursor:pointer; font-weight:600; white-space:nowrap; transition:transform .16s ease, box-shadow .16s ease, border-color .16s ease, background .16s ease}
        .nav-pill .nav-ico{font-size:16px}
        .nav-pill .nav-label{font-size:13.5px}
        .nav-pill .nav-badge{margin-left:6px; font-size:11px; min-width:18px; height:18px; padding:0 6px; border-radius:999px; display:inline-flex; align-items:center; justify-content:center; font-weight:700}
        .nav-pill:hover{transform:translateY(-1px)}
        .nav-pill.active{box-shadow:0 8px 18px rgba(0,0,0,.08)}
        /* Light */
        @media (prefers-color-scheme: light){
          .glass-nav .nav-scroll{background:rgba(255,255,255,.7); border:1px solid rgba(17,24,39,.08); box-shadow:0 8px 20px rgba(0,0,0,.06)}
          .nav-pill{color:#111827; border-color:#e5e7eb}
          .nav-pill:hover{background:#ffffff}
          .nav-pill.active{background:linear-gradient(180deg,#ffffff 0%,#f8fafc 100%); border-color:#cbd5e1}
          .nav-pill .nav-badge{background:#111827; color:#ffffff}
        }
        /* Dark */
        @media (prefers-color-scheme: dark){
          .glass-nav .nav-scroll{background:rgba(17,24,39,.35); border:1px solid rgba(255,255,255,.08); box-shadow:0 12px 28px rgba(0,0,0,.55)}
          .nav-pill{color:#e5e7eb; border-color:rgba(255,255,255,.1)}
          .nav-pill:hover{background:rgba(255,255,255,.06)}
          .nav-pill.active{background:linear-gradient(180deg,rgba(255,255,255,.08) 0%, rgba(255,255,255,.04) 100%); border-color:rgba(255,255,255,.18)}
          .nav-pill .nav-badge{background:#e5e7eb; color:#111827}
        }
      `}</style>
      {/* Global unified styles matching Transactions tab visuals */}
      <style>{`
        /* Base elevated feel for all cards */
        .card{border-radius:12px; transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease}
        .card:hover{transform:translateY(-1px)}
        .stat-card{border-radius:12px}
        .elevated-card{border-radius:12px; transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease}
        .elevated-card:hover{transform:translateY(-2px)}
        .soft-chip{border-radius:999px; padding:3px 10px; font-size:12px; display:inline-flex; align-items:center; gap:6px}
        .chip{border-radius:999px; padding:3px 10px; font-size:12px; display:inline-flex; align-items:center; gap:6px}
        .amount-positive{font-weight:600}
        .glass-card{backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); border-radius:16px}
        .glass-title{font-weight:700; letter-spacing:.2px}
        .neon-indigo{font-weight:700}
        .neon-green{font-weight:700}
        .neon-pink{font-weight:700}
        .search-offer-card{border-radius:12px; padding:12px; transition:transform .16s ease, box-shadow .16s ease, border-color .16s ease}
        .search-offer-card:hover{transform:translateY(-2px)}
        .best-offer-panel{border-radius:12px; padding:10px 12px}
        /* Light theme */
        @media (prefers-color-scheme: light){
          .card{background:#ffffff; border:1px solid #e5e7eb; box-shadow:0 4px 16px rgba(0,0,0,.06)}
          .elevated-card{border:1px solid #e5e7eb; box-shadow:0 4px 16px rgba(0,0,0,.06)}
          .soft-chip, .chip{background:#f3f4f6; border:1px solid #e5e7eb; color:#111827}
          .amount-positive{color:#059669}
          .glass-card{background: rgba(255,255,255,0.6); border:1px solid rgba(17,24,39,0.08); box-shadow: 0 8px 28px rgba(0,0,0,0.08)}
          .glass-title{color:#111827}
          .neon-indigo{color:#4f46e5; text-shadow:0 0 14px rgba(99,102,241,.35)}
          .neon-green{color:#059669; text-shadow:0 0 14px rgba(16,185,129,.3)}
          .neon-pink{color:#db2777; text-shadow:0 0 14px rgba(236,72,153,.28)}
          .search-offer-card{background:#ffffff; border:1px solid #e5e7eb; box-shadow:0 4px 16px rgba(0,0,0,.06)}
          .best-offer-panel{background:#f8fafc; border:1px solid #e5e7eb}
        }
        /* Dark theme */
        @media (prefers-color-scheme: dark){
          .card{background:rgba(17,24,39,0.35); border:1px solid rgba(255,255,255,.08); box-shadow:0 10px 24px rgba(0,0,0,.45)}
          .elevated-card{border:1px solid rgba(255,255,255,.08); box-shadow:0 10px 24px rgba(0,0,0,.45)}
          .soft-chip, .chip{background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.1); color:#e5e7eb}
          .amount-positive{color:#10b981}
          .glass-card{background: rgba(17,24,39,0.35); border:1px solid rgba(255,255,255,0.08); box-shadow: 0 14px 38px rgba(0,0,0,0.55)}
          .glass-title{color:#e5e7eb}
          .neon-indigo{color:#818cf8; text-shadow:0 0 14px rgba(99,102,241,.55)}
          .neon-green{color:#22c55e; text-shadow:0 0 14px rgba(34,197,94,.5)}
          .neon-pink{color:#f472b6; text-shadow:0 0 14px rgba(244,114,182,.5)}
          .search-offer-card{background:rgba(17,24,39,0.35); border:1px solid rgba(255,255,255,.08); box-shadow:0 12px 28px rgba(0,0,0,.55)}
          .best-offer-panel{background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.12)}
        }
      `}</style>
        {activeTab === 'deals' && (
          <div className="dashboard-main">
            <div className="card card-deals">
            <div className="card-heading">
              <h3 className="card-title">🔥 Deals & Offers (Interest-based)</h3>
              <div className="card-heading-actions">
                <button onClick={refreshInterestDeals} disabled={dealsLoading} className="btn btn-secondary">
                  {dealsLoading ? 'Refreshing...' : 'Refresh'}
                </button>
              </div>
            </div>
            <div className="deals-meta">
              {dealsLastRefreshed && (
                <time dateTime={dealsLastRefreshed}>Last refreshed: {new Date(dealsLastRefreshed).toLocaleString()}</time>
              )}
              {dealsTermsUsed && dealsTermsUsed.length > 0 && (
                <div className="deals-terms">
                  {dealsTermsUsed.map((t,i) => <span key={i} className="chip">{t}</span>)}
                </div>
              )}
            </div>
            {dealsError && <div className="status-note status-note--error">{dealsError}</div>}
            {!dealsLoading && (!interestDeals || interestDeals.length === 0) && (
              <div className="status-note status-note--muted">Click refresh to load deals.</div>
            )}
            {dealsLoading && <div className="status-note status-note--info">Loading deals...</div>}
            {!dealsLoading && interestDeals && interestDeals.length > 0 && (() => {
              // Group deals by Category · Subcategory label
              const groups = new Map();
              const labelFor = (d) => {
                const cap = (s) => s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
                const cat = d.category ? cap(d.category) : 'Interests';
                const rawSub = d.subcategory && (!d.category || d.subcategory.toLowerCase() !== d.category.toLowerCase()) ? d.subcategory : (d.term_used || 'Featured');
                const sub = cap(rawSub);
                return `${cat} · ${sub}`;
              };
              interestDeals.forEach(d => {
                const label = labelFor(d);
                if (!groups.has(label)) groups.set(label, []);
                groups.get(label).push(d);
              });
              const sections = Array.from(groups.entries()).sort((a,b) => b[1].length - a[1].length);
              return (
                <div className="deals-grid">
                  {sections.map(([label, items], idx) => (
                    <div key={idx} className="deals-section">
                      <h4>{label} ({items.length})</h4>
                      <div className="search-results-grid">
                        {items.map((d,i) => (
                          <DealCard key={`${idx}-${i}`} deal={d} userId={USER_ID} API_BASE={API_BASE} />
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              );
            })()}
            </div>
          </div>
        )}
      {/* Product Search Tab */}
      {activeTab === "search" && (
        <div className="dashboard-main">
          <div className="card product-search-panel">
          <div className="card-heading">
            <h3 className="card-title">🔍 Product Search: Find Cheapest Offers</h3>
          </div>
          <form onSubmit={handleProductSearch} className="product-search-form">
            <input
              type="text"
              value={productSearchQuery}
              onChange={e => setProductSearchQuery(e.target.value)}
              placeholder="Enter product name (e.g., iPhone 14, Samsung TV)"
              className="filter-field"
              required
            />
            <select
              value={selectedPlatform}
              onChange={(e) => handlePlatformChange(e.target.value)}
              title="Choose a platform or enable custom selection"
              className="filter-field"
            >
              <option value="all">All Platforms</option>
              <option value="amazon">Amazon</option>
              <option value="flipkart">Flipkart</option>
              <option value="meesho">Meesho</option>
              <option value="jiomart">JioMart</option>
              <option value="custom">Custom Selection</option>
            </select>
            {/* Price range moved to Advanced Filters section */}
            <button
              type="submit"
              className="btn btn-primary"
              disabled={searchLoading}
            >
              {searchLoading ? 'Searching...' : 'Search Offers'}
            </button>
          </form>
          {searchError && (
            <div className="inline-error">{searchError}</div>
          )}
          <details className="advanced-filters">
            <summary className="section-tab">Advanced Filters</summary>
            <div className="filter-grid">
              <input
                type="number"
                min={0}
                step={1}
                value={minPrice}
                onChange={e => setMinPrice(e.target.value)}
                placeholder="Min Price (₹)"
                title="Only show results priced above this amount"
                className="filter-field"
              />
              <input
                type="number"
                min={0}
                step={1}
                value={maxPrice}
                onChange={e => setMaxPrice(e.target.value)}
                placeholder="Max Price (₹)"
                title="Only show results priced below this amount"
                className="filter-field"
              />
              <input
                type="number"
                min={0}
                max={100}
                step={1}
                value={minDiscount}
                onChange={e => setMinDiscount(e.target.value)}
                placeholder="Min Discount (%)"
                title="Require at least this discount percentage"
                className="filter-field"
              />
              <input
                type="number"
                min={0}
                step={1}
                value={maxDeliveryDays}
                onChange={e => setMaxDeliveryDays(e.target.value)}
                placeholder="Max Delivery Days"
                title="Show offers delivering within this many days"
                className="filter-field"
              />
              <input
                type="number"
                min={0}
                step={1}
                value={minPurchaseCount}
                onChange={e => setMinPurchaseCount(e.target.value)}
                placeholder="Min Purchases"
                title="Only show products with at least this many recent purchases"
                className="filter-field"
              />
            </div>
            {selectedPlatform === 'custom' && (
              <div className="custom-platforms">
                <h4 className="subtle-heading">Select Platforms</h4>
                <div className="platform-selectors">
                  {platformOptions.map(option => (
                    <label key={option.value}>
                      <input
                        type="checkbox"
                        checked={customPlatforms.includes(option.value)}
                        onChange={() => handleCustomPlatformToggle(option.value)}
                      />
                      {option.label}
                    </label>
                  ))}
                </div>
              </div>
            )}
          </details>
          {searchMeta && (
            <div className="search-meta-banner">
              <div className="search-meta-pill">Offers: {searchMeta.filteredCount} of {searchMeta.totalOffers}</div>
              {searchMeta.appliedFilters && Object.keys(searchMeta.appliedFilters).length > 0 && (
                <div className="section-tab-bar">
                  {Object.entries(searchMeta.appliedFilters).map(([key, value]) => (
                    <span key={key} className="section-tab active">
                      {`${key.replace(/_/g, ' ')}: ${Array.isArray(value) ? value.join(', ') : value}`}
                    </span>
                  ))}
                </div>
              )}
              {searchMeta.bestOffer && (
                <div className="search-meta-pill search-meta-highlight">
                  Best pick: {searchMeta.bestOffer.vendor || searchMeta.bestOffer.platform || 'Platform'}
                  {searchMeta.bestOffer.price ? ` @ ₹${searchMeta.bestOffer.price}` : ''}
                </div>
              )}
              {searchMeta.bestExplanation && (
                <details className="best-offer-panel expandable">
                  <summary className="section-tab section-tab-compact">🧠 Why this is the best</summary>
                  <div className="muted-copy">
                    <div className="subtle-heading">{searchMeta.bestExplanation.summary || 'Explanation unavailable.'}</div>
                    {Array.isArray(searchMeta.bestExplanation.factors) && searchMeta.bestExplanation.factors.length > 0 && (
                      <div className="offer-tags spacing-sm">
                        {searchMeta.bestExplanation.factors.map((f, i) => (
                          <span key={i} className="chip chip-indigo">
                            {(f.factor || f.name || 'Factor') + (f.reason ? `: ${f.reason}` : '')}
                          </span>
                        ))}
                      </div>
                    )}
                    {Array.isArray(searchMeta.bestExplanation.factors) && searchMeta.bestExplanation.factors.length > 0 && (
                      <div className="subtle-list">
                        {searchMeta.bestExplanation.factors.map((f, i) => (
                          <div key={i} className="subtle-list-row">
                            <strong>{f.factor || f.name || 'Factor'}</strong>
                            {f.value !== undefined && <span>value: {String(f.value)}</span>}
                            {f.weight !== undefined && <span>weight: {String(f.weight)}</span>}
                            {f.contribution !== undefined && (
                              <span>contrib: {Number(f.contribution).toFixed ? Number(f.contribution).toFixed(3) : String(f.contribution)}</span>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </details>
              )}
            </div>
          )}
          {searchResults.length > 0 && (() => {
            const parsePrice = (p) => {
              try { return parseFloat(String(p).replace('₹','').replace(/,/g,'')); } catch { return Infinity; }
            };
            const best = searchResults.reduce((acc, o) => {
              const v = parsePrice(o.price);
              return v < acc.v ? { v, o } : acc;
            }, { v: Infinity, o: null });
            const bestVendor = best.o?.vendor || best.o?.platform || 'Unknown';
            const bestPrice = best.v !== Infinity ? best.v : null;
            const filterSummary = searchMeta || {};
            const appliedFilters = filterSummary.applied_filters || {};
            const filterKeys = Object.keys(appliedFilters);
            return (
              <>
                {(filterSummary.filtered_count !== undefined || filterKeys.length > 0) && (
                  <div className="search-meta-banner">
                    {filterSummary.filtered_count !== undefined && filterSummary.total_offers !== undefined && (
                      <div className="search-meta-pill">
                        {`Showing ${filterSummary.filtered_count ?? searchResults.length} of ${filterSummary.total_offers ?? searchResults.length} offers`}
                      </div>
                    )}
                    {filterKeys.length > 0 && (
                      <div className="section-tab-bar">
                        {filterKeys.map((key) => {
                          const value = appliedFilters[key];
                          const prettyKey = key.replace(/_/g, ' ');
                          const prettyValue = Array.isArray(value) ? value.join(', ') : value;
                          return (
                            <span key={key} className="section-tab active">
                              {`${prettyKey}: ${prettyValue}`}
                            </span>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
                <div className="best-offer-panel">
                  {bestPrice ? `Best price: ₹${bestPrice.toLocaleString()} at ${bestVendor}` : 'Comparison available'}
                </div>
                <div className="search-results-grid">
                  {searchResults.map((offer, idx) => {
                    const priceNum = parsePrice(offer.price);
                    const isBest = bestPrice !== null && priceNum === bestPrice;
                    const discountLabel = offer.discount || (offer.discount_percent ? `${offer.discount_percent}% off` : null);
                    let deliveryLabel = null;
                    if (typeof offer.delivery_days === 'number') {
                      if (offer.delivery_days <= 0) {
                        deliveryLabel = 'Arrives today';
                      } else if (offer.delivery_days === 1) {
                        deliveryLabel = 'Arrives tomorrow';
                      } else {
                        deliveryLabel = `Arrives in ${offer.delivery_days} days`;
                      }
                    }
                    const purchaseLabel = typeof offer.purchase_count === 'number' && offer.purchase_count > 0
                      ? `${offer.purchase_count.toLocaleString()} bought recently`
                      : null;
                    let expectedBy = null;
                    if (offer.expected_by) {
                      // Prefer expected_by from backend if available
                      try {
                        const d = new Date(offer.expected_by);
                        expectedBy = isNaN(d.getTime()) ? String(offer.expected_by) : d.toLocaleDateString();
                      } catch {
                        expectedBy = String(offer.expected_by);
                      }
                    } else if (typeof offer.delivery_days === 'number') {
                      try {
                        const d = new Date();
                        d.setDate(d.getDate() + Math.max(0, offer.delivery_days));
                        expectedBy = d.toLocaleDateString();
                      } catch {}
                    }
                    return (
                      <div key={idx} className={`search-offer-card ${isBest ? 'best-offer' : ''}`}>
                        {isBest && <div className="best-flag">Best</div>}
                        {offer.image && (
                          <div className="offer-image">
                            <img
                              src={offer.image}
                              alt={offer.name || 'Product image'}
                              loading="lazy"
                            />
                          </div>
                        )}
                        <h4>{offer.name || offer.product_name || 'Product'}</h4>
                        <div className="offer-price">₹ {offer.price}</div>
                        <div className="offer-tags">
                          {offer.discount && (
                            <span className="offer-tag offer-tag--discount">🔖 {offer.discount}</span>
                          )}
                          {typeof offer.discount_percent === 'number' && !offer.discount && (
                            <span className="offer-tag offer-tag--percent">🔖 {`${offer.discount_percent.toFixed(0)}% off`}</span>
                          )}
                          {typeof offer.delivery_days === 'number' && (
                            <span className="offer-tag offer-tag--delivery">
                              🚚 {offer.delivery_days === 0 ? 'Same-day delivery' : `Deliver in ${offer.delivery_days} day${offer.delivery_days === 1 ? '' : 's'}`}
                            </span>
                          )}
                          {/* purchase_count shown below in summary chips to avoid duplication */}
                        </div>
                        <div className="offer-meta-line">
                          <span>{offer.vendor || offer.platform || 'Other'}</span>
                          {(offer.rating || offer.review_count) && (
                            <span>
                              {offer.rating ? `⭐ ${offer.rating}` : ''}
                              {offer.rating && offer.review_count ? ' • ' : ''}
                              {offer.review_count ? `(${offer.review_count.toLocaleString()})` : ''}
                            </span>
                          )}
                          {typeof offer.score === 'number' && (
                            <span className="chip chip-warning ml-auto">
                              Score: {offer.score}
                            </span>
                          )}
                        </div>
                        {(discountLabel || deliveryLabel || purchaseLabel || offer.best_seller || offer.order_within) && (
                          <div className="offer-flags">
                            {offer.best_seller && (
                              <span className="offer-tag offer-tag--hot">🔥 {offer.best_tag ? offer.best_tag : 'Best Seller'}</span>
                            )}
                            {discountLabel && (
                              <span className="offer-tag offer-tag--discount">🔖 {discountLabel}</span>
                            )}
                            {deliveryLabel && (
                              <span className="offer-tag offer-tag--delivery">🚚 {deliveryLabel}{expectedBy ? ` · Expected by ${expectedBy}` : ''}</span>
                            )}
                            {offer.order_within && (
                              <span className="offer-tag offer-tag--urgency">⏳ Order within {offer.order_within}</span>
                            )}
                            {purchaseLabel && (
                              <span className="offer-tag offer-tag--social">👥 {purchaseLabel}</span>
                            )}
                          </div>
                        )}
                        <div className="offer-meta-grid">
                          {offer.vendor && (
                            <div>
                              <span className="meta-label">Vendor</span>
                              <div className="meta-value">{offer.vendor}</div>
                            </div>
                          )}
                          {offer.platform && (
                            <div>
                              <span className="meta-label">Platform</span>
                              <div className="meta-value">{offer.platform}</div>
                            </div>
                          )}
                          {offer.discount_percent && (
                            <div>
                              <span className="meta-label">Discount</span>
                              <div className="meta-value">{offer.discount_percent}%</div>
                            </div>
                          )}
                          {offer.return_policy && (
                            <div>
                              <span className="meta-label">Return Policy</span>
                              <div className="meta-value">{offer.return_policy}</div>
                            </div>
                          )}
                        </div>
                        {offer.link && (
                          <a
                            href={offer.link}
                            target="_blank"
                            rel="noopener noreferrer"
                            onClick={() => {
                              try {
                                const paramsTrack = new URLSearchParams();
                                paramsTrack.set('user_id', String(USER_ID));
                                paramsTrack.set('event_type', 'offer_click');
                                paramsTrack.set('source', 'in-app');
                                paramsTrack.set('url', offer.link);
                                paramsTrack.set('domain', (offer.vendor || offer.platform || ''));
                                paramsTrack.set('query', (offer.name || offer.product_name || ''));
                                fetch(`${API_BASE}/enhanced/track-event?${paramsTrack.toString()}`, { method: 'POST', keepalive: true }).catch(() => {});
                              } catch {}
                            }}
                            className="ghost-link"
                          >Buy Now</a>
                        )}
                        {offer.description && (
                          <div className="muted-copy mt-relaxed">{offer.description}</div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </>
            );
          })()}
          </div>
        </div>
      )}
      {/* Product Search Alpha Tab */}
      {activeTab === 'searchAlpha' && (
        <div className="dashboard-main">
          <div className="card product-search-panel">
            <div className="card-heading">
              <h3 className="card-title">🧪 Product Search Alpha (Direct SERP)</h3>
            </div>
            <form onSubmit={handleAlphaSearch} className="product-search-form">
              <input
                type="text"
                value={alphaQuery}
                onChange={e => setAlphaQuery(e.target.value)}
                placeholder="Enter product name (e.g., iPhone 14, smartwatch)"
                className="filter-field"
                required
              />
              <select
                value={alphaSelectedPlatform}
                onChange={(e) => setAlphaSelectedPlatform(e.target.value)}
                title="Choose a platform or enable custom selection"
                className="filter-field"
              >
                <option value="all">All Platforms</option>
                <option value="amazon">Amazon</option>
                <option value="flipkart">Flipkart</option>
                <option value="meesho">Meesho</option>
                <option value="jiomart">JioMart</option>
                <option value="croma">Croma</option>
                <option value="reliancedigital">Reliance Digital</option>
                <option value="tatacliq">TataCliq</option>
                <option value="custom">Custom Selection</option>
              </select>
              <button type="submit" className="btn btn-primary" disabled={alphaLoading}>
                {alphaLoading ? 'Searching...' : 'Search'}
              </button>
            </form>
            {alphaError && <div className="inline-error">{alphaError}</div>}
            <details className="advanced-filters">
              <summary className="section-tab">Advanced Filters</summary>
              <div className="filter-grid">
                <input
                  type="number"
                  min={0}
                  step={1}
                  value={alphaMinPrice}
                  onChange={e => setAlphaMinPrice(e.target.value)}
                  placeholder="Min Price (₹)"
                  className="filter-field"
                />
                <input
                  type="number"
                  min={0}
                  step={1}
                  value={alphaMaxPrice}
                  onChange={e => setAlphaMaxPrice(e.target.value)}
                  placeholder="Max Price (₹)"
                  className="filter-field"
                />
                <input
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  value={alphaMinDiscount}
                  onChange={e => setAlphaMinDiscount(e.target.value)}
                  placeholder="Min Discount (%)"
                  className="filter-field"
                />
                <input
                  type="number"
                  min={0}
                  step={1}
                  value={alphaMaxDeliveryDays}
                  onChange={e => setAlphaMaxDeliveryDays(e.target.value)}
                  placeholder="Max Delivery Days"
                  className="filter-field"
                />
                <input
                  type="number"
                  min={0}
                  max={5}
                  step={0.1}
                  value={alphaMinRating}
                  onChange={e => setAlphaMinRating(e.target.value)}
                  placeholder="Min Rating (0-5)"
                  className="filter-field"
                />
                <input
                  type="number"
                  min={0}
                  step={1}
                  value={alphaMinReviewCount}
                  onChange={e => setAlphaMinReviewCount(e.target.value)}
                  placeholder="Min Reviews"
                  className="filter-field"
                />
                <label style={{display:'flex', alignItems:'center', gap:'.5rem'}}>
                  <input
                    type="checkbox"
                    checked={alphaRequireImage}
                    onChange={(e) => setAlphaRequireImage(e.target.checked)}
                  />
                  Require image
                </label>
              </div>
              {alphaSelectedPlatform === 'custom' && (
                <div className="custom-platforms">
                  <h4 className="subtle-heading">Select Platforms</h4>
                  <div className="platform-selectors">
                    {platformOptions.map(option => (
                      <label key={option.value}>
                        <input
                          type="checkbox"
                          checked={alphaCustomPlatforms.includes(option.value)}
                          onChange={() => setAlphaCustomPlatforms(prev => prev.includes(option.value) ? prev.filter(p => p !== option.value) : [...prev, option.value])}
                        />
                        {option.label}
                      </label>
                    ))}
                  </div>
                </div>
              )}
            </details>
            {!alphaLoading && alphaResults.length === 0 && !alphaError && (
              <div className="status-note status-note--muted">Run a search to load direct SERP offers.</div>
            )}
            {alphaLoading && <div className="status-note status-note--info">Loading results...</div>}
            {!alphaLoading && alphaResults.length > 0 && (() => {
              const parsePrice = (p) => {
                try { return parseFloat(String(p).replace('₹','').replace(/,/g,'')); } catch { return Infinity; }
              };
              const best = alphaResults.reduce((acc, o) => {
                const v = parsePrice(o.price);
                return v < acc.v ? { v, o } : acc;
              }, { v: Infinity, o: null });
              const bestVendor = best.o?.vendor || best.o?.platform || 'Unknown';
              const bestPrice = best.v !== Infinity ? best.v : null;
              return (
                <>
                  <div className="best-offer-panel" style={{display:'flex', alignItems:'center', gap:'0.75rem', flexWrap:'wrap'}}>
                    <span>{bestPrice ? `Best price: ₹${bestPrice.toLocaleString()} at ${bestVendor}` : 'Comparison available'}</span>
                    {alphaBestExplanation && (
                      <>
                        <button
                          type="button"
                          className="section-tab section-tab-compact"
                          onClick={() => setAlphaShowWhy(v => !v)}
                          title="Explain why this is the best"
                        >
                          🧠 Why Best
                        </button>
                      </>
                    )}
                  </div>
                  {alphaMeta && alphaMeta.appliedFilters && Object.keys(alphaMeta.appliedFilters).length > 0 && (
                    <div className="search-meta-banner" style={{marginTop:'.25rem'}}>
                      <div className="section-tab-bar">
                        {Object.entries(alphaMeta.appliedFilters).map(([key, value]) => (
                          <span key={key} className="section-tab active">
                            {`${key.replace(/_/g, ' ')}: ${Array.isArray(value) ? value.join(', ') : value}`}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {alphaBestExplanation && alphaShowWhy && (
                    <div className="best-offer-panel expandable" style={{marginTop:'0.5rem'}}>
                      <div className="muted-copy">
                        <div className="subtle-heading">{alphaBestExplanation.summary || 'Explanation unavailable.'}</div>
                        {/* Prefer facts (simple strings), fallback to factors */}
                        {Array.isArray(alphaBestExplanation.facts) && alphaBestExplanation.facts.length > 0 ? (
                          <div className="offer-tags spacing-sm">
                            {alphaBestExplanation.facts.map((t, i) => (
                              <span key={i} className="chip chip-indigo">{t}</span>
                            ))}
                          </div>
                        ) : Array.isArray(alphaBestExplanation.factors) && alphaBestExplanation.factors.length > 0 ? (
                          <div className="offer-tags spacing-sm">
                            {alphaBestExplanation.factors.map((f, i) => (
                              <span key={i} className="chip chip-indigo">
                                {(f.factor || f.name || 'Factor') + (f.reason ? `: ${f.reason}` : '')}
                              </span>
                            ))}
                          </div>
                        ) : null}
                      </div>
                    </div>
                  )}
                  <div className="search-results-grid">
                    {alphaResults.map((offer, idx) => {
                      const priceNum = parsePrice(offer.price);
                      const isBest = bestPrice !== null && priceNum === bestPrice;
                      const discountLabel = offer.discount || (offer.discount_percent ? `${offer.discount_percent}% off` : null);
                      let deliveryLabel = null;
                      if (typeof offer.delivery_days === 'number') {
                        if (offer.delivery_days <= 0) {
                          deliveryLabel = 'Arrives today';
                        } else if (offer.delivery_days === 1) {
                          deliveryLabel = 'Arrives tomorrow';
                        } else {
                          deliveryLabel = `Arrives in ${offer.delivery_days} days`;
                        }
                      }
                      let expectedBy = null;
                      if (offer.expected_by) {
                        try {
                          const d = new Date(offer.expected_by);
                          expectedBy = isNaN(d.getTime()) ? String(offer.expected_by) : d.toLocaleDateString();
                        } catch { expectedBy = String(offer.expected_by); }
                      }
                      const purchaseLabel = typeof offer.purchase_count === 'number' && offer.purchase_count > 0
                        ? `${offer.purchase_count.toLocaleString()} bought recently`
                        : null;
                      return (
                        <div key={idx} className={`search-offer-card ${isBest ? 'best-offer' : ''}`}>
                          {isBest && <div className="best-flag">Best</div>}
                          {offer.image && (
                            <div className="offer-image">
                              <img src={offer.image} alt={offer.name || 'Product image'} loading="lazy" />
                            </div>
                          )}
                          <h4>{offer.name || offer.title || offer.product_name || 'Product'}</h4>
                          <div className="offer-price">₹ {offer.price}</div>
                          <div className="offer-tags">
                            {(typeof offer.delivery_days === 'number' || offer.delivery_info) && (
                              <span className="offer-tag offer-tag--delivery">
                                {(() => {
                                  if (typeof offer.delivery_days === 'number') {
                                    return `🚚 ${offer.delivery_days === 0 ? 'Same-day delivery' : `Deliver in ${offer.delivery_days} day${offer.delivery_days === 1 ? '' : 's'}`}`;
                                  }
                                  if (offer.delivery_info) {
                                    return `🚚 ${offer.delivery_info}`;
                                  }
                                  return null;
                                })()}
                              </span>
                            )}
                          </div>
                          <div className="offer-meta-line">
                            <span>{offer.vendor || offer.platform || 'Other'}</span>
                            {(offer.rating || offer.review_count) && (
                              <span>
                                {offer.rating ? `⭐ ${offer.rating}` : ''}
                                {offer.rating && offer.review_count ? ' • ' : ''}
                                {offer.review_count ? `(${Number(offer.review_count).toLocaleString()})` : ''}
                              </span>
                            )}
                            {typeof offer.score === 'number' && (
                              <span className="chip chip-warning ml-auto">Score: {offer.score}</span>
                            )}
                          </div>
                          {(discountLabel || deliveryLabel || purchaseLabel || offer.best_seller || offer.order_within || offer.original_price || offer.old_price_raw) && (
                            <div className="offer-flags">
                              {offer.best_seller && (
                                <span className="offer-tag offer-tag--hot">🔥 {offer.best_tag ? offer.best_tag : 'Best Seller'}</span>
                              )}
                              {discountLabel && (
                                <span className="offer-tag offer-tag--percent" style={{background:'#fff1f2', color:'#be123c', border:'1px solid #fecdd3'}}>🔖 {discountLabel}</span>
                              )}
                              {deliveryLabel && (
                                <span className="offer-tag offer-tag--delivery">🚚 {deliveryLabel}{expectedBy ? ` · Expected by ${expectedBy}` : ''}</span>
                              )}
                              {offer.order_within && (
                                <span className="offer-tag offer-tag--urgency">⏳ Order within {offer.order_within}</span>
                              )}
                              {purchaseLabel && (
                                <span className="offer-tag offer-tag--social">👥 {purchaseLabel}</span>
                              )}
                              {(typeof offer.original_price === 'number' || offer.old_price_raw) && (
                                <span className="offer-tag" style={{background:'#f3f4f6', color:'#111827', border:'1px solid #e5e7eb', textDecoration:'line-through'}}>
                                  {`₹ ${typeof offer.original_price === 'number' ? Number(offer.original_price).toLocaleString() : String(offer.old_price_raw)}`}
                                </span>
                              )}
                            </div>
                          )}
                          <div className="offer-meta-grid">
                            {offer.vendor && (
                              <div>
                                <span className="meta-label">Vendor</span>
                                <div className="meta-value">{offer.vendor}</div>
                              </div>
                            )}
                            {offer.platform && (
                              <div>
                                <span className="meta-label">Platform</span>
                                <div className="meta-value">{offer.platform}</div>
                              </div>
                            )}
                            {offer.discount_percent && (
                              <div>
                                <span className="meta-label">Discount</span>
                                <div className="meta-value">{offer.discount_percent}%</div>
                              </div>
                            )}
                            {offer.return_policy && (
                              <div>
                                <span className="meta-label">Return Policy</span>
                                <div className="meta-value">{offer.return_policy}</div>
                              </div>
                            )}
                          </div>
                          {offer.link && (
                            <a
                              href={offer.link}
                              target="_blank"
                              rel="noopener noreferrer"
                              onClick={() => {
                                try {
                                  const paramsTrack = new URLSearchParams();
                                  paramsTrack.set('user_id', String(USER_ID));
                                  paramsTrack.set('event_type', 'offer_click');
                                  paramsTrack.set('source', 'in-app');
                                  paramsTrack.set('url', offer.link);
                                  paramsTrack.set('domain', (offer.vendor || offer.platform || ''));
                                  paramsTrack.set('query', (offer.name || offer.title || ''));
                                  fetch(`${API_BASE}/enhanced/track-event?${paramsTrack.toString()}`, { method: 'POST', keepalive: true }).catch(() => {});
                                } catch {}
                              }}
                              className="ghost-link"
                            >Buy Now</a>
                          )}
                          {offer.description && (
                            <div className="muted-copy mt-relaxed">{offer.description}</div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </>
              );
            })()}
          </div>
        </div>
      )}

        {/* E-Commerce Products Tab */}
        {activeTab === 'ecommerce' && (
          <div className="dashboard-main">
            <div className="card">
            <h3>🛍️ E-Commerce Products (Amazon Orders)</h3>
            <div style={{display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '1.5rem'}}>
              <input
                type="number"
                min={1}
                max={50}
                value={amazonFetchCount}
                onChange={e => setAmazonFetchCount(Number(e.target.value) || 1)}
                style={{width: '80px', padding: '0.5em', borderRadius: '6px', border: '1px solid #d9d9d9', fontSize: '1rem'}}
                placeholder="Count"
              />
              <button
                className="btn btn-amazon"
                style={{padding: '0.5em 1.5em', fontWeight: 500, fontSize: '1rem'}}
                onClick={handleFetchAmazonOrders}
                disabled={isFetchingAmazonOrders}
              >
                {isFetchingAmazonOrders ? `Fetching ${amazonFetchCount} Products...` : `Fetch ${amazonFetchCount} Products`}
              </button>
            </div>
            {amazonOrders.length === 0 ? (
              <div className="empty-state">
                <p>No e-commerce products found. Use the above option to import.</p>
              </div>
            ) : (
              <div className="ecommerce-products-grid">
                {amazonOrders.map((order, idx) => (
                  <div key={idx} className="ecommerce-product-card">
                    <h4>{order.name}</h4>
                    <div className="offer-price">₹ {order.price}</div>
                    {order.delivery_info && (
                      <span className="chip chip-success" style={{marginBottom: '0.5rem'}}>
                        🚚 {order.delivery_info}
                      </span>
                    )}
                    <div style={{display: 'flex', gap: '1rem', marginBottom: '0.75rem'}}>
                      <a href={order.product_link} target="_blank" rel="noopener noreferrer" style={{background: '#e6f7ff', color: '#1890ff', padding: '0.5em 1em', borderRadius: '6px', textDecoration: 'none', fontWeight: 500, boxShadow: '0 2px 8px rgba(24,144,255,0.08)'}}>View Product</a>
                    </div>
                    {/* Cheaper Offers Section - always show if offers exist */}
                    <div style={{marginTop: '1.5rem', width: '100%'}}>
                      <h5 style={{fontWeight: 600, color: '#27ae60', marginBottom: '0.5rem'}}>💸 Cheaper Offers</h5>
                      {order.cheaper_offers && order.cheaper_offers.length > 0 ? (
                        <ul style={{paddingLeft: '1.2em'}}>
                          {order.cheaper_offers.map((offer, i) => (
                            <li key={i} style={{marginBottom: '0.5em'}}>
                              <span style={{fontWeight: 500, color: '#222'}}>{offer.vendor || offer.platform || 'Other'}:</span>
                              <span style={{marginLeft: '0.5em', color: '#27ae60', fontWeight: 600}}>₹{offer.price}</span>
                              {offer.link && (
                                <a href={offer.link} target="_blank" rel="noopener noreferrer" style={{marginLeft: '0.75em', color: '#2980b9', textDecoration: 'underline'}}>View Offer</a>
                              )}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <div style={{color: '#888'}}>No cheaper offers found for this product.</div>
                      )}
                      {/* Offer detection button */}
                      <button
                        style={{marginTop: '1em', background: '#27ae60', color: '#fff', padding: '0.5em 1.2em', borderRadius: '6px', fontWeight: 600, border: 'none', cursor: 'pointer'}}
                        onClick={async () => {
                          try {
                            const params = new URLSearchParams({
                              product_name: order.name,
                              product_link: order.product_link || '',
                              user_id: String(USER_ID),
                              current_price: String(order.price ?? order.total ?? '')
                            });
                            const resp = await fetch(`http://localhost:8000/enhanced/detect-offers?${params.toString()}`);
                            if (!resp.ok) throw new Error('Failed to fetch offers');
                            const data = await resp.json();
                            if (data.cheaper_offers) {
                              setAmazonOrders(amazonOrders.map(o => o.id === order.id ? { ...o, cheaper_offers: data.cheaper_offers } : o));
                              alert(`Found ${data.cheaper_offers.length} cheaper offers!`);
                            } else {
                              alert('No new offers found.');
                            }
                          } catch (err) {
                            alert('Error detecting offers. Please try again.');
                          }
                        }}
                        title="Detect new offers for this product"
                      >🔍 Detect Offers</button>
                    </div>
                    {/* Delete order button */}
                    {order.id && (
                      <button
                        style={{marginTop: '1em', color: '#c0392b', background: 'none', border: '1px solid #c0392b', borderRadius: '6px', padding: '0.5em 1.2em', fontWeight: 500, cursor: 'pointer'}}
                        onClick={async () => {
                          await fetch(`http://localhost:8000/enhanced/delete-order/${order.id}`, { method: 'DELETE' });
                          setAmazonOrders(amazonOrders.filter(o => o.id !== order.id));
                        }}
                        title="Delete order"
                      >🗑️ Delete</button>
                    )}
                  </div>
                ))}
              </div>
            )}
            </div>
          </div>
        )}

      {/* Main Content */}
      <main className="dashboard-main">
        {error && (
          <div className="error-banner">
            <span className="error-icon">⚠️</span>
            <span>{error}</span>
          </div>
        )}


        {/* Add Product Form */}
        {showProductForm && (
          <div className="card form-card">
            <h3>📦 Add New Product</h3>
            <form onSubmit={addProduct} className="product-form">
              <div className="form-grid">
                <input
                  type="text"
                  placeholder="Product Name"
                  value={newProduct.name}
                  onChange={(e) => setNewProduct({...newProduct, name: e.target.value})}
                  required
                />
                <input
                  type="text"
                  placeholder="Vendor (e.g., Amazon, Flipkart)"
                  value={newProduct.vendor}
                  onChange={(e) => setNewProduct({...newProduct, vendor: e.target.value})}
                  required
                />
                <select
                  value={newProduct.category}
                  onChange={(e) => setNewProduct({...newProduct, category: e.target.value})}
                >
                  <option value="">Select Category</option>
                  <option value="electronics">Electronics</option>
                  <option value="fashion">Fashion</option>
                  <option value="food">Food</option>
                  <option value="groceries">Groceries</option>
                  <option value="home">Home</option>
                  <option value="beauty">Beauty</option>
                  <option value="books">Books</option>
                  <option value="sports">Sports</option>
                  <option value="toys">Toys</option>
                  <option value="other">Other</option>
                </select>
                <input
                  type="number"
                  placeholder="Price (₹)"
                  value={newProduct.price}
                  onChange={(e) => setNewProduct({...newProduct, price: e.target.value})}
                  required
                  step="0.01"
                />
                <textarea
                  placeholder="Product Description"
                  value={newProduct.description}
                  onChange={(e) => setNewProduct({...newProduct, description: e.target.value})}
                  rows="3"
                />
                <input
                  type="date"
                  placeholder="Purchase Date"
                  value={newProduct.purchase_date}
                  onChange={(e) => setNewProduct({...newProduct, purchase_date: e.target.value})}
                />
              </div>
              <div className="form-actions">
                <button type="submit" className="btn btn-success">
                  Add Product
                </button>
                <button 
                  type="button" 
                  onClick={() => setShowProductForm(false)}
                  className="btn btn-danger"
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Overview Tab */}
        {activeTab === 'overview' && dashboardData && (() => {
            // Reuse Smart Visual elements with a concise Overview-first layout
            const byMonth = computeMonthlyTotals(transactions);
            const months = Object.keys(byMonth).sort();
            const values = months.map(m=>byMonth[m]);
            const ytd = values.reduce((s,v)=>s+v,0);
            const avg = months.length? ytd/months.length : 0;
            const best = values.length? Math.max(...values):0;
            const worst = values.length? Math.min(...values):0;
            const catTotals = transactions.reduce((acc,t)=>{ const c=t.category||'Uncategorized'; acc[c]=(acc[c]||0)+Number(t.amount||0); return acc; },{});
            const sumCats = Object.values(catTotals).reduce((s,v)=>s+v,0) || 1;
            const colors = ['#6366f1','#22c55e','#ef4444','#f59e0b','#06b6d4','#a855f7','#84cc16','#e11d48','#0ea5e9'];
            const catEntries = Object.entries(catTotals).sort((a,b)=>b[1]-a[1]).slice(0,6);
            const TAU = Math.PI * 2; const cx = 90, cy = 90, r = 70, rIn = 44;
            const polar = (ang, rad)=>[cx + Math.cos(ang)*rad, cy + Math.sin(ang)*rad];
            const arcPath = (a0,a1)=>{ const [x0,y0] = polar(a0, r), [x1,y1] = polar(a1, r); const [xi,yi] = polar(a1, rIn), [xo,yo] = polar(a0, rIn); const large = (a1-a0) > Math.PI ? 1 : 0; return `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1} L ${xi} ${yi} A ${rIn} ${rIn} 0 ${large} 0 ${xo} ${yo} Z`; };
            // Current month summary
            const ym = new Date().toISOString().slice(0,7);
            const monthSpent = transactions.filter(t => (t.date||'').startsWith(ym)).reduce((s,t)=> s+Number(t.amount||0), 0);
            const monthIncome = (incomeEntries||[]).filter(i => (i.date||'').startsWith(ym)).reduce((s,i)=> s+Number(i.amount||0), 0);
            const remain = monthIncome - monthSpent;
            // Daily 30d for micro trend
            const dayMs = 24*60*60*1000; const today = new Date(); const start30 = new Date(today.getFullYear(), today.getMonth(), today.getDate()-29);
            const toKey = (d)=> d.toISOString().slice(0,10);
            const dailyMap = {}; transactions.forEach(t=>{ const k=(t.date||'').slice(0,10); if(!k) return; dailyMap[k]=(dailyMap[k]||0)+Number(t.amount||0); });
            const days = Array.from({length:30}, (_,i)=> new Date(start30.getTime()+i*dayMs));
            const daily = days.map(d=> dailyMap[toKey(d)]||0);
            const maxDaily = Math.max(1, ...daily);

            return (
              <div className="overview-shell">
                {/* Hero summary */}
                <div className="overview-hero glass-card">
                  <div className="hero-left">
                    <p className="eyebrow">Overview · This Month</p>
                    <h2 className="hero-balance">₹{Math.round(monthSpent).toLocaleString()} spent</h2>
                    <div className="hero-chips">
                      <span className="soft-chip">Income: ₹{Math.round(monthIncome).toLocaleString()}</span>
                      <span className={`soft-chip ${remain < 0 ? 'chip-danger' : 'chip-success'}`}>Remaining: ₹{Math.round(remain).toLocaleString()}</span>
                      <span className="soft-chip">YTD: ₹{Math.round(ytd).toLocaleString()}</span>
                    </div>
                  </div>
                  <div className="hero-metrics">
                    <div className="overview-kpi stat-card elevated-card overview-mini">
                      <div className="mini-chip mini-chip-indigo">Total Income</div>
                      <div className="mini-chip mini-chip-emerald">₹{Math.round(monthIncome).toLocaleString()}</div>
                      <div className="kpi-bar">
                        <span style={{width: `${Math.min(100, (monthIncome || 1) / Math.max(monthSpent, 1) * 80)}%`}}></span>
                      </div>
                    </div>
                    <div className="overview-kpi stat-card elevated-card overview-mini">
                      <div className="mini-chip mini-chip-indigo">Total Spent</div>
                      <div className="mini-chip mini-chip-emerald">₹{Math.round(monthSpent).toLocaleString()}</div>
                      <div className="kpi-bar kpi-bar-warm">
                        <span style={{width: '82%'}}></span>
                      </div>
                    </div>
                    <div className="overview-kpi stat-card elevated-card overview-mini">
                      <div className="mini-chip mini-chip-indigo">Remaining</div>
                      <div className={`mini-chip mini-chip-emerald ${remain < 0 ? 'text-danger' : 'text-success'}`}>₹{Math.round(remain).toLocaleString()}</div>
                      <div className="mini-chip mini-chip-amber">{remain < 0 ? 'Over budget' : 'On track'}</div>
                    </div>
                  </div>
                </div>

                {/* Quick KPIs */}
                <div className="overview-grid">
                  <div className="stat-card elevated-card overview-mini">
                    <div className="mini-chip mini-chip-indigo">YTD Spend</div>
                    <div className="mini-chip mini-chip-emerald">₹{Math.round(ytd).toLocaleString()}</div>
                    <div className="mini-chip mini-chip-amber">Cumulative across all months</div>
                  </div>
                  <div className="stat-card elevated-card overview-mini">
                    <div className="mini-chip mini-chip-indigo">Avg / Month</div>
                    <div className="mini-chip mini-chip-emerald">₹{Math.round(avg).toLocaleString()}</div>
                    <div className="mini-chip mini-chip-amber">Smoothed over {months.length || 1} months</div>
                  </div>
                  <div className="stat-card elevated-card overview-mini">
                    <div className="mini-chip mini-chip-indigo">Highest Month</div>
                    <div className="mini-chip mini-chip-emerald">₹{Math.round(best).toLocaleString()}</div>
                    <div className="mini-chip mini-chip-amber">Peak spend so far</div>
                  </div>
                  <div className="stat-card elevated-card overview-mini">
                    <div className="mini-chip mini-chip-indigo">Lowest Month</div>
                    <div className="mini-chip mini-chip-emerald">₹{Math.round(worst).toLocaleString()}</div>
                    <div className="mini-chip mini-chip-amber">Most efficient month</div>
                  </div>
                </div>

                {/* Categories + Micro Trend */}
                <div className="overview-panels">
                  <div className="glass-card overview-panel">
                    <div className="panel-heading">
                      <div>
                        <p className="eyebrow">Spending split</p>
                        <h3 className="panel-title">Top Categories</h3>
                      </div>
                      <span className="soft-chip">₹{Math.round(sumCats).toLocaleString()} total</span>
                    </div>
                    <div className="panel-body split">
                      <div className="donut-wrap">
                        <svg width="220" height="220" viewBox="0 0 180 180" aria-label="Category distribution" role="img">
                          {(()=>{ let start = -Math.PI/2; return catEntries.map(([c,v],i)=>{ const frac = (v/sumCats); const end = start + frac*TAU; const d = arcPath(start,end); const seg = <path key={c} d={d} fill={colors[i%colors.length]} opacity="0.95"/>; start = end; return seg; }); })()}
                          <circle cx={cx} cy={cy} r={rIn-2} fill="transparent"/>
                          <text x={cx} y={cy-2} textAnchor="middle" fontSize="12" opacity="0.8">Total</text>
                          <text x={cx} y={cy+14} textAnchor="middle" fontSize="14" fontWeight="600">₹{Math.round(sumCats).toLocaleString()}</text>
                        </svg>
                      </div>
                      <div className="category-list">
                        {catEntries.map(([c,v],i)=> (
                          <div key={c} className="stat-card elevated-card category-chip">
                            <span className="dot" style={{background:colors[i%colors.length]}}></span>
                            <div className="category-meta">
                              <strong>{c}</strong>
                              <small>{((v/sumCats)*100).toFixed(1)}% of spend</small>
                            </div>
                            <span className="soft-chip">₹{Math.round(v).toLocaleString()}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="glass-card overview-panel micro-trend">
                    <div className="panel-heading">
                      <div>
                        <p className="eyebrow">Last 30 days</p>
                        <h3 className="panel-title">Daily Spending Trend</h3>
                      </div>
                      <span className="soft-chip">{days[0].toLocaleDateString()} → {days[days.length-1].toLocaleDateString()}</span>
                    </div>
                    <div className="micro-chart">
                      <svg width="100%" height="160" viewBox="0 0 600 160" preserveAspectRatio="none">
                        {(()=>{ const W=600,H=160,pad=16; const plotH=H-pad*2; const xFor=(i)=> pad + (i/(daily.length-1))*(W-pad*2); const yFor=(v)=> H - pad - (v/maxDaily)*(plotH*0.82); const path = daily.map((v,i)=> `${i===0?'M':'L'} ${xFor(i)} ${yFor(v)}`).join(' '); return (
                          <g>
                            <defs>
                              <linearGradient id="overviewArea" x1="0%" y1="0%" x2="0%" y2="100%">
                                <stop offset="0%" stopColor="#6366f1" stopOpacity="0.35" />
                                <stop offset="100%" stopColor="#0ea5e9" stopOpacity="0.05" />
                              </linearGradient>
                            </defs>
                            <path d={`M ${xFor(0)} ${H-pad} ` + daily.map((v,i)=>`L ${xFor(i)} ${yFor(v)}`).join(' ') + ` L ${xFor(daily.length-1)} ${H-pad} Z`} fill="url(#overviewArea)" />
                            <path d={path} stroke="#6366f1" strokeWidth="2.5" fill="none" strokeLinecap="round" className="glow-line"/>
                            {daily.map((v,i)=> (
                              <circle key={i} cx={xFor(i)} cy={yFor(v)} r="2.8" fill="#06b6d4" opacity="0.85" />
                            ))}
                          </g>
                        ); })()}
                      </svg>
                    </div>
                    <div className="micro-legend">
                      <span className="chip">Peak: ₹{Math.round(Math.max(...daily)).toLocaleString()}</span>
                      <span className="chip chip-success">Avg: ₹{Math.round(daily.reduce((a,b)=>a+b,0)/daily.length || 0).toLocaleString()}</span>
                      <span className="chip chip-warning">Min: ₹{Math.round(Math.min(...daily)).toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              </div>
            );
          })()}

        {/* Transactions Tab */}
        {activeTab === 'transactions' && (
          <div className="card">
            <div className="products-header">
              <div className="products-title-section">
                <h3>💰 Transactions</h3>
                <p className="products-subtitle">Add and manage your expenses</p>
              </div>
              <div className="products-header-actions">
                <button 
                  onClick={() => setShowAddForm(!showAddForm)}
                  className="btn btn-success"
                >
                  ➕ Add Transaction
                </button>
                <button onClick={exportCsv} className="btn btn-secondary" title="Export CSV">⬇️ Export CSV</button>
                <button onClick={exportCategorySummaryCsv} className="btn btn-secondary" title="Export Category Summary">⬇️ Export Summary</button>
                <button onClick={printReport} className="btn btn-secondary" title="Print / Save PDF">🖨️ Print/PDF</button>
              </div>
              {/* Inline styles for enhanced transaction form */}
              <style>{`
                .error-field { border-color:#dc2626 !important; background:#1e293b !important; }
                .field-error { color:#fca5a5; font-size:11px; }
              `}</style>
              {/* Add Transaction Form (moved to top, under header) */}
              {showAddForm && (
                <div className="card form-card" style={{marginTop:'1rem'}}>
                  <h3 style={{display:'flex',alignItems:'center',gap:'8px'}}>⚡ Add New Transaction <small style={{fontWeight:400,fontSize:'12px',opacity:.7}}>All fields required</small></h3>
                  {Object.keys(txErrors).length>0 && (
                    <div style={{background:'#fee2e2',border:'1px solid #fca5a5',color:'#991b1b',padding:'8px 12px',borderRadius:'6px',marginBottom:'10px',fontSize:'13px'}}>
                      Please fix the highlighted fields.
                    </div>
                  )}
                  <form onSubmit={addTransaction} className="transaction-form" style={{display:'flex',flexDirection:'column',gap:'12px'}}>
                    <div className="form-grid" style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(180px,1fr))',gap:'14px'}}>
                      <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                        <label style={{fontSize:'12px',fontWeight:600}}>Amount (₹)</label>
                        <input
                          type="number"
                          placeholder="e.g. 1250"
                          value={newTransaction.amount}
                          onChange={(e) => setNewTransaction({...newTransaction, amount: e.target.value})}
                          step="0.01"
                          className={txErrors.amount? 'error-field':''}
                        />
                        {txErrors.amount && <span className="field-error">{txErrors.amount}</span>}
                      </div>
                      <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                        <label style={{fontSize:'12px',fontWeight:600}}>Description</label>
                        <input
                          type="text"
                          placeholder="Short description (e.g. Grocery order)"
                          value={newTransaction.description}
                          onChange={(e) => setNewTransaction({...newTransaction, description: e.target.value})}
                          className={txErrors.description? 'error-field':''}
                        />
                        {txErrors.description && <span className="field-error">{txErrors.description}</span>}
                      </div>
                      <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                        <label style={{fontSize:'12px',fontWeight:600}}>Category</label>
                        <select
                          value={newTransaction.category}
                          onChange={(e) => {
                            setNewTransaction({...newTransaction, category: e.target.value});
                            if (e.target.value !== 'Custom') setCustomCategory('');
                          }}
                          className={txErrors.category? 'error-field':''}
                        >
                          <option value="">Select Category</option>
                          <option value="Food">Food</option>
                          <option value="Shopping">Shopping</option>
                          <option value="Transport">Transport</option>
                          <option value="Entertainment">Entertainment</option>
                          <option value="Utilities">Utilities</option>
                          {allCategories().filter(c=>!['Food','Shopping','Transport','Entertainment','Utilities'].includes(c)).map(c=> (
                            <option key={c} value={c}>{c}</option>
                          ))}
                          <option value="Custom">Custom…</option>
                        </select>
                        {newTransaction.category === 'Custom' && (
                          <input
                            type="text"
                            placeholder="Enter custom category"
                            value={customCategory}
                            onChange={(e)=> setCustomCategory(e.target.value)}
                            style={{marginTop:'4px'}}
                            className={txErrors.category? 'error-field':''}
                          />
                        )}
                        {txErrors.category && <span className="field-error">{txErrors.category}</span>}
                      </div>
                      <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                        <label style={{fontSize:'12px',fontWeight:600}}>Date</label>
                        <input
                          type="date"
                          value={newTransaction.date}
                          onChange={(e) => setNewTransaction({...newTransaction, date: e.target.value})}
                          className={txErrors.date? 'error-field':''}
                        />
                        {txErrors.date && <span className="field-error">{txErrors.date}</span>}
                      </div>
                    </div>
                    <div style={{display:'flex',gap:'10px',flexWrap:'wrap'}}>
                      <button type="submit" className="btn btn-success">Save Transaction</button>
                      <button type="button" onClick={() => { setShowAddForm(false); setTxErrors({}); }} className="btn btn-secondary">Close</button>
                      <button type="button" onClick={() => { setNewTransaction({ amount:'', description:'', category:'Shopping', date:new Date().toISOString().split('T')[0] }); setCustomCategory(''); setTxErrors({}); }} className="btn btn-danger">Reset</button>
                    </div>
                  </form>
                </div>
              )}
            </div>

            {/* AI Budget Prediction */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading">
                <h3 className="card-title">🧠 AI Budget Prediction</h3>
              </div>
              <div className="settings-grid">
                <div>
                  <label>Monthly Budget (₹)</label>
                  <input type="number" min={0} step={1} value={overallBudget}
                    onChange={(e)=>{ setOverallBudget(e.target.value); persistOverallBudget(e.target.value); }}
                    placeholder="e.g., 30000" className="filter-field"/>
                </div>
              </div>
              <div className={`status-note ${budgetNoteTone}`} style={{marginTop:'0.5rem'}}>{budgetNote}</div>
            </div>

            {/* Category-wise Monthly Limits */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading">
                <h3 className="card-title">🗂️ Category Monthly Limits</h3>
              </div>
              <div className="list-stack">
                {allCategories().map(cat => {
                  const val = (categoryLimits||{})[cat] ?? '';
                  const m = monthToDateByCategory();
                  const spent = m[cat] || 0;
                  const lim = parseFloat(val);
                  const near = (val!=='' && !Number.isNaN(lim) && lim>0 && spent/lim >= 0.9 && spent/lim < 1);
                  const exceeded = (val!=='' && !Number.isNaN(lim) && lim>0 && spent/lim >= 1);
                  return (
                    <div key={cat} className="category-item" style={{display:'flex',alignItems:'center',gap:'1rem'}}>
                      <div style={{minWidth:160}}><strong>{cat}</strong></div>
                      <div style={{flex:1}}>
                        <div className="progress-bar"><div className="progress-fill" style={{width: `${Math.min(100, lim && lim>0 ? (spent/lim*100) : 0)}%`}}></div></div>
                        <small>MTD: ₹{Math.round(spent).toLocaleString()} {lim && !Number.isNaN(lim) ? ` / ₹${Math.round(lim).toLocaleString()}`:''}</small>
                      </div>
                      <input
                        type="number"
                        min={0}
                        step={1}
                        value={val}
                        onChange={(e)=>handleSetCategoryLimit(cat, e.target.value)}
                        placeholder="Limit (₹)"
                        aria-label={`Set monthly limit for ${cat}`}
                        style={{width:140}}
                      />
                      {near && <span className="chip chip-warning">Near limit</span>}
                      {exceeded && <span className="chip chip-danger">Exceeded</span>}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Smart Recommendations */}
            {smartRecs && smartRecs.length>0 && (
              <div className="card" style={{marginTop:'1rem'}}>
                <div className="card-heading"><h3 className="card-title">🧭 Smart Recommendations</h3></div>
                <ul className="subtle-list">
                  {smartRecs.map((r,i)=>(<li key={i} className="subtle-list-row">{r}</li>))}
                </ul>
              </div>
            )}

            {/* Personalized Shopping Suggestions */}
            {personalizedShoppingSuggestions && personalizedShoppingSuggestions.length>0 && (
              <div className="card" style={{marginTop:'1rem'}}>
                <div className="card-heading"><h3 className="card-title">🛍️ Personalized Shopping Suggestions</h3></div>
                <ul className="subtle-list">
                  {personalizedShoppingSuggestions.map((s,i)=>(<li key={i} className="subtle-list-row">{s}</li>))}
                </ul>
              </div>
            )}

            {/* Smart Alerts & Insights */}
            {(smartAlerts && smartAlerts.length>0) && (
              <div className="card" style={{marginTop:'1rem'}}>
                <div className="card-heading"><h3 className="card-title">🚨 Smart Alerts & Insights</h3></div>
                <ul className="subtle-list">
                  {smartAlerts.map((a,i)=> {
                    const tone = alertTone(a);
                    return (
                      <li key={i} className={`subtle-list-row alert-pill ${tone}`}>{a}</li>
                    );
                  })}
                </ul>
                {smartAlerts.length===0 && <div className="status-note status-note--muted">No alerts currently.</div>}
              </div>
            )}

            {/* Income Tracking */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading"><h3 className="card-title">💼 Income Tracking</h3></div>
              <form onSubmit={addIncomeEntry} style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(170px,1fr))',gap:'10px',marginTop:'8px'}}>
                <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                  <label style={{fontSize:'12px',fontWeight:600}}>Income amount (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    placeholder="Enter salary, bonus, etc."
                    value={newIncome.amount}
                    onChange={(e)=>setNewIncome({...newIncome, amount:e.target.value})}
                  />
                </div>
                <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                  <label style={{fontSize:'12px',fontWeight:600}}>Income source</label>
                  <select
                    value={newIncome.source}
                    onChange={(e)=>setNewIncome({...newIncome, source:e.target.value})}
                  >
                    <option value="Salary">Salary</option>
                    <option value="Freelance">Freelance</option>
                    <option value="Cash">Cash</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div style={{display:'flex',flexDirection:'column',gap:'6px'}}>
                  <label style={{fontSize:'12px',fontWeight:600}}>Date received</label>
                  <input
                    type="date"
                    value={newIncome.date}
                    onChange={(e)=>setNewIncome({...newIncome, date:e.target.value})}
                    placeholder="Pick the income date"
                  />
                </div>
                <div style={{display:'flex',alignItems:'flex-end'}}>
                  <button className="btn btn-success" type="submit" style={{width:'100%'}}>➕ Add Income</button>
                </div>
              </form>
              <div style={{marginTop:'10px',display:'flex',flexWrap:'wrap',gap:'12px'}}>
                <div className="chip">Entries: {incomeEntries.length}</div>
                <div className="chip">Total: ₹{incomeEntries.reduce((s,i)=>s+Number(i.amount||0),0).toLocaleString()}</div>
                <div className="chip">Net (Income - Spend): ₹{(incomeEntries.reduce((s,i)=>s+Number(i.amount||0),0) - transactions.reduce((s,t)=>s+Number(t.amount||0),0)).toLocaleString()}</div>
              </div>
            </div>

            {/* Balance Settings & Prediction */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading"><h3 className="card-title">🏦 Balance Prediction</h3></div>
              <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(180px,1fr))',gap:'12px',marginTop:'8px'}}>
                <div>
                  <label style={{fontSize:'12px',fontWeight:600}}>Starting Balance (₹)</label>
                  <input type="number" value={startingBalance} onChange={(e)=>{ setStartingBalance(e.target.value); persistBalanceSettings(e.target.value, undefined); }} placeholder="e.g. 50000" />
                </div>
                <div>
                  <label style={{fontSize:'12px',fontWeight:600}}>Alert Threshold (₹)</label>
                  <input type="number" value={balanceThreshold} onChange={(e)=>{ setBalanceThreshold(e.target.value); persistBalanceSettings(undefined, e.target.value); }} placeholder="e.g. 10000" />
                </div>
                <div style={{display:'flex',flexDirection:'column',justifyContent:'flex-end'}}>
                  <div style={{fontSize:'12px',opacity:.7}}>Projected end-of-month balance updates automatically.</div>
                </div>
              </div>
            </div>

            {/* Gamification */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading"><h3 className="card-title">🏆 Gamification & Challenges</h3></div>
              <div style={{display:'flex',gap:'10px',flexWrap:'wrap',marginTop:'8px'}}>
                <div className="chip chip-indigo">Coins: {coins}</div>
                <div className="chip">Daily Check-In: {lastCheckIn ? (lastCheckIn===new Date().toISOString().slice(0,10)?'✅ Today':'❌ Missed') : '—'}</div>
                <div className="chip chip-green">Streak: {checkInStreak||0} day{(checkInStreak||0)===1?'':'s'}</div>
              </div>
              <div style={{marginTop:'10px',display:'flex',flexDirection:'column',gap:'6px'}}>
                <button onClick={()=>toggleChallenge('no_food_delivery_day')} className="btn btn-secondary" style={{justifyContent:'flex-start'}}>
                  {activeChallenges.includes('no_food_delivery_day')?'🛑 End':'▶️ Start'} No Food Delivery Day
                </button>
                <button onClick={()=>toggleChallenge('zero_spending_weekend')} className="btn btn-secondary" style={{justifyContent:'flex-start'}}>
                  {activeChallenges.includes('zero_spending_weekend')?'🛑 End':'▶️ Start'} Zero Spending Weekend
                </button>
              </div>
              <div style={{marginTop:'8px'}}>
                {activeChallenges.length===0 && <div className="status-note">No active challenges. Start one to earn bonus coins!</div>}
                {activeChallenges.map(c => {
                  const st = challengeStatus[c] || {}; const failed = st.failed; const succeeded = st.succeeded;
                  return (
                    <div key={c} style={{fontSize:'12px',marginTop:'4px'}}>
                      {c==='no_food_delivery_day' && 'No Food Delivery Day:'}
                      {c==='zero_spending_weekend' && 'Zero Spending Weekend:'} {' '}
                      {failed? '❌ Failed' : succeeded? '🏅 Completed' : '⏳ In progress'}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Smart Visual Dashboard */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading"><h3 className="card-title">📊 Smart Visual Dashboard</h3></div>
              {(() => {
                // Data prep
                const byMonth = computeMonthlyTotals(transactions);
                const months = Object.keys(byMonth).sort();
                const values = months.map(m=>byMonth[m]);
                const maxV = Math.max(1, ...values);
                const bins = computeWeeklyBins(transactions);
                const catTotals = transactions.reduce((acc,t)=>{ const c=t.category||'Uncategorized'; acc[c]=(acc[c]||0)+Number(t.amount||0); return acc; },{});
                const sumCats = Object.values(catTotals).reduce((s,v)=>s+v,0) || 1;
                const colors = ['#6366f1','#22c55e','#ef4444','#f59e0b','#06b6d4','#a855f7','#84cc16','#e11d48','#0ea5e9'];
                const catEntries = Object.entries(catTotals).sort((a,b)=>b[1]-a[1]).slice(0,8);

                // Quick insights
                let insightA = null; let insightB = null;
                if (months.length>=2){
                  const last = values[values.length-1]; const prev = values[values.length-2];
                  if (prev>0){ const diff = ((last-prev)/prev)*100; insightA = `MoM: ${diff>=0?'+':''}${diff.toFixed(1)}%`; }
                }
                if (bins.length){ const idx = bins.indexOf(Math.min(...bins)); insightB = `Lowest week: W${idx+1}`; }

                // KPI row
                const ytd = values.reduce((s,v)=>s+v,0);
                const avg = months.length? ytd/months.length : 0;
                const best = values.length? Math.max(...values):0;
                const worst = values.length? Math.min(...values):0;

                // Helpers for donut arcs
                const TAU = Math.PI * 2;
                const cx = 90, cy = 90, r = 70, rIn = 44;
                const polar = (ang, rad)=>[cx + Math.cos(ang)*rad, cy + Math.sin(ang)*rad];
                const arcPath = (a0,a1)=>{
                  const [x0,y0] = polar(a0, r), [x1,y1] = polar(a1, r);
                  const [xi,yi] = polar(a1, rIn), [xo,yo] = polar(a0, rIn);
                  const large = (a1-a0) > Math.PI ? 1 : 0;
                  return `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1} L ${xi} ${yi} A ${rIn} ${rIn} 0 ${large} 0 ${xo} ${yo} Z`;
                };

                // Daily line (last 30 days) + simple forecast
                const dayMs = 24*60*60*1000;
                const today = new Date();
                const start30 = new Date(today.getFullYear(), today.getMonth(), today.getDate()-29);
                const toKey = (d)=> d.toISOString().slice(0,10);
                const dailyMap = {};
                transactions.forEach(t=>{ const k=(t.date||'').slice(0,10); if(!k) return; dailyMap[k]=(dailyMap[k]||0)+Number(t.amount||0); });
                const days = Array.from({length:30}, (_,i)=> new Date(start30.getTime()+i*dayMs));
                const daily = days.map(d=> dailyMap[toKey(d)]||0);
                const maxDaily = Math.max(1, ...daily);
                const last7Avg = daily.slice(-7).reduce((s,v)=>s+v,0)/Math.max(1,daily.slice(-7).length);
                const forecast = Array.from({length:7},()=> last7Avg);
                const W = 600, H = 180, pad = 10, plotH = H - pad*2;
                const xFor = (i, n)=> pad + (i/(n-1))*(W-pad*2);
                const yFor = (v, max)=> H - pad - (v/max)*(plotH*0.85);
                const linePath = (arr)=> arr.map((v,i)=> `${i===0?'M':'L'} ${xFor(i,arr.length)} ${yFor(v,maxDaily)}`).join(' ');
                const areaPath = (arr)=> `M ${xFor(0,arr.length)} ${H-pad} ` + arr.map((v,i)=>`L ${xFor(i,arr.length)} ${yFor(v,maxDaily)}`).join(' ') + ` L ${xFor(arr.length-1,arr.length)} ${H-pad} Z`;
                const startStr = start30.toLocaleDateString(undefined,{month:'short',day:'2-digit'});
                const endStr = today.toLocaleDateString(undefined,{month:'short',day:'2-digit'});

                // Layout
                return (
                  <div className="transactions-shell">
                    {/* 1. Monthly Expense Summary (Centerpiece) */}
                    {(()=>{
                      // Current month income and spend
                      const ym = new Date().toISOString().slice(0,7);
                      const spent = transactions.filter(t => (t.date||'').startsWith(ym)).reduce((s,t)=> s+Number(t.amount||0), 0);
                      const incomeM = (incomeEntries||[]).filter(i => (i.date||'').startsWith(ym)).reduce((s,i)=> s+Number(i.amount||0), 0);
                      const remain = incomeM - spent;
                      return (
                        <div className="overview-shell">
                          <div className="tx-hero-heading">
                            <div className="glass-title">Monthly Expense Summary</div>
                            <div className="tx-hero-figure"><span className="neon-indigo">₹{Math.round(spent).toLocaleString()}</span> spent</div>
                          </div>
                          <div className="overview-grid">
                            <div className="overview-kpi stat-card elevated-card overview-mini">
                              <div className="mini-chip mini-chip-indigo">Total Income</div>
                              <div className="mini-chip mini-chip-emerald">₹{Math.round(incomeM).toLocaleString()}</div>
                              <div className="kpi-bar"><span style={{width:'86%'}}></span></div>
                            </div>
                            <div className="overview-kpi stat-card elevated-card overview-mini">
                              <div className="mini-chip mini-chip-indigo">Total Spent</div>
                              <div className="mini-chip mini-chip-emerald">₹{Math.round(spent).toLocaleString()}</div>
                              <div className="kpi-bar kpi-bar-warm"><span style={{width:'78%'}}></span></div>
                            </div>
                            <div className="overview-kpi stat-card elevated-card overview-mini">
                              <div className="mini-chip mini-chip-indigo">Remaining</div>
                              <div className={remain<0? 'stat-value neon-pink' : 'mini-chip mini-chip-emerald'}>₹{Math.round(remain).toLocaleString()}</div>
                              <div className="mini-chip mini-chip-amber">{remain<0?'Over budget':'On track'}</div>
                            </div>
                            <div className="stat-card elevated-card overview-mini">
                    <div className="mini-chip mini-chip-indigo">YTD Spend</div>
                    <div className="mini-chip mini-chip-emerald">₹{Math.round(ytd).toLocaleString()}</div>
                    <div className="mini-chip mini-chip-amber">Cumulative across all months</div>
                  </div>
                            <div className="stat-card elevated-card overview-mini">
                    <div className="mini-chip mini-chip-indigo">Avg / Month</div>
                    <div className="mini-chip mini-chip-emerald">₹{Math.round(avg).toLocaleString()}</div>
                    <div className="mini-chip mini-chip-amber">Smoothed over {months.length || 1} months</div>
                  </div>
                          </div>
                        </div>
                      );
                    })()}

                    {/* 2. Expense Category Pie (Donut) */}
                    <div className="glass-card tx-panel">
                      <div className="panel-heading">
                        <div>
                          <div className="glass-title">Expense Categories</div>
                          <p className="muted-copy" style={{marginTop:'4px'}}>Where your spend concentrates</p>
                        </div>
                        <span className="soft-chip">₹{Math.round(sumCats).toLocaleString()} total</span>
                      </div>
                      <div className="panel-body split">
                        <div>
                          <svg width="220" height="220" viewBox="0 0 180 180" aria-label="Category distribution">
                            {(()=>{
                              let start = -Math.PI/2; // start at top
                              return catEntries.map(([c,v],i)=>{
                                const frac = (v/sumCats);
                                const end = start + frac*TAU;
                                const d = arcPath(start,end);
                                const seg = <path key={c} d={d} fill={colors[i%colors.length]} opacity="0.95"/>;
                                start = end; return seg;
                              });
                            })()}
                            <circle cx={cx} cy={cy} r={rIn-2} fill="transparent"/>
                            <text x={cx} y={cy-2} textAnchor="middle" fontSize="12" opacity="0.8">Total</text>
                            <text x={cx} y={cy+14} textAnchor="middle" fontSize="14" fontWeight="600">₹{Math.round(sumCats).toLocaleString()}</text>
                          </svg>
                        </div>
                        <div className="category-list">
                          {catEntries.map(([c,v],i)=> (
                            <div key={c} className="stat-card elevated-card category-chip">
                              <span className="dot" style={{background:colors[i%colors.length]}}></span>
                              <div className="category-meta">
                                <strong>{c}</strong>
                                <small>{Math.round((v/sumCats)*100)}% of spend</small>
                              </div>
                              <span className="soft-chip">₹{Math.round(v).toLocaleString()}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>

                    {/* 3. Daily Spending Line (with glow + gradient fill) */}
                    <div className="glass-card tx-panel">
                        <div className="panel-heading">
                          <div>
                            <div className="glass-title">Daily Spending (30 days) + Forecast</div>
                            <p className="muted-copy" style={{marginTop:'4px'}}>{startStr} → {endStr}</p>
                          </div>
                          <div className="chip-row">
                            <span className="chip soft-chip" title="Actual spending"><span style={{display:'inline-block',width:'10px',height:'10px',borderRadius:'50%',background:'#6366f1',marginRight:'6px'}}></span>Actual</span>
                            <span className="chip soft-chip" title="7-day forecast"><span style={{display:'inline-block',width:'12px',height:'2px',background:'#22c55e',marginRight:'6px'}}></span>Forecast</span>
                          </div>
                        </div>
                      <svg width="100%" height="200" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
                        {/* X grid ticks every 5 days */}
                        {Array.from({length:6}).map((_,k)=>{
                          const i = Math.min(29, k*5);
                          const x = xFor(i, daily.length);
                          return (
                            <g key={k}>
                              <line x1={x} x2={x} y1={pad} y2={H-pad} stroke="currentColor" opacity="0.08" />
                              <text x={x} y={H-2} textAnchor="middle" fontSize="10" opacity="0.6">{String(days[i].getDate()).padStart(2,'0')}</text>
                            </g>
                          );
                        })}
                        {/* Today marker */}
                        <line x1={xFor(daily.length-1, daily.length)} x2={xFor(daily.length-1, daily.length)} y1={pad} y2={H-pad} stroke="currentColor" opacity="0.15" />
                        <text x={xFor(daily.length-1, daily.length)+4} y={pad+10} fontSize="10" opacity="0.6">Today</text>
                        <defs>
                          <linearGradient id="fillGrad" x1="0" x2="0" y1="0" y2="1">
                            <stop offset="0%" stopColor="#6366f1" stopOpacity="0.35"/>
                            <stop offset="100%" stopColor="#6366f1" stopOpacity="0"/>
                          </linearGradient>
                        </defs>
                        {/* Area under curve */}
                        <path d={areaPath(daily)} fill="url(#fillGrad)" opacity="0.9" />
                        {/* Glow underlay */}
                        <path d={linePath(daily)} stroke="#818cf8" strokeWidth="6" opacity="0.25" fill="none" className="glow-line" />
                        {/* Main line */}
                        <path d={linePath(daily)} stroke="#6366f1" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
                        {/* Hover points with tooltips */}
                        {daily.map((v,i)=> (
                          <circle key={i} cx={xFor(i,daily.length)} cy={yFor(v,maxDaily)} r={3} fill="#6366f1" opacity="0.0">
                            <title>{days[i].toLocaleDateString()}: ₹{Math.round(v).toLocaleString()}</title>
                          </circle>
                        ))}
                        {/* Forecast dashed */}
                        {forecast.length>0 && (
                          <polyline
                            points={forecast.map((v,i)=> `${xFor(daily.length-1+i, daily.length+forecast.length)} ${yFor(v,maxDaily)}`).join(' ')}
                            stroke="#22c55e" strokeWidth="2" fill="none" strokeDasharray="6 6" strokeLinecap="round"/>
                        )}
                        {/* Forecast points for tooltips */}
                        {forecast.map((v,i)=> (
                          <circle key={i} cx={xFor(daily.length-1+i, daily.length+forecast.length)} cy={yFor(v,maxDaily)} r={3} fill="#22c55e" opacity="0.0">
                            <title>Forecast D+{i+1}: ₹{Math.round(v).toLocaleString()}</title>
                          </circle>
                        ))}
                      </svg>
                    </div>

                    {/* 4. Cashflow Bars (Income vs Expense vs Savings) */}
                    {(()=>{
                      const monthKeys = Array.from(new Set([...
                        Object.keys(byMonth).sort(),
                        ...((incomeEntries||[]).map(i=> (i.date||'').slice(0,7)).filter(Boolean))
                      ])).sort().slice(-6);
                      const incomeByM = monthKeys.reduce((acc,k)=>{acc[k]=0; return acc;},{});
                      const expenseByM = monthKeys.reduce((acc,k)=>{acc[k]=0; return acc;},{});
                      (incomeEntries||[]).forEach(i=>{const k=(i.date||'').slice(0,7); if(incomeByM[k]!==undefined) incomeByM[k]+=Number(i.amount||0)});
                      transactions.forEach(t=>{const k=(t.date||'').slice(0,7); if(expenseByM[k]!==undefined) expenseByM[k]+=Number(t.amount||0)});
                      const maxCF = Math.max(1, ...monthKeys.map(k=> Math.max(incomeByM[k],expenseByM[k])));
                      return (
                        <div className="glass-card" style={{padding:'14px'}}>
                          <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:'8px'}}>
                            <div>
                              <div className="glass-title">Cashflow (6 months)</div>
                              <div style={{fontSize:'12px',opacity:.7,marginTop:'2px'}}>Monthly Income vs Expense vs Savings (₹)</div>
                            </div>
                            <div style={{display:'flex',gap:'8px',flexWrap:'wrap'}}>
                              <span className="chip soft-chip"><span style={{display:'inline-block',width:'10px',height:'10px',borderRadius:'3px',background:'#22c55e',marginRight:'6px'}}></span>Income</span>
                              <span className="chip soft-chip"><span style={{display:'inline-block',width:'10px',height:'10px',borderRadius:'3px',background:'#ef4444',marginRight:'6px'}}></span>Expense</span>
                              <span className="chip soft-chip"><span style={{display:'inline-block',width:'10px',height:'10px',borderRadius:'3px',background:'#06b6d4',marginRight:'6px'}}></span>Savings</span>
                            </div>
                          </div>
                          <svg width="100%" height="220" viewBox={`0 0 ${W} 220`} preserveAspectRatio="none">
                            {/* horizontal gridlines */}
                            {[0.25,0.5,0.75].map((g,i)=>(
                              <line key={i} x1={0} x2={W} y1={200-(g*160)} y2={200-(g*160)} stroke="currentColor" opacity="0.08" />
                            ))}
                            {monthKeys.map((m,i)=>{
                              const groupGap = 12, barGap = 6, barW = 14;
                              const groupW = barW*3 + barGap*2;
                              const totalGap = (W - (monthKeys.length*groupW + (monthKeys.length+1)*groupGap));
                              const x0 = groupGap + i*(groupW+groupGap) + Math.max(0,totalGap/2);
                              const incH = (incomeByM[m]/maxCF)*160; const expH = (expenseByM[m]/maxCF)*160; const sav = Math.max(0, incomeByM[m]-expenseByM[m]); const savH = (sav/maxCF)*160;
                              const baseY = 200;
                              return (
                                <g key={m} className="thin">
                                  <rect x={x0} y={baseY-incH} width={barW} height={incH} rx="6" fill="#22c55e"><title>{m}: Income ₹{Math.round(incomeByM[m]).toLocaleString()}</title></rect>
                                  <rect x={x0+barW+barGap} y={baseY-expH} width={barW} height={expH} rx="6" fill="#ef4444"><title>{m}: Expense ₹{Math.round(expenseByM[m]).toLocaleString()}</title></rect>
                                  <rect x={x0+(barW+barGap)*2} y={baseY-savH} width={barW} height={savH} rx="6" fill="#06b6d4"><title>{m}: Savings ₹{Math.round(sav).toLocaleString()}</title></rect>
                                  <text x={x0+groupW/2} y={212} textAnchor="middle" fontSize="10" opacity="0.7">{m.slice(5)}</text>
                                </g>
                              );
                            })}
                          </svg>
                        </div>
                      );
                    })()}

                    {/* 5. Smart Insights Panel */}
                    {(()=>{
                      const insights = [];
                      // Example: overspent on top category this week
                      const now = new Date();
                      const weekAgo = new Date(now.getTime() - 7*24*60*60*1000);
                      const wCat = {};
                      transactions.filter(t=> new Date(t.date) >= weekAgo).forEach(t=>{ const c=t.category||'Other'; wCat[c]=(wCat[c]||0)+Number(t.amount||0); });
                      const topW = Object.entries(wCat).sort((a,b)=>b[1]-a[1])[0];
                      if (topW) insights.push(`📈 You spent the most on ${topW[0]} this week: ₹${Math.round(topW[1]).toLocaleString()}.`);
                      // Cheapest month in current year
                      const year = String(now.getFullYear());
                      const yMonths = months.filter(m=> m.startsWith(year));
                      if (yMonths.length){
                        const cheapestKey = yMonths.sort((a,b)=> byMonth[a]-byMonth[b])[0];
                        insights.push(`💡 Your cheapest month in ${year} was ${cheapestKey.slice(5)}.`);
                      }
                      // Budget crossing prediction
                      if (overallBudget && !Number.isNaN(parseFloat(overallBudget))){
                        const ym = now.toISOString().slice(0,7);
                        const mSpent = transactions.filter(t => (t.date||'').startsWith(ym)).reduce((s,t)=>s+Number(t.amount||0),0);
                        const day = now.getDate();
                        const avgDay = mSpent/Math.max(1,day);
                        const remaining = Math.max(0, parseFloat(overallBudget)-mSpent);
                        if (avgDay>0){
                          const daysToCross = Math.ceil(remaining/avgDay);
                          const crossDate = new Date(now.getTime() + daysToCross*24*60*60*1000);
                          insights.push(`⚠️ You may cross your budget by ${crossDate.toLocaleDateString()}.`);
                        }
                      }
                      return (
                        <div className="glass-card" style={{padding:'12px'}}>
                          <div className="glass-title" style={{marginBottom:'6px'}}>Smart Insights</div>
                          <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(240px,1fr))',gap:'10px'}}>
                            {insights.length? insights.map((txt,i)=> (
                              <div key={i} className="stat-card elevated-card" style={{padding:'10px 12px'}}>{txt}</div>
                            )) : (
                              <div className="stat-card elevated-card" style={{padding:'10px 12px'}}>No insights yet. Add more transactions to see patterns.</div>
                            )}
                          </div>
                        </div>
                      );
                    })()}

                    {/* 6. Category-wise Budget Status */}
                    {(()=>{
                      const cats = Object.entries(catTotals).sort((a,b)=> b[1]-a[1]).slice(0,6);
                      const emoji = (c)=> c.toLowerCase().includes('food') ? '🍔' : c.toLowerCase().includes('bill') ? '🧾' : c.toLowerCase().includes('travel') ? '✈️' : c.toLowerCase().includes('shop') ? '🛍️' : '🗂️';
                      return (
                        <div className="glass-card" style={{padding:'14px'}}>
                          <div className="glass-title" style={{marginBottom:'8px'}}>Category Budget Status</div>
                          <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(240px,1fr))',gap:'12px'}}>
                            {cats.map(([c,v])=>{
                              const lim = parseFloat((categoryLimits||{})[c]);
                              const pct = lim && !Number.isNaN(lim) && lim>0 ? Math.min(100, (v/lim)*100) : null;
                              return (
                                <div key={c} className="stat-card elevated-card" style={{padding:'10px 12px'}}>
                                  <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:'6px'}}>
                                    <span style={{display:'inline-flex',alignItems:'center',gap:'8px',fontWeight:600}}>{emoji(c)} {c}</span>
                                    <span className="soft-chip">₹{Math.round(v).toLocaleString()}</span>
                                  </div>
                                  {pct!==null ? (
                                    <div>
                                      <div style={{height:'8px',borderRadius:'999px',background:'rgba(0,0,0,0.08)',overflow:'hidden'}}>
                                        <div style={{height:'100%',width:pct+'%',background:pct>=100?'#ef4444':pct>=80?'#f59e0b':'#22c55e',transition:'width .4s'}}></div>
                                      </div>
                                      <div style={{display:'flex',justifyContent:'space-between',fontSize:'11px',opacity:.7,marginTop:'4px'}}>
                                        <span>{pct.toFixed(0)}% of ₹{Math.round(lim).toLocaleString()}</span>
                                        <span>Left: ₹{Math.max(0, Math.round(lim - v)).toLocaleString()}</span>
                                      </div>
                                    </div>
                                  ) : (
                                    <div style={{fontSize:'12px',opacity:.7}}>No limit set</div>
                                  )}
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      );
                    })()}
                  </div>
                );
              })()}
            </div>

            {/* AI Chat */}
            <div className="card" style={{marginTop:'1rem'}}>
              <div className="card-heading"><h3 className="card-title">💬 Ask About Your Spending</h3></div>
              <div className="filter-grid">
                <input type="text" value={chatQuestion} onChange={(e)=>setChatQuestion(e.target.value)} placeholder="Try: How much did I spend on food last week?" className="filter-field"/>
                <button className="btn btn-primary" onClick={handleAsk}>Ask</button>
              </div>
              {chatAnswer && <div className="status-note" style={{marginTop:'0.5rem'}}>{chatAnswer}</div>}
            </div>

            {/* Global styles moved earlier; keeping chart helpers here */}
            <style>{`
              .glow-line{filter: drop-shadow(0px 2px 8px rgba(99,102,241,.45));}
              .thin{shape-rendering:geometricPrecision}
            `}</style>

            <div className="card" style={{marginTop:'1.5rem'}}>
              <div className="card-heading"><h3 className="card-title">📃 Recent Transactions</h3></div>
              {transactions.length === 0 ? (
                <div className="empty-state">
                  <p>No transactions yet. Click "Add Transaction" to create one.</p>
                </div>
              ) : (
                <div className="transaction-cards-grid" style={{display:'grid',gridTemplateColumns:'repeat(auto-fill,minmax(260px,1fr))',gap:'14px',marginTop:'0.75rem'}}>
                  {transactions.slice(0,24).map((t) => {
                    const dObj = new Date(t.date);
                    const day = dObj.toLocaleDateString();
                    return (
                      <div key={t.id} className="stat-card elevated-card" style={{padding:'12px 14px',display:'flex',flexDirection:'column',gap:'6px'}}>
                        <div style={{display:'flex',justifyContent:'space-between',alignItems:'flex-start',gap:'8px'}}>
                          <div style={{fontWeight:600,fontSize:'14px',lineHeight:'1.3'}}>{t.description}</div>
                          <span className="amount-positive" style={{fontWeight:600}}>₹{Math.round(Number(t.amount||0)).toLocaleString()}</span>
                        </div>
                        <div style={{display:'flex',justifyContent:'space-between',alignItems:'center'}}>
                          <span className="chip soft-chip" style={{fontSize:'11px'}}>{t.category || 'Uncategorized'}</span>
                          <span style={{fontSize:'11px',opacity:.7}}>{day}</span>
                        </div>
                        <div style={{display:'flex',justifyContent:'flex-end'}}>
                          <button
                            onClick={() => deleteTransaction(t.id)}
                            className="btn btn-danger btn-sm"
                            style={{fontSize:'11px',padding:'4px 8px'}}
                            title="Delete transaction"
                          >🗑️ Remove</button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Complete Report Section */}
            <div className="card" style={{marginTop:'2rem'}}>
              <div className="card-heading" style={{display:'flex',justifyContent:'space-between',alignItems:'center'}}>
                <h3 className="card-title" style={{margin:0}}>📑 Complete Report & Analytics</h3>
                <div style={{display:'flex',gap:'8px',flexWrap:'wrap'}}>
                  <button onClick={printReport} className="btn btn-secondary" title="Open detailed PDF">🖨️ PDF Report</button>
                  <button onClick={exportCsv} className="btn btn-secondary" title="Export raw transactions CSV">⬇️ All CSV</button>
                  <button onClick={exportCategorySummaryCsv} className="btn btn-secondary" title="Export category summary CSV">⬇️ Categories CSV</button>
                </div>
              </div>
              {(() => {
                const { spent, projected, totalDays, day } = computeCurrentMonthProjection();
                const weekly = computeWeeklyBins(transactions);
                const monthCats = monthToDateByCategory();
                const topCat = Object.entries(monthCats).sort((a,b)=>b[1]-a[1])[0];
                const nearLimit = Object.entries(categoryLimits||{}).filter(([c,lim])=> lim && monthCats[c] && monthCats[c] >= 0.8*lim);
                const overspend = overallBudget && !Number.isNaN(parseFloat(overallBudget)) && projected > parseFloat(overallBudget);
                const sparkMax = Math.max(...weekly, 1);
                return (
                  <div style={{marginTop:'1rem'}}>
                    <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(180px,1fr))',gap:'14px'}}>
                      <div className="stat-card elevated-card">
                        <div className="stat-value">₹{Math.round(spent).toLocaleString()}</div>
                        <div className="stat-label">Month-to-Date</div>
                      </div>
                      <div className="stat-card elevated-card">
                        <div className="stat-value">₹{Math.round(projected).toLocaleString()}</div>
                        <div className="stat-label">Projected ({day}/{totalDays})</div>
                      </div>
                      <div className="stat-card elevated-card">
                        <div className="stat-value">{overallBudget? `₹${Math.round(parseFloat(overallBudget)).toLocaleString()}` : '—'}</div>
                        <div className="stat-label">Budget</div>
                      </div>
                      <div className="stat-card elevated-card">
                        <div className="stat-value" style={{color:overspend?'#dc2626':'#10b981'}}>{overspend? '⚠️ Risk' : '✅ Stable'}</div>
                        <div className="stat-label">Budget Health</div>
                      </div>
                      <div className="stat-card elevated-card">
                        <div className="stat-value">{nearLimit.length}</div>
                        <div className="stat-label">Near Limits</div>
                      </div>
                      <div className="stat-card elevated-card">
                        <div className="stat-value">{topCat? `₹${Math.round(topCat[1]).toLocaleString()}` : '—'}</div>
                        <div className="stat-label">Top Category {topCat? `(${topCat[0]})` : ''}</div>
                      </div>
                    </div>
                    {/* Weekly Sparkline */}
                    <div style={{marginTop:'1rem'}}>
                      <div className="stat-card elevated-card" style={{padding:'10px'}}>
                        <h4 style={{margin:'0 0 6px',fontSize:'14px'}}>Weekly Trend (Last 4 Weeks)</h4>
                        <svg width="100%" height="60" viewBox="0 0 240 60" preserveAspectRatio="none" style={{borderRadius:'6px'}}>
                        {weekly.map((v,i)=>{
                          const x = (i/(weekly.length-1))*240;
                          const y = 60 - (v/sparkMax)*50 - 5;
                          return <circle key={i} cx={x} cy={y} r={4} fill="#10b981" />;
                        })}
                        <polyline
                          points={weekly.map((v,i)=>{
                            const x = (i/(weekly.length-1))*240;
                            const y = 60 - (v/sparkMax)*50 - 5; return `${x},${y}`;}).join(' ')}
                          fill="none" stroke="#10b981" strokeWidth="2" strokeLinejoin="round"/>
                        </svg>
                        <div style={{display:'flex',gap:'8px',marginTop:'6px',flexWrap:'wrap'}}>
                          {weekly.map((v,i)=>(<span key={i} className="chip soft-chip">W{i+1}: ₹{Math.round(v).toLocaleString()}</span>))}
                        </div>
                      </div>
                    </div>
                    {/* Category Utilization */}
                    <div style={{marginTop:'1rem'}}>
                      <h4 style={{margin:'0 0 6px',fontSize:'14px'}}>Category Utilization (MTD)</h4>
                      <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill,minmax(180px,1fr))',gap:'10px'}}>
                        {Object.entries(monthCats).sort((a,b)=>b[1]-a[1]).map(([c,v])=>{
                          const lim = parseFloat((categoryLimits||{})[c]);
                          const pct = lim && !Number.isNaN(lim) && lim>0 ? Math.min(100, (v/lim)*100) : null;
                          return (
                            <div key={c} className="stat-card elevated-card" style={{padding:'8px 10px'}}>
                              <div style={{display:'flex',justifyContent:'space-between',fontSize:'13px',fontWeight:600}}>
                                <span>{c}</span>
                                <span>₹{Math.round(v).toLocaleString()}</span>
                              </div>
                              {pct!==null && (
                                <div style={{marginTop:'6px'}}>
                                  <div style={{height:'6px',borderRadius:'4px',background:'rgba(0,0,0,0.08)',overflow:'hidden'}}>
                                    <div style={{height:'100%',width:pct+'%',background:pct>=100?'#ef4444':pct>=80?'#f59e0b':'#10b981',transition:'width .4s'}}></div>
                                  </div>
                                  <small style={{fontSize:'10px',opacity:.7}}>{pct.toFixed(0)}% of ₹{Math.round(lim).toLocaleString()} limit</small>
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                );
              })()}
            </div>

            {/* Simplified Professional Chatbot (Top-Right) */}
            <style>{`
              @keyframes fadeInChat {0%{opacity:0;transform:translateY(-6px);}100%{opacity:1;transform:translateY(0);}}
            `}</style>
            <button
              aria-label={chatOpen ? 'Close assistant' : 'Open spending assistant'}
              onClick={() => setChatOpen(v=>!v)}
              style={{
                position:'fixed', top:'24px', right:'24px', width:'54px', height:'54px',
                borderRadius:'50%', border:'1px solid #1e293b', cursor:'pointer',
                background:'#1f2937', color:'#f8fafc',
                boxShadow:'0 4px 14px rgba(0,0,0,0.45)', zIndex:1100,
                display:'flex', alignItems:'center', justifyContent:'center',
                transition:'background .25s, transform .25s'
              }}
              onMouseEnter={(e)=>{ e.currentTarget.style.background='#374151'; e.currentTarget.style.transform='translateY(-2px)'; }}
              onMouseLeave={(e)=>{ e.currentTarget.style.background='#1f2937'; e.currentTarget.style.transform='translateY(0)'; }}
              title="Spending Assistant"
            >
              {chatOpen ? '✖' : (
                <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M4 12c0-4.418 3.8-8 8.5-8S21 7.582 21 12s-3.8 8-8.5 8c-.8 0-1.58-.1-2.33-.29L5 20l1.02-3.06C4.62 15.54 4 13.84 4 12z" />
                  <circle cx="10" cy="12" r="1" />
                  <circle cx="13" cy="12" r="1" />
                  <circle cx="16" cy="12" r="1" />
                </svg>
              )}
            </button>

            {chatOpen && (
              <div
                role="dialog"
                aria-label="Spending Assistant"
                style={{
                  position:'fixed', top:'88px', right:'24px', width:'520px', maxWidth:'95vw',
                  background: chatTheme==='dark' ? '#111827' : '#ffffff',
                  color: chatTheme==='dark' ? '#e5e7eb' : '#111827',
                  borderRadius:'12px',
                  boxShadow:'0 12px 32px rgba(0,0,0,0.55)', overflow:'hidden', zIndex:1100,
                  border: chatTheme==='dark' ? '1px solid #1e293b' : '1px solid #d1d5db',
                  animation:'fadeInChat .35s ease'
                }}
              >
                <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',padding:'10px 14px',background: chatTheme==='dark' ? '#1f2937' : '#f8fafc',borderBottom: chatTheme==='dark' ? '1px solid #1e293b' : '1px solid #e5e7eb'}}>
                  <div style={{display:'flex',alignItems:'center',gap:'8px'}}>
                    <span style={{display:'inline-flex',alignItems:'center',justifyContent:'center',width:'30px',height:'30px',borderRadius:'8px',background: chatTheme==='dark' ? '#374151' : '#e5e7eb',color: chatTheme==='dark' ? '#fff' : '#111827',fontSize:'16px'}}>🤖</span>
                    <strong style={{fontSize:'15px',fontWeight:600}}>Assistant</strong>
                  </div>
                  <div style={{display:'flex',alignItems:'center',gap:'8px'}}>
                    <button
                      onClick={()=> setChatTheme(t=> t==='dark' ? 'light' : 'dark')}
                      aria-label="Toggle dark/light mode"
                      title="Toggle dark/light mode"
                      style={{
                        background: chatTheme==='dark' ? '#1f2937' : '#ffffff',
                        border: chatTheme==='dark' ? '1px solid #374151' : '1px solid #d1d5db',
                        color: chatTheme==='dark' ? '#e5e7eb' : '#111827',
                        cursor:'pointer',
                        fontSize:'14px',
                        borderRadius:'6px',
                        padding:'4px 8px'
                      }}
                      onMouseEnter={(e)=>{ e.currentTarget.style.background = chatTheme==='dark' ? '#374151' : '#f3f4f6'; }}
                      onMouseLeave={(e)=>{ e.currentTarget.style.background = chatTheme==='dark' ? '#1f2937' : '#ffffff'; }}
                    >{chatTheme==='dark' ? '☀️ Light' : '🌙 Dark'}</button>
                    <button onClick={()=>setChatOpen(false)} style={{background:'transparent',border:'none',color: chatTheme==='dark' ? '#cbd5e1' : '#374151',cursor:'pointer',fontSize:'18px',lineHeight:1}} aria-label="Close assistant">✖</button>
                  </div>
                </div>
                <div style={{display:'flex',flexDirection:'column',height:'480px'}}>
                  {/* Suggestions (static quick questions) */}
                  {!helpMode && (
                    <div style={{padding:'10px 14px',borderBottom: chatTheme==='dark' ? '1px solid #1e293b' : '1px solid #e5e7eb'}}>
                      <div className="status-note" style={{marginBottom:'6px',fontSize:'12px',opacity:.65}}>Quick questions:</div>
                      <div style={{display:'flex',flexWrap:'wrap',gap:'6px'}}>
                        {[
                          'How much did I spend on food last week?',
                          'Show my most expensive month this year',
                          'Top 3 categories this month',
                          'Am I on track with my budget?',
                          'Weekly breakdown (last 4 weeks)'
                        ].map((q)=> (
                          <button
                            key={q}
                            onClick={()=>{ setChatQuestion(q); const a=getAnswerForQuestion(q); setChatAnswer(a); setChatMessages(prev=>[...prev,{role:'user', text:q},{role:'assistant', text:a}]); }}
                            style={{
                              background: chatTheme==='dark' ? '#1f2937' : '#f3f4f6',
                              color: chatTheme==='dark' ? '#e5e7eb' : '#111827',
                              border: chatTheme==='dark' ? '1px solid #374151' : '1px solid #d1d5db',
                              padding:'4px 8px', borderRadius:'6px', fontSize:'12px', cursor:'pointer'
                            }}
                            onMouseEnter={(e)=>{ e.currentTarget.style.background = chatTheme==='dark' ? '#374151' : '#e5e7eb'; }}
                            onMouseLeave={(e)=>{ e.currentTarget.style.background = chatTheme==='dark' ? '#1f2937' : '#f3f4f6'; }}
                            title={q}
                          >{q}</button>
                        ))}
                      </div>
                    </div>
                  )}
                  {/* Help suggestions dynamic */}
                  {helpMode && (
                    <div style={{padding:'10px 14px',borderBottom: chatTheme==='dark' ? '1px solid #1e293b' : '1px solid #e5e7eb'}}>
                      <div style={{fontSize:'12px',marginBottom:'6px',opacity:.65}}>Analytics topics (click to add response):</div>
                      <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:'6px'}}>
                        {helpSuggestions.map((line,i)=> (
                          <button
                            key={i}
                            onClick={()=>{
                              // Treat line as assistant response
                              setChatMessages(prev=>[...prev,{role:'assistant', text: line}]);
                            }}
                            style={{
                              textAlign:'left', background: chatTheme==='dark' ? '#1f2937' : '#f3f4f6',
                              color: chatTheme==='dark' ? '#e5e7eb' : '#111827',
                              border: chatTheme==='dark' ? '1px solid #374151' : '1px solid #d1d5db',
                              padding:'6px 8px', borderRadius:'6px', fontSize:'11.5px', cursor:'pointer', lineHeight:1.3
                            }}
                            onMouseEnter={(e)=>{ e.currentTarget.style.background = chatTheme==='dark' ? '#374151' : '#e5e7eb'; }}
                            onMouseLeave={(e)=>{ e.currentTarget.style.background = chatTheme==='dark' ? '#1f2937' : '#f3f4f6'; }}
                          >{line}</button>
                        ))}
                      </div>
                    </div>
                  )}
                  {/* Messages area */}
                  <div style={{flex:1,overflowY:'auto',padding:'12px 16px',display:'flex',flexDirection:'column',gap:'10px'}}>
                    {chatMessages.length===0 && !helpMode && (
                      <div style={{fontSize:'12px',opacity:.6}}>Start by asking a question (try "help" for analytics).</div>
                    )}
                    {chatMessages.map((m,idx)=> (
                      <div key={idx} style={{display:'flex',justifyContent:m.role==='user'?'flex-end':'flex-start'}}>
                        <div style={{
                          maxWidth:'75%', padding:'8px 10px', borderRadius:'8px', fontSize:'13px', lineHeight:1.35,
                          background: m.role==='user' ? '#2563eb' : (chatTheme==='dark' ? '#1f2937' : '#f3f4f6'),
                          color: m.role==='user' ? '#fff' : (chatTheme==='dark' ? '#e5e7eb' : '#111827'),
                          border: m.role==='user' ? '1px solid #1d4ed8' : (chatTheme==='dark' ? '1px solid #374151' : '1px solid #d1d5db')
                        }}>{m.text}</div>
                      </div>
                    ))}
                  </div>
                  {/* Input area */}
                  <div style={{padding:'10px 14px',borderTop: chatTheme==='dark' ? '1px solid #1e293b' : '1px solid #e5e7eb',display:'flex',gap:'8px'}}>
                    <input
                      type="text"
                      value={chatQuestion}
                      onChange={(e)=>setChatQuestion(e.target.value)}
                      placeholder={helpMode?"Type a topic or exit help...":"Ask about spending..."}
                      className="filter-field"
                      style={{flex:1}}
                      onKeyDown={(e)=>{ if (e.key==='Enter') handleAsk(); }}
                    />
                    <button className="btn btn-primary" onClick={handleAsk} style={{whiteSpace:'nowrap'}}>Send</button>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'warranty' && (
          <div className="card warranty-card">
            <div className="products-header">
              <div className="products-title-section">
                <h3>🛡️ Warranty & Reminders</h3>
                <p className="products-subtitle">Add purchases once and let the app remind you before coverage expires.</p>
              </div>
              <div className="products-header-actions">
                <button className="btn btn-secondary" onClick={loadProductCareSummary} disabled={productCareLoading}>
                  {productCareLoading ? 'Refreshing…' : 'Refresh'}
                </button>
              </div>
            </div>
            {(productCareError || serverProductsError) && (
              <div className="status-note status-note--error">{productCareError || serverProductsError}</div>
            )}
            {warrantyMessage && (
              <div className="status-note status-note--success">{warrantyMessage}</div>
            )}
            {warrantyError && (
              <div className="status-note status-note--error">{warrantyError}</div>
            )}
            <div className="warranty-stats">
              <div className="stat-card">
                <div className="stat-value">{warrantyRecords.length}</div>
                <div className="stat-label">Tracked Products</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{expiringSoonCount}</div>
                <div className="stat-label">Expiring ≤30d</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{recentInvoices.length}</div>
                <div className="stat-label">Invoices Stored</div>
              </div>
            </div>
            <div className="warranty-grid">
              <form className="warranty-form" onSubmit={submitWarrantyEntry}>
                <div className="warranty-form-header">
                  <h4>Add Warranty Reminder</h4>
                  <button type="button" className="btn btn-secondary btn-compact" onClick={clearWarrantyCache}>
                    Clear Cache
                  </button>
                </div>
                <label>
                  Product name*
                  <input type="text" value={warrantyForm.name} onChange={(e) => updateWarrantyField('name', e.target.value)} required />
                </label>
                <label>
                  Notes / description
                  <input type="text" value={warrantyForm.description} onChange={(e) => updateWarrantyField('description', e.target.value)} placeholder="e.g., Samsung Washing Machine" />
                </label>
                <div className="warranty-form-row">
                  <label>
                    Purchase date*
                    <input type="date" value={warrantyForm.purchaseDate} onChange={(e) => handleWarrantyPurchaseDateChange(e.target.value)} required />
                  </label>
                  <label>
                    Warranty expiry (date)
                    <input
                      type="date"
                      value={warrantyForm.warrantyExpiresAt}
                      onChange={(e) => handleWarrantyExpiryDateChange(e.target.value)}
                      placeholder="Pick date or fill duration"
                      required={!warrantyForm.warrantyDurationMonths}
                    />
                    <span className="field-note">Clears duration if you pick a specific date.</span>
                  </label>
                  <label>
                    Warranty duration (months)
                    <input
                      type="number"
                      min="1"
                      value={warrantyForm.warrantyDurationMonths}
                      onChange={(e) => handleWarrantyDurationMonthsChange(e.target.value)}
                      placeholder="e.g., 6"
                    />
                    <span className="field-note">Auto-calculates expiry using purchase date.</span>
                  </label>
                </div>
                <label>
                  Return window (optional)
                  <input type="date" value={warrantyForm.returnWindowEnd} onChange={(e) => updateWarrantyField('returnWindowEnd', e.target.value)} />
                </label>
                <label>
                  Replacement contact
                  <input type="text" value={warrantyForm.replacementContact} onChange={(e) => updateWarrantyField('replacementContact', e.target.value)} placeholder="support@samsung.com" />
                </label>
                <details>
                  <summary className="section-tab">Invoice (optional)</summary>
                  <div className="warranty-form-row">
                    <label>
                      Invoice #
                      <input type="text" value={warrantyForm.invoiceNumber} onChange={(e) => updateWarrantyField('invoiceNumber', e.target.value)} />
                    </label>
                    <label>
                      Invoice total (₹)
                      <input type="number" min="0" value={warrantyForm.invoiceTotal} onChange={(e) => updateWarrantyField('invoiceTotal', e.target.value)} />
                    </label>
                  </div>
                  <label>
                    Invoice link
                    <input type="url" value={warrantyForm.invoiceUrl} onChange={(e) => updateWarrantyField('invoiceUrl', e.target.value)} placeholder="https://" />
                  </label>
                </details>
                <button type="submit" className="btn btn-primary" disabled={warrantySaving}>
                  {warrantySaving ? 'Saving…' : 'Save Reminder'}
                </button>
              </form>
              <div className="warranty-list">
                <h4>Upcoming reminders</h4>
                {productCareLoading && sortedWarrantyRecords.length === 0 && (
                  <div className="status-note status-note--info">Loading reminders…</div>
                )}
                {!productCareLoading && sortedWarrantyRecords.length === 0 && (
                  <div className="status-note status-note--muted">Add your first product to start tracking warranties.</div>
                )}
                <ul className="care-list">
                  {sortedWarrantyRecords.map((item, index) => {
                    const warrantyDays = daysUntil(item.warranty_expires_at);
                    const returnDays = daysUntil(item.return_window_end);
                    const nextIsWarranty = warrantyDays !== null && (returnDays === null || warrantyDays <= returnDays);
                    const days = nextIsWarranty ? warrantyDays : returnDays;
                    const dueDate = nextIsWarranty ? item.warranty_expires_at : item.return_window_end;
                    const label = nextIsWarranty ? 'Warranty' : 'Return';
                    const severity = careSeverity(days);
                    const productLabel = item.product_name || productNameLookup[item.product_id] || productNameLookup[item.id] || `Product #${item.product_id || item.id || 'N/A'}`;
                    const vendorLabel = item.vendor || item.raw?.product?.vendor || 'Manual entry';
                    const priceLabel = item.price ? formatCurrencyInr(item.price) : null;
                    const recordKey = item.lifecycle_id || item.product_id || item.id || item.raw?.care?.id || `${productLabel}-${index}`;
                    return (
                      <li key={recordKey} className={`care-row severity-${severity}`}>
                        <div className="care-row-main">
                          <div className="care-row-header">
                            <div>
                              <div className="care-title">{productLabel}</div>
                              <div className="care-meta">{vendorLabel}{priceLabel ? ` • ${priceLabel}` : ''}</div>
                            </div>
                            <span className={`care-chip care-chip-${severity}`}>
                              {dueDate ? `${label} due ${formatDisplayDate(dueDate)}` : `${label} date missing`}
                            </span>
                          </div>
                          <div className="care-meta-grid">
                            <span><strong>Purchased:</strong> {formatDisplayDate(item.purchase_date)}</span>
                            <span><strong>Warranty ends:</strong> {formatDisplayDate(item.warranty_expires_at)}</span>
                            <span><strong>Return window:</strong> {formatDisplayDate(item.return_window_end, 'Not set')}</span>
                          </div>
                          <p className="care-status-line">
                            {label} {typeof days === 'number' && days < 0 ? 'expired' : 'due'}
                            {dueDate ? ` on ${formatDisplayDate(dueDate)}` : ''}
                            {typeof days === 'number' ? ` • ${days < 0 ? `${Math.abs(days)}d overdue` : `${days}d left`}` : ' • date pending'}
                          </p>
                          {item.replacement_contact && (
                            <p className="care-meta">Replacement contact: {item.replacement_contact}</p>
                          )}
                          {(item.invoice_number || item.invoice_total) && (
                            <p className="care-meta">
                              {item.invoice_number && <>Invoice #{item.invoice_number}</>}
                              {item.invoice_number && item.invoice_total && ' • '}
                              {item.invoice_total && formatCurrencyInr(item.invoice_total)}
                            </p>
                          )}
                          <div className="care-actions">
                            <button className="btn btn-secondary" type="button" onClick={() => {
                              setActiveTab('products');
                              setSelectedProduct(item.raw?.product || null);
                              setIsProductModalOpen(true);
                            }}>
                              View Product
                            </button>
                            {item.invoice_url && (
                              <button className="btn btn-secondary" type="button" onClick={() => window.open(item.invoice_url, '_blank', 'noopener,noreferrer')}>
                                View Invoice
                              </button>
                            )}
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
                {recentInvoices.length > 0 && (
                  <>
                    <h4 style={{marginTop: '1.5rem'}}>Recent invoices</h4>
                    <ul className="care-list">
                      {recentInvoices.slice(0, 5).map((invoice) => (
                        <li key={invoice.id} className="invoice-row">
                          <div>
                            <div className="care-title">{productNameLookup[invoice.product_id] || `Product #${invoice.product_id}`}</div>
                            <p>
                              Invoice {invoice.invoice_number || '#'} • {invoice.invoice_date ? formatDisplayDate(invoice.invoice_date) : 'recent'} • {invoice.invoice_total ? formatCurrencyInr(invoice.invoice_total) : 'Price n/a'}
                            </p>
                          </div>
                          {invoice.invoice_url && (
                            <button className="btn btn-secondary" onClick={() => window.open(invoice.invoice_url, '_blank', 'noopener,noreferrer')}>
                              Open
                            </button>
                          )}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            </div>
            <style>{`
              .warranty-card .warranty-stats{display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-top:10px}
              .warranty-grid{display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:20px; margin-top:18px}
              .warranty-form{display:flex; flex-direction:column; gap:12px; border:1px dashed rgba(148,163,184,.6); border-radius:14px; padding:16px}
              .warranty-form-header{display:flex; justify-content:space-between; align-items:center; gap:12px}
              .btn-compact{padding:6px 10px; font-size:12px}
              .warranty-form-row{display:flex; gap:12px; flex-wrap:wrap}
              .warranty-form label{display:flex; flex-direction:column; gap:6px; font-size:13px}
              .warranty-form input{padding:10px 12px; border:1px solid #dbe3ef; border-radius:10px}
              .field-note{font-size:11px; color:#64748b}
              @media (prefers-color-scheme: dark){.warranty-form input{background:rgba(15,23,42,.6); border-color:rgba(148,163,184,.6); color:#e2e8f0}}
              .warranty-list .care-list{margin-top:10px}
              .care-row-main{display:flex; flex-direction:column; gap:10px; width:100%}
              .care-row-header{display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap}
              .care-chip{padding:4px 10px; border-radius:999px; font-size:12px; font-weight:600}
              .care-chip-info{background:rgba(59,130,246,.15); color:#1d4ed8}
              .care-chip-warning{background:rgba(251,191,36,.2); color:#b45309}
              .care-chip-danger{background:rgba(248,113,113,.2); color:#b91c1c}
              .care-meta-grid{display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:6px; font-size:12.5px}
              .care-status-line{margin:0; font-size:13px; font-weight:500}
              .warranty-inline-form{margin-top:12px; border:1px solid rgba(148,163,184,.5); border-radius:12px; padding:12px; display:flex; flex-direction:column; gap:12px}
              .toggle-field{display:flex; align-items:center; gap:8px; font-size:13px}
              .inline-actions{display:flex; gap:8px; flex-wrap:wrap}
              .status-note--success{background:#ecfdf5; color:#065f46; border:1px solid #a7f3d0}
              @media (prefers-color-scheme: dark){.status-note--success{background:rgba(16,185,129,.15); color:#34d399; border-color:rgba(16,185,129,.4)}}
            `}</style>
          </div>
        )}

        {/* Products Tab */}
        {activeTab === 'products' && (
          <div className="card">
            <div className="products-header">
              <div className="products-title-section">
                <h3>🛒 Product Catalog ({products.length} products)</h3>
                <p className="products-subtitle">Track your purchases and monitor for discounts</p>
              </div>
              <div className="products-header-actions">
                <button 
                  onClick={() => setShowProductForm(!showProductForm)}
                  className="btn btn-success"
                >
                  ➕ Add Product
                </button>
                {products.length > 0 && (
                  <button 
                    onClick={deleteAllProducts}
                    className="btn btn-danger"
                    title="Delete all products"
                  >
                    🗑️ Delete All
                  </button>
                )}
              </div>
            </div>

            <div className="search-controls">
              <input
                type="text"
                placeholder="🔍 Search products by name, vendor, category, or description..."
                value={productSearch}
                onChange={(e) => setProductSearch(e.target.value)}
                className="search-input"
              />
              <select
                value={productCategoryFilter}
                onChange={(e) => setProductCategoryFilter(e.target.value)}
                className="filter-select"
              >
                <option value="all">All Categories</option>
                {getUniqueCategories().map(category => (
                  <option key={category} value={category}>
                    {category === 'all' ? 'All Categories' : category.charAt(0).toUpperCase() + category.slice(1)}
                  </option>
                ))}
              </select>
              <span className="product-count">
                {filteredProducts.length} of {products.length} products
              </span>
            </div>

            {filteredProducts.length === 0 ? (
              <div className="empty-state">
                <div className="empty-icon">📦</div>
                <h4>No products found</h4>
                <p>Add products manually or fetch from Gmail orders to build your catalog</p>
                <div className="empty-actions">
                  <button 
                    onClick={() => setShowProductForm(true)}
                    className="btn btn-primary"
                  >
                    ➕ Add Manual Product
                  </button>
                  <button 
                    onClick={() => setActiveTab('integrations')}
                    className="btn btn-secondary"
                  >
                    🔍 Fetch from Gmail
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="products-grid">
                  {filteredProducts.map((product) => (
                    <ProductCard 
                      key={product.id}
                      product={product}
                      onTrackProduct={trackProduct}
                      onDelete={deleteProduct}
                      onViewDetails={viewProductDetails}
                    />
                  ))}
                </div>

                {/* Product Statistics */}
                {products.length > 0 && (
                  <div className="product-statistics">
                    <h4>📊 Product Statistics</h4>
                    <div className="stats-grid">
                      <div className="stat-card">
                        <div className="stat-value">{products.length}</div>
                        <div className="stat-label">Total Products</div>
                      </div>
                      <div className="stat-card">
                        <div className="stat-value">{new Set(products.map(p => p.vendor)).size}</div>
                        <div className="stat-label">Vendors</div>
                      </div>
                      <div className="stat-card">
                        <div className="stat-value">{new Set(products.map(p => p.category).filter(Boolean)).size}</div>
                        <div className="stat-label">Categories</div>
                      </div>
                      <div className="stat-card">
                        <div className="stat-value">
                          ₹{products.reduce((sum, p) => sum + (p.price * p.quantity), 0).toLocaleString()}
                        </div>
                        <div className="stat-label">Total Value</div>
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* AI Insights Tab */}
        {activeTab === 'ai' && (
          <div className="card ai-clean">
            <h3>🧠 AI Insights & Recommendations</h3>
            <div className="ai-insights-grid">
              {aiInsights.map((insight, index) => (
                <div key={index} className="ai-insight-card">
                  <span className="sparkle-icon">✨</span>
                  <p>{insight}</p>
                </div>
              ))}
            </div>

            {/* For You - Personalized Offers */}
            <div style={{marginTop: '2rem'}}>
              <div className="panel-header">
                <h3>🎯 For You</h3>
              </div>
              {!personalizedOffers || personalizedOffers.length === 0 ? (
                <div className="empty-state" style={{marginTop:'1rem'}}>
                  <p>No personalized offers yet. Try running a Chrome scan in Integrations.</p>
                </div>
              ) : (
                <div className="search-results-grid personalized-grid">
                  {personalizedOffers.map((offer, idx) => (
                    <div key={idx} className="search-offer-card personalized-card">
                      <div className="offer-meta-line">
                        <h4>{offer.title || offer.name || 'Product'}</h4>
                        {typeof offer.match_score === 'number' && (
                          <span className="chip chip-indigo">Score: {offer.match_score.toFixed(2)}</span>
                        )}
                      </div>
                      {offer.image && (
                        <div className="offer-image">
                          <img src={offer.image} alt={offer.title || 'Offer image'} loading="lazy" />
                        </div>
                      )}
                      {offer.price && (<div className="offer-price">₹ {offer.price}</div>)}
                      {(offer.vendor || offer.platform) && (
                        <div className="muted-copy">{offer.vendor || offer.platform}</div>
                      )}
                      {offer.link && (
                        <a
                          href={offer.link}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={() => {
                            try {
                              const paramsTrack = new URLSearchParams();
                              paramsTrack.set('user_id', String(USER_ID));
                              paramsTrack.set('event_type', 'offer_click');
                              paramsTrack.set('source', 'in-app');
                              paramsTrack.set('url', offer.link);
                              paramsTrack.set('domain', (offer.vendor || offer.platform || ''));
                              paramsTrack.set('query', (offer.title || offer.name || ''));
                              fetch(`${API_BASE}/enhanced/track-event?${paramsTrack.toString()}`, { method: 'POST', keepalive: true }).catch(() => {});
                            } catch {}
                          }}
                          className="ghost-link"
                        >Buy Now</a>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
            {/* Interests Snapshot */}
            <div className="interests-panel">
              <div className="panel-header">
                <h3>🧭 Your Interests</h3>
                <button className="btn btn-secondary" onClick={loadPersonalization} title="Refresh interests and offers">Refresh</button>
              </div>
              {(!interestsProfile || ((interestsProfile.categories||[]).length===0 && (interestsProfile.brands||[]).length===0)) ? (
                <div className="empty-state">
                  <p>No interest signals yet. Search products, click offers, import Gmail purchases, or run a Chrome scan.</p>
                </div>
              ) : (
                <div className="interests-summary">
                  <div>
                    <h4>Top Categories</h4>
                    <div className="interest-tag-list">
                      {(interestsProfile.categories||[]).map((c, i) => (
                        <span key={i} className="interest-tag interest-tag--category">
                          {`${(c.category||'').toString()}${(c.score||c.total_spent)?` · ${(c.score||c.total_spent)}`:''}`}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4>Top Brands</h4>
                    <div className="interest-tag-list">
                      {(interestsProfile.brands||[]).map((b, i) => (
                        <span key={i} className="interest-tag interest-tag--brand">
                          {`${(b.brand||'').toString()}${(b.score||b.total_spent)?` · ${(b.score||b.total_spent)}`:''}`}
                        </span>
                      ))}
                    </div>
                  </div>
                  {interestsProfile.subcategories && Object.keys(interestsProfile.subcategories).length > 0 && (
                    <div>
                      <h4>Subcategories</h4>
                      <div className="interests-subgrid">
                        {Object.entries(interestsProfile.subcategories).map(([top, items]) => {
                          const labelMap = { fashion: 'Shopping', appliances: 'Appliances', electronics: 'Electronics', grocery: 'Groceries', shopping: 'Shopping' };
                          const label = labelMap[top] || (String(top).charAt(0).toUpperCase() + String(top).slice(1));
                          return (
                            <div key={top} className="interest-block">
                              <h5>{label}</h5>
                              <div className="interest-tag-list">
                                {(items||[]).map((it, idx) => (
                                  <span key={idx} className="interest-tag">
                                    {`${(it.name||'').toString()}${it.score?` · ${it.score}`:''}`}
                                  </span>
                                ))}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* AI Discount Tracking Section */}
            {products.length > 0 && (
              <div className="discount-tracking">
                <div className="tracking-header">
                  <h4>🤖 AI Discount Tracking</h4>
                  <span className="tracking-status">Active</span>
                </div>
                <p>AI is monitoring {products.length} products for price drops and discounts</p>
                
                <div className="tracking-stats">
                  <div className="stat-item">
                    <div className="stat-value">{products.filter(p => p.category === 'electronics').length}</div>
                    <div className="stat-label">Electronics</div>
                  </div>
                  <div className="stat-item">
                    <div className="stat-value">{products.filter(p => p.category === 'fashion').length}</div>
                    <div className="stat-label">Fashion</div>
                  </div>
                  <div className="stat-item">
                    <div className="stat-value">{products.filter(p => p.category === 'food').length}</div>
                    <div className="stat-label">Food</div>
                  </div>
                  <div className="stat-item">
                    <div className="stat-value">{products.filter(p => p.category === 'other').length}</div>
                    <div className="stat-label">Other</div>
                  </div>
                </div>

                {/* Top Vendors */}
                <div className="vendor-distribution">
                  <h5>🏪 Top Vendors</h5>
                  <div className="vendor-list">
                    {Object.entries(
                      products.reduce((acc, product) => {
                        acc[product.vendor] = (acc[product.vendor] || 0) + 1;
                        return acc;
                      }, {})
                    )
                      .sort((a, b) => b[1] - a[1])
                      .slice(0, 5)
                      .map(([vendor, count]) => (
                        <div key={vendor} className="vendor-item">
                          <span className="vendor-name">{vendor}</span>
                          <span className="vendor-count">{count} products</span>
                        </div>
                      ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Integrations Tab */}
        {activeTab === 'integrations' && (
          <div className="card integrations-modern">
            <div className="panel-header">
              <h2>🔌 Integrations Hub</h2>
              <p className="integration-copy">Sync purchases, emails, and browsing signals to keep recommendations fresh.</p>
            </div>
            <div className="integration-hub">
              <div className="integration-card-modern">
                <header>
                  <span aria-hidden="true">🛒</span>
                  <h3>Amazon Orders</h3>
                </header>
                <p className="integration-copy">
                  Keep your catalog current by importing Amazon purchases directly into EconoMind in just a click.
                </p>
                <div className="integration-actions">
                  <button
                    onClick={handleFetchAmazonOrders}
                    className="btn btn-amazon"
                    disabled={isFetchingAmazonOrders}
                  >
                    {isFetchingAmazonOrders ? 'Fetching Amazon Orders…' : 'Fetch Amazon Orders'}
                  </button>
                </div>
                <div className="note">
                  <strong>Manual login required.</strong> When prompted, sign in and open your Amazon orders page until the import completes.
                </div>
                {showAmazonInstruction && (
                  <div className="note secondary-note">
                    <strong>Amazon Login Required:</strong> Please log in and navigate to your orders page. Fetch will start automatically.
                  </div>
                )}
                {showAmazonOrders && (
                  <div className="list-stack">
                    {amazonOrders.length === 0 ? (
                      <div>No orders found or an error occurred.</div>
                    ) : (
                      amazonOrders.map((order, idx) => (
                        <div key={idx}>
                          <strong>{order.product_name}</strong>
                          {order.price && <small>₹ {order.price}</small>}
                          <div className="integration-actions">
                            {order.link && (
                              <a
                                href={order.link}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="btn btn-secondary"
                              >
                                View Product
                              </a>
                            )}
                            {order.invoice_link && (
                              <a
                                href={order.invoice_link}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="btn btn-secondary"
                              >
                                Invoice PDF
                              </a>
                            )}
                          </div>
                          {order.invoice_details && (
                            <details>
                              <summary>Invoice Details</summary>
                              <pre style={{whiteSpace: 'pre-wrap'}}>{order.invoice_details}</pre>
                            </details>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>

              <div className="integration-card-modern">
                <header>
                  <span aria-hidden="true">📧</span>
                  <h3>Email Integration</h3>
                </header>
                {!gmailConnected ? (
                  <>
                    <p className="integration-copy">
                      Connect Gmail to automatically import receipts and order confirmations from your favourite merchants.
                    </p>
                    <div className="integration-actions">
                      <button onClick={connectGmail} className="btn btn-google">
                        <span className="btn-icon">📧</span>
                        Connect Gmail
                      </button>
                    </div>
                    <div className="note secondary-note">
                      <strong>Supports:</strong> Amazon, Flipkart, Myntra, Zomato, Swiggy, and more than 15 additional vendors.
                    </div>
                  </>
                ) : (
                  <>
                    <p className="integration-copy">
                      Gmail is connected. Fetch emails, ingest structured events, and refresh your interest feed below.
                    </p>
                    <div className="list-stack">
                      <div>
                        <strong>Email scan limit</strong>
                        <small>Controls how many emails are scanned per fetch.</small>
                        <div className="integration-actions">
                          <input
                            type="number"
                            min={10}
                            max={500}
                            value={emailLimit}
                            onChange={(e) => setEmailLimit(Number(e.target.value) || 100)}
                            style={{padding: '0.55rem 0.75rem', borderRadius: '8px', border: '1px solid #dbe3ef', width: '140px'}}
                          />
                        </div>
                      </div>
                      <div>
                        <strong>Actions</strong>
                        <small>Pull email data or persist events for analytics.</small>
                        <div className="integration-actions">
                          <button
                            onClick={fetchGmailOrders}
                            disabled={isFetchingOrders}
                            className="btn btn-secondary"
                            title="Fetch and parse order emails (does NOT create events)"
                          >
                            {isFetchingOrders ? 'Fetching…' : 'Fetch Orders'}
                          </button>
                          <button
                            onClick={ingestGmailOrdersToEvents}
                            disabled={isIngestingOrders}
                            className="btn btn-primary"
                            title="Persist Gmail orders as purchase events"
                          >
                            {isIngestingOrders ? 'Ingesting…' : 'Ingest Orders → Events'}
                          </button>
                          <button
                            onClick={ingestGmailOffersToEvents}
                            disabled={isIngestingOffers}
                            className="btn btn-ai"
                            title="Persist promotional offer emails as events"
                          >
                            {isIngestingOffers ? 'Ingesting…' : 'Ingest Offers → Events'}
                          </button>
                          <button
                            onClick={loadInterestFeed}
                            disabled={interestFeedLoading}
                            className="btn btn-secondary"
                            title="Refresh interest notifications"
                          >
                            {interestFeedLoading ? 'Loading…' : 'Refresh Interest Feed'}
                          </button>
                        </div>
                        <small>Order ingest improves purchase-driven interests. Offer ingest adds brand and discount signals.</small>
                      </div>
                      {gmailOffersEvents && (
                        <div className="note secondary-note">
                          Last offers ingest: {gmailOffersEvents.events_added} events from {gmailOffersEvents.offers_found} emails.
                        </div>
                      )}
                      {gmailOrders.length > 0 && (
                        <div>
                          <strong>Parsed Orders ({gmailOrders.length})</strong>
                          <div style={{maxHeight: '260px', overflowY: 'auto', border: '1px solid #e2e8f0', borderRadius: '12px', padding: '0.75rem', background: '#f8fafc'}}>
                            {gmailOrders.slice(0, 50).map((o, i) => (
                              <div key={i} style={{padding: '0.5rem 0', borderBottom: '1px solid #e2e8f0'}}>
                                <strong>{o.vendor}</strong> • ₹{o.amount} {o.order_date && <span style={{color: '#64748b'}}>({o.order_date})</span>}
                                {o.items && o.items.length > 0 && (
                                  <div style={{fontSize: '0.8rem', color: '#475569'}}>
                                    Items: {o.items.slice(0, 3).map((it) => it.name).join(', ')}
                                    {o.items.length > 3 ? '…' : ''}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      {interestFeed.length > 0 && (
                        <div>
                          <strong>Interest Feed Notifications</strong>
                          <div style={{display: 'flex', flexDirection: 'column', gap: '0.6rem'}}>
                            {interestFeed.map((n, i) => (
                              <div
                                key={i}
                                style={{background: '#f8fafc', border: '1px solid #e2e8f0', padding: '0.6rem 0.75rem', borderRadius: '10px', display: 'flex', flexDirection: 'column', gap: '0.3rem'}}
                              >
                                <span style={{fontWeight: 600, color: '#0f172a'}}>{n.title || n.name || 'Offer'}</span>
                                {n.price && <span style={{color: '#16a34a', fontWeight: 600}}>₹ {n.price}</span>}
                                {n.reasons && n.reasons.length > 0 && (
                                  <div style={{display: 'flex', gap: '0.4rem', flexWrap: 'wrap'}}>
                                    {n.reasons.map((r) => (
                                      <span key={r} className="chip chip-indigo" style={{fontSize: '0.7rem'}}>
                                        {r}
                                      </span>
                                    ))}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </>
                )}
              </div>

              <div className="integration-card-modern">
                <header>
                  <span aria-hidden="true">🧭</span>
                  <h3>Chrome History Personalization</h3>
                </header>
                <p className="integration-copy">
                  Run deep scans of your browsing history to surface emerging interests and tailor offers automatically.
                </p>
                <label style={{display: 'flex', alignItems: 'center', gap: '.6rem'}}>
                  <input
                    type="checkbox"
                    checked={!!settings.chrome_daily_scan_enabled}
                    disabled={settingsLoading}
                    onChange={(e) => updateSettings({ chrome_daily_scan_enabled: e.target.checked })}
                  />
                  Enable daily background scan
                </label>
                <div className="integration-actions" style={{flexWrap: 'wrap'}}>
                  <button
                    className="btn btn-secondary"
                    onClick={detectChromeProfiles}
                    disabled={profilesLoading}
                    title="Detect local Chrome profiles"
                  >
                    {profilesLoading ? 'Detecting…' : 'Detect Profiles'}
                  </button>
                  {profiles.length > 0 ? (
                    <>
                      <select
                        value={settings.chrome_profile || ''}
                        onChange={(e) => {
                          const profile = e.target.value;
                          setSettings((s) => ({ ...s, chrome_profile: profile }));
                          fetchProfileInfo(profile);
                        }}
                        disabled={settingsLoading}
                        style={{minWidth: '180px', padding: '0.5rem', border: '1px solid #dbe3ef', borderRadius: '8px'}}
                        title="Choose a detected Chrome profile"
                      >
                        {profiles.map((p) => {
                          const name = p && p.name ? p.name : String(p);
                          return (
                            <option key={name} value={name}>
                              {name}
                            </option>
                          );
                        })}
                      </select>
                      <button
                        className="btn btn-secondary"
                        onClick={() => fetchProfileInfo(settings.chrome_profile)}
                        disabled={profileInfoLoading}
                        title="Count URLs in selected profile"
                      >
                        {profileInfoLoading ? 'Checking…' : 'Check URLs'}
                      </button>
                      {profileUrlCount !== null && <span style={{color: '#475569'}}>URLs: {profileUrlCount}</span>}
                    </>
                  ) : (
                    <input
                      type="text"
                      value={settings.chrome_profile || 'Default'}
                      disabled={settingsLoading}
                      onChange={(e) => setSettings((s) => ({ ...s, chrome_profile: e.target.value }))}
                      placeholder="Chrome Profile (e.g., Default)"
                      style={{padding: '0.5rem', border: '1px solid #dbe3ef', borderRadius: '8px'}}
                    />
                  )}
                </div>
                <div className="integration-actions" style={{flexWrap: 'wrap'}}>
                  <input
                    type="number"
                    min={100}
                    max={50000}
                    value={settings.chrome_scan_limit || 5000}
                    disabled={settingsLoading}
                    onChange={(e) => setSettings((s) => ({ ...s, chrome_scan_limit: Number(e.target.value) || 5000 }))}
                    placeholder="Scan limit"
                    style={{padding: '0.5rem', border: '1px solid #dbe3ef', borderRadius: '8px', width: '140px'}}
                  />
                  <button
                    className="btn btn-secondary"
                    disabled={settingsLoading}
                    onClick={() => updateSettings({ chrome_profile: settings.chrome_profile, chrome_scan_limit: settings.chrome_scan_limit })}
                  >
                    Save
                  </button>
                </div>
                <div className="integration-actions">
                  <button className="btn btn-primary" disabled={scanRunning} onClick={runScanNow}>
                    {scanRunning ? 'Scanning…' : 'Scan Now'}
                  </button>
                  {scanNote && (
                    <span className="status-note status-note--info" style={{marginLeft: '0.75rem'}}>
                      {scanNote}
                    </span>
                  )}
                </div>
                <div className="note secondary-note">
                  Supported sites: Amazon, Flipkart, Myntra, AJIO, TataCliq, Croma, Reliance Digital, Snapdeal, Google search
                </div>
              </div>
            </div>
          </div>
        )}
        {/* Product Modal */}
        <ProductModal 
          product={selectedProduct}
          isOpen={isProductModalOpen}
          onClose={() => setIsProductModalOpen(false)}
        />
      </main>
      <FloatingChatbotWidget />
    </div>
  );
};

export default Dashboard;