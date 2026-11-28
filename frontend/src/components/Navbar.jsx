import React, { useState } from 'react';
import { BookOpenCheck, Menu, X } from 'lucide-react';

export default function Navbar({ backendStatus }) {
  const [menuOpen, setMenuOpen] = useState(false);

  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <a href="#home" className="brand" onClick={closeMenu}>
          <span className="brand-badge">
            <BookOpenCheck size={20} />
          </span>
          <span>Localize Learn AI</span>
        </a>

        <nav className={`nav-links ${menuOpen ? 'open' : ''}`}>
          <a href="#home" onClick={closeMenu}>
            Home
          </a>
          <a href="#studio" onClick={closeMenu}>
            Studio
          </a>
          <a href="#how-it-works" onClick={closeMenu}>
            How It Works
          </a>
          <a href="#features" onClick={closeMenu}>
            Features
          </a>
          <a href="#about" onClick={closeMenu}>
            About
          </a>
        </nav>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span
            className={`status-pill ${
              backendStatus === 'online'
                ? 'online'
                : backendStatus === 'offline'
                  ? 'offline'
                  : ''
            }`}
            title="Flask AI Backend Connection Status"
          >
            <span className="status-dot" />
            {backendStatus === 'online'
              ? 'Backend Online'
              : backendStatus === 'offline'
                ? 'Backend Offline'
                : 'Checking...'}
          </span>

          <button
            type="button"
            className="mobile-menu-btn"
            aria-label="Toggle navigation menu"
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </div>
    </header>
  );
}
