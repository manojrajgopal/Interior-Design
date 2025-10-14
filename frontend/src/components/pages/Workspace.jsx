// src/components/pages/Workspace.jsx
import React, { useState, useRef, useEffect } from 'react';
import BeforeAfterSlider from "react-before-after-slider-component";
import "react-before-after-slider-component/dist/build.css";
import './Workspace.css';
import { useNavigate } from 'react-router-dom';

const BackendURL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:5000';

const Workspace = () => {
  const [selectedStyle, setSelectedStyle] = useState(null);
  const [prompt, setPrompt] = useState('');
  const [selectedImage, setSelectedImage] = useState(null);
  const [previewImage, setPreviewImage] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [generatedDesign, setGeneratedDesign] = useState(null);
  const [showProcessingPopup, setShowProcessingPopup] = useState(false);
  const [notification, setNotification] = useState(null);
  const [showSuccessAnimation, setShowSuccessAnimation] = useState(false);
  const fileInputRef = useRef(null);
  const navigate = useNavigate();

  const styles = [
    'Modern', 'Industrial', 'Bohemian', 'Traditional', 
    'Rustic', 'Minimalist', 'Coastal', 'Scandinavian'
  ];

  useEffect(() => {
    const savedNotification = localStorage.getItem('designNotification');
    if (savedNotification) {
      setNotification(JSON.parse(savedNotification));
      localStorage.removeItem('designNotification');
    }
  }, []);

  useEffect(() => {
    if (notification) {
      const timer = setTimeout(() => {
        setNotification(null);
      }, 5000);
      return () => clearTimeout(timer);
    }
  }, [notification]);

  useEffect(() => {
    if (showProcessingPopup) {
      const timer = setTimeout(() => {
        setShowSuccessAnimation(true);
        
        setTimeout(() => {
          setShowProcessingPopup(false);
          setShowSuccessAnimation(false);
          resetForm();
        }, 3000);
      }, 4000);
      
      return () => clearTimeout(timer);
    }
  }, [showProcessingPopup]);

  const handleImageUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      if (file.size > 50 * 1024 * 1024) {
        alert('File size exceeds 50MB limit');
        return;
      }
      
      setSelectedImage(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        setPreviewImage(e.target.result);
      };
      reader.readAsDataURL(file);
    }
  };

  const handleStyleSelect = (style) => {
    setSelectedStyle(style);
  };

  const resetForm = () => {
    setSelectedImage(null);
    setPreviewImage(null);
    setSelectedStyle(null);
    setPrompt('');
  };

  const handleGallery = () => {
    navigate('/');
  };

  const handleGenerate = async () => {
    if (!selectedImage || !selectedStyle) {
      alert('Please upload an image and select a style');
      return;
    }

    setIsLoading(true);
    setShowProcessingPopup(true);
    
    const formData = new FormData();
    formData.append('image', selectedImage);
    formData.append('style', selectedStyle);
    if (prompt) {
      formData.append('custom_prompt', prompt);
    }

    try {
      const response = await fetch(`${BackendURL}/api/generate`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Failed to generate design');
      }

      const data = await response.json();
      
      if (data.success) {
        setGeneratedDesign({
          old_image: previewImage,
          gen_image: data.image,
          style: selectedStyle,
          prompt: prompt
        });
        
        const newNotification = {
          type: 'success',
          title: 'Design Ready',
          message: 'Your design is ready! You can see it in the Gallery.',
          time: new Date().toLocaleTimeString(),
          id: Date.now()
        };
        
        setNotification(newNotification);
        window.dispatchEvent(new Event('storage'));
      } else {
        throw new Error(data.message || 'Failed to generate design');
      }
    } catch (error) {
      console.error('Error generating design:', error);
      setNotification({
        type: 'error',
        title: 'Generation Failed',
        message: error.message || 'Failed to generate design. Please try again.',
        time: new Date().toLocaleTimeString(),
        id: Date.now()
      });
      
      resetForm();
    } finally {
      setIsLoading(false);
    }
  };

  const triggerFileInput = () => {
    fileInputRef.current.click();
  };

  const handleDownload = () => {
    if (!generatedDesign?.gen_image) return;

    const base64Data = generatedDesign.gen_image.split(',')[1];
    const byteCharacters = atob(base64Data);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: 'image/jpeg' });

    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `design-${selectedStyle}-${Date.now()}.jpg`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleNotificationClick = () => {
    if (notification && notification.type === 'success') {
      navigate('/');
    }
  };

  return (
    <div className="workspace-container">
      {notification && (
        <div 
          className={`notification ${notification.type} ${notification.type === 'success' ? 'clickable' : ''}`}
          onClick={handleNotificationClick}
        >
          <div className="notification-content">
            <div className="notification-icon">
              {notification.type === 'success' ? (
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                  <path fillRule="evenodd" d="M2.25 12c0-5.385 4.365-9.75 9.75-9.75s9.75 4.365 9.75 9.75-4.365 9.75-9.75 9.75S2.25 17.385 2.25 12zm13.36-1.814a.75.75 0 10-1.22-.872l-3.236 4.53L9.53 12.22a.75.75 0 00-1.06 1.06l2.25 2.25a.75.75 0 001.14-.094l3.75-5.25z" clipRule="evenodd" />
                </svg>
              ) : (
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                  <path fillRule="evenodd" d="M9.401 3.003c1.155-2 4.043-2 5.197 0l7.355 12.748c1.154 2-.29 4.5-2.599 4.5H4.645c-2.309 0-3.752-2.5-2.598-4.5L9.4 3.003zM12 8.25a.75.75 0 01.75.75v3.75a.75.75 0 01-1.5 0V9a.75.75 0 01.75-.75zm0 8.25a.75.75 0 100-1.5.75.75 0 000 1.5z" clipRule="evenodd" />
                </svg>
              )}
            </div>
            <div className="notification-details">
              <div className="notification-title">{notification.title}</div>
              <div className="notification-message">{notification.message}</div>
            </div>
            <div className="notification-time">{notification.time}</div>
            <button 
              className="notification-close"
              onClick={(e) => {
                e.stopPropagation();
                setNotification(null);
              }}
            >
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                <path fillRule="evenodd" d="M5.47 5.47a.75.75 0 011.06 0L12 10.94l5.47-5.47a.75.75 0 111.06 1.06L13.06 12l5.47 5.47a.75.75 0 11-1.06 1.06L12 13.06l-5.47 5.47a.75.75 0 01-1.06-1.06L10.94 12 5.47 6.53a.75.75 0 010-1.06z" clipRule="evenodd" />
              </svg>
            </button>
          </div>
        </div>
      )}

      {showProcessingPopup && (
        <div className="processing-popup-overlay">
          <div className="processing-popup">
            <div className="processing-animation">
              {showSuccessAnimation ? (
                <div className="success-animation">
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                    <path fillRule="evenodd" d="M2.25 12c0-5.385 4.365-9.75 9.75-9.75s9.75 4.365 9.75 9.75-4.365 9.75-9.75 9.75S2.25 17.385 2.25 12zm13.36-1.814a.75.75 0 10-1.22-.872l-3.236 4.53L9.53 12.22a.75.75 0 00-1.06 1.06l2.25 2.25a.75.75 0 001.14-.094l3.75-5.25z" clipRule="evenodd" />
                  </svg>
                </div>
              ) : (
                <>
                  <div className="spinner-large"></div>
                  <div className="pulse-ring"></div>
                </>
              )}
            </div>
            <h3>
              {showSuccessAnimation ? 'Processing Complete!' : 'Processing Your Design'}
            </h3>
            <p>
              {showSuccessAnimation 
                ? 'Your design is ready! The form has been reset for a new design.' 
                : 'Your request will be done in several minutes. You will get a notification when it\'s ready.'
              }
            </p>
          </div>
        </div>
      )}

      <div className="workspace-header">
        <h1>Design Workspace</h1>
        <p>Upload your room image and transform it with AI</p>
      </div>

      <div className="workspace-content">
        {/* Upload Section - Fixed with inline style to ensure it's displayed */}
        <div className="upload-section" style={{ display: 'block' }}>
          <div 
            className={`image-upload-area ${previewImage ? 'has-image' : ''}`}
            onClick={triggerFileInput}
            style={{
              minHeight: '200px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}
          >
            <input
              type="file"
              accept="image/*"
              onChange={handleImageUpload}
              ref={fileInputRef}
              style={{ display: 'none' }}
            />
            {previewImage ? (
              <img src={previewImage} alt="Preview" className="preview-image" draggable="false" />
            ) : (
              <div className="upload-placeholder">
                <div className="upload-icon">
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M11.47 1.72a.75.75 0 011.06 0l3 3a.75.75 0 01-1.06 1.06l-1.72-1.72V7.5h-1.5V4.06L9.53 5.78a.75.75 0 01-1.06-1.06l3-3zM11.25 7.5V15a.75.75 0 001.5 0V7.5h3.75a3 3 0 013 3v9a3 3 0 01-3 3h-9a3 3 0 01-3-3v-9a3 3 0 013-3h3.75z" />
                  </svg>
                </div>
                <p>Click to upload your room image</p>
                <span>JPG, PNG or WEBP (max 50MB)</span>
              </div>
            )}
          </div>
        </div>

        <div className="styles-section">
          <h2>Select Interior Style</h2>
          <div className="styles-grid">
            {styles.map((style) => (
              <div
                key={style}
                className={`style-card ${selectedStyle === style ? 'selected' : ''}`}
                onClick={() => handleStyleSelect(style)}
              >
                <div className="style-image">
                  <img 
                    src={`/images/${style.toLowerCase()}.jpg`} 
                    alt={style}
                    draggable="false"
                    onError={(e) => {
                      e.target.style.display = 'none';
                      const iconDiv = e.target.nextSibling;
                      if (iconDiv) {
                        iconDiv.style.display = 'block';
                        iconDiv.textContent = style.charAt(0); // Show first letter as fallback
                        iconDiv.className = `icon-${style.toLowerCase()}`;
                      }
                    }}
                  />
                  <div style={{display: 'none'}}></div>
                </div>
                <span>{style}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="prompt-section">
          <h2>Additional Prompt (Optional)</h2>
          <textarea
            placeholder="Describe any specific changes you'd like (e.g., 'add more plants', 'lighter colors', 'larger windows')"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={3}
          />
        </div>

        <div className="generate-section">
          <button 
            className={`generate-button ${isLoading ? 'loading' : ''}`}
            onClick={handleGenerate}
            disabled={isLoading || !selectedImage || !selectedStyle}
          >
            {isLoading ? (
              <>
                <div className="spinner"></div>
                <span>Generating your design...</span>
              </>
            ) : (
              'Generate Design'
            )}
          </button>

          <button 
            className="gallery-button"
            onClick={handleGallery}
          >
            View Gallery
          </button>
        </div>

        {generatedDesign && (
          <div className="result-section">
            <h2>Your Design Transformation</h2>
            <div className="before-after-container">
              <BeforeAfterSlider
                firstImage={{ imageUrl: generatedDesign.old_image }}
                secondImage={{ imageUrl: generatedDesign.gen_image }}
                delimiterIcon={<div className="delimiter-icon">↔</div>}
                currentPercentPosition={50}
              />
            </div>
            <div className="design-details">
              <p><strong>Style:</strong> {generatedDesign.style}</p>
              {generatedDesign.prompt && <p><strong>Prompt:</strong> {generatedDesign.prompt}</p>}
            </div>
            <div className="result-actions">
              <button className="action-button download" onClick={handleDownload}>Download</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default Workspace;