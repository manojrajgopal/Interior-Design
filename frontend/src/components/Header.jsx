// src/components/Header.jsx
import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import './Header.css';

const Header = () => {
  const [scrolled, setScrolled] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [credits, setCredits] = useState(5);
  const navigate = useNavigate();

  useEffect(() => {
    const handleScroll = () => {
      const isScrolled = window.scrollY > 10;
      setScrolled(isScrolled);
    };

    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  const handleGenerateClick = () => {
    navigate('/workspace');
  };

  return (
    <header className={`header ${scrolled ? 'scrolled' : ''}`}>
      <div className="header-left">
        <div className="logo">
          <span className="logo-text">Decora</span>
        </div>
      </div>

      <div className="header-center">
        <button 
          className="generate-btn pulse" 
          onClick={handleGenerateClick}>
          <span className="btn-icon">+</span>
          Generate
        </button>
        <button className="credits-btn">
          <span className="credits-icon">🪙</span>
          Get More Credits ({credits} left)
        </button>
      </div>

      <div className="header-right">
        <div className="user-menu">
          <button 
            className="user-btn"
            onClick={() => setUserMenuOpen(!userMenuOpen)}
          >
            <span className="user-icon">👤</span>
            Sign In/Up
          </button>
          
          {userMenuOpen && (
            <div className="user-dropdown">
              <div className="dropdown-item">Sign In</div>
              <div className="dropdown-item">Create Account</div>
              <div className="dropdown-divider"></div>
              <div className="dropdown-item">Profile</div>
              <div className="dropdown-item">Settings</div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default Header;