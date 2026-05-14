import React from 'react';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, info: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // Log the error for debugging
    console.error('ErrorBoundary caught:', error, info);
    this.setState({ error, info });
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '20px', maxWidth: 900, margin: '40px auto', background: '#fff5f5', border: '1px solid #fecaca', borderRadius: 12 }}>
          <h2 style={{ marginTop: 0, color: '#b91c1c' }}>Something went wrong rendering the dashboard.</h2>
          <p style={{ color: '#7f1d1d' }}>Check the browser console for details. You can continue by fixing the issue and reloading.</p>
          {this.state.error && (
            <pre style={{ whiteSpace: 'pre-wrap', color: '#7f1d1d', background: '#fff', padding: 12, borderRadius: 8, border: '1px solid #fecaca' }}>
              {String(this.state.error)}
            </pre>
          )}
        </div>
      );
    }
    return this.props.children; 
  }
}

export default ErrorBoundary;
