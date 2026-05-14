import React, { Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
const Dashboard = React.lazy(() => import('./components/Dashboard.jsx'));
const AIShoppingEnhanced = React.lazy(() => import('./components/AIShoppingEnhanced.jsx'));
import ErrorBoundary from './components/ErrorBoundary';
import './App.css';

function App() {
  return (
    <div className="App">
      <ErrorBoundary>
        <BrowserRouter>
          <Suspense fallback={<div className="loading-screen"><div className="ai-loader"><div className="loader-icon">🤖</div><h2>Loading…</h2><div className="pulse-animation" /></div></div>}>
            <Routes>
              <Route path="/" element={<AIShoppingEnhanced />} />
              <Route path="/landing" element={<AIShoppingEnhanced />} />
              <Route path="/app" element={<Dashboard />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </ErrorBoundary>
    </div>
  );
}

export default App;