import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import './Erase.css';

const Backend_URL = process.env.REACT_APP_ERASE_BACKEND_URL;

const Erase = () => {
  const [originalImage, setOriginalImage] = useState(null);
  const [processedImage, setProcessedImage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [points, setPoints] = useState([]);
  const [imageSize, setImageSize] = useState({ width: 0, height: 0 });
  const [activeTab, setActiveTab] = useState('upload');
  const [isProcessing, setIsProcessing] = useState(false);
  const fileInputRef = useRef(null);
  const imageRef = useRef(null);
  const navigate = useNavigate();

  const downloadImage = () => {
    if (!processedImage) return;

    if (processedImage.startsWith('data:image')) {
      const link = document.createElement('a');
      link.href = processedImage;
      link.download = 'processed.png';
      link.click();
    } else {
      const link = document.createElement('a');
      link.href = processedImage;
      link.download = 'processed.png';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    }
  };

  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('animate-in');
        }
      });
    });

    document.querySelectorAll('.feature-card, .step-card, .stats-item').forEach(el => {
      observer.observe(el);
    });

    return () => observer.disconnect();
  }, []);

  const handleImageUpload = (event) => {
    const file = event.target.files[0];
    if (file) {
      setIsProcessing(true);
      setTimeout(() => {
        const reader = new FileReader();
        reader.onload = (e) => {
          const img = new Image();
          img.onload = () => {
            setImageSize({ width: img.width, height: img.height });
            setOriginalImage(e.target.result);
            setProcessedImage(null);
            setPoints([]);
            setError('');
            setIsProcessing(false);
            setActiveTab('edit');
          };
          img.src = e.target.result;
        };
        reader.readAsDataURL(file);
      }, 1500);
    }
  };

  const handleImageClick = (event) => {
    if (!originalImage) return;

    const rect = event.currentTarget.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    
    const scaleX = imageSize.width / rect.width;
    const scaleY = imageSize.height / rect.height;
    const originalX = Math.round(x * scaleX);
    const originalY = Math.round(y * scaleY);

    const newPoint = { x: originalX, y: originalY, label: 1 };
    setPoints([...points, newPoint]);
  };

  const removePoint = (index) => {
    const newPoints = points.filter((_, i) => i !== index);
    setPoints(newPoints);
  };

  const clearPoints = () => {
    setPoints([]);
  };

  const processImage = async () => {
    if (!originalImage || points.length === 0) {
      setError('Please upload an image and select at least one point');
      return;
    }

    setLoading(true);
    setError('');

    try {
      const response = await fetch(originalImage);
      const blob = await response.blob();

      const formData = new FormData();
      formData.append('image', blob, 'image.png');
      
      const coordsString = points.map(point => `${point.x},${point.y}`).join(';');
      formData.append('point_coords', coordsString);
      
      const labelsString = points.map(point => point.label).join(',');
      formData.append('point_labels', labelsString);

      const apiResponse = await fetch(`${Backend_URL}/api/inpaint`, {
        method: 'POST',
        body: formData,
      });

      const result = await apiResponse.json();

      if (apiResponse.ok) {
        setProcessedImage(result.image);
        setActiveTab('result');
      } else {
        setError(result.error || 'Processing failed');
      }
    } catch (err) {
      setError('Network error: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const resetAll = () => {
    setOriginalImage(null);
    setProcessedImage(null);
    setPoints([]);
    setError('');
    setActiveTab('upload');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const navigateTo3D = () => {
    navigate('/');
  };

  const navigateToImageGen = () => {
    navigate('/workspace');
  };

  return (
    <div className="erase-container">
      <nav className="main-nav">
        <div className="nav-brand">
          <span className="brand-text">Decora</span>
        </div>
        <div className="nav-buttons">
          <button className="nav-btn" onClick={navigateTo3D}>
            <span className="btn-icon">🌐</span>
            3D Visualization
          </button>
          <button className="nav-btn" onClick={navigateToImageGen}>
            <span className="btn-icon">✨</span>
            Creative Workspace
          </button>
        </div>
      </nav>

      <section className="hero-section">
        <div className="hero-content">
          <h1 className="hero-title">
            Intelligent Object <span className="highlight">Removal</span>
          </h1>
          <p className="hero-subtitle">
            Remove unwanted objects from your images with AI-powered precision. 
            Simply click on objects to make them disappear seamlessly.
          </p>
        </div>
        <div className="hero-graphics">
          <div className="floating-card card-1">
            <div className="card-content">Before</div>
          </div>
          <div className="floating-card card-2">
            <div className="card-content">After</div>
          </div>
          <div className="floating-card card-3">
            <div className="card-content">AI Magic</div>
          </div>
        </div>
      </section>

      <section className="main-content">
        <div className="content-wrapper">
          <div className="stats-bar">
            <div className="stats-item">
              <div className="stats-number">99.7%</div>
              <div className="stats-label">Accuracy</div>
            </div>
            <div className="stats-item">
              <div className="stats-number">2.3s</div>
              <div className="stats-label">Avg. Processing</div>
            </div>
            <div className="stats-item">
              <div className="stats-number">50K+</div>
              <div className="stats-label">Images Processed</div>
            </div>
          </div>

          <div className={`upload-section ${activeTab === 'upload' ? 'active' : ''}`}>
            <div className="upload-card">
              <div className="upload-icon">📁</div>
              <h3>Upload Your Image</h3>
              <p>Supported formats: JPG, PNG, WEBP (Max 10MB)</p>
              <input
                type="file"
                accept="image/*"
                onChange={handleImageUpload}
                ref={fileInputRef}
                className="file-input"
              />
              <div 
                className={`upload-area`}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                    handleImageUpload({ target: { files: e.dataTransfer.files } });
                  }
                }}
              >
                <div className={`upload-placeholder ${isProcessing ? 'processing' : ''}`}>
                  {isProcessing ? (
                    <div className="processing-animation">
                      <div className="spinner"></div>
                      <p>Analyzing image...</p>
                    </div>
                  ) : (
                    <>
                      <div className="upload-icon-large">⬆️</div>
                      <p>Drag & drop or click to upload</p>
                    </>
                  )}
                </div>
              </div>
            </div>
          </div>

          {originalImage && (
            <div className={`edit-section ${activeTab === 'edit' ? 'active' : ''}`}>
              <div className="edit-header">
                <h3>Mark Objects to Remove</h3>
                <p>Click on unwanted objects to mark them for removal</p>
              </div>
              
              <div className="image-comparison">
                <div className="image-container">
                  <div className="image-wrapper">
                    <img
                      ref={imageRef}
                      src={originalImage}
                      onClick={handleImageClick}
                      className="edit-image"
                      alt="Original"
                    />
                    {points.map((point, index) => {
                      const rect = imageRef.current?.getBoundingClientRect();
                      const scaleX = rect ? rect.width / imageSize.width : 1;
                      const scaleY = rect ? rect.height / imageSize.height : 1;
                      
                      return (
                        <div
                          key={index}
                          className="point-marker"
                          style={{
                            left: point.x * scaleX - 8,
                            top: point.y * scaleY - 8,
                          }}
                          onClick={(e) => {
                            e.stopPropagation();
                            removePoint(index);
                          }}
                          title={`Click to remove (${point.x}, ${point.y})`}
                        >
                          <div className="point-pulse"></div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>

              {points.length > 0 && (
                <div className="points-panel">
                  <div className="points-header">
                    <h4>Selected Points ({points.length})</h4>
                    <button onClick={clearPoints} className="clear-btn">
                      Clear All
                    </button>
                  </div>
                  <div className="points-list">
                    {points.map((point, index) => (
                      <div key={index} className="point-item">
                        <span className="point-coords">({point.x}, {point.y})</span>
                        <button 
                          onClick={() => removePoint(index)}
                          className="point-remove"
                        >
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="action-buttons">
                <button onClick={resetAll} className="secondary-btn">
                  Start Over
                </button>
                <button 
                  onClick={processImage} 
                  disabled={loading || points.length === 0}
                  className={`primary-btn ${loading ? 'loading' : ''}`}
                >
                  {loading ? (
                    <>
                      <div className="btn-spinner"></div>
                      Processing...
                    </>
                  ) : (
                    'Remove Objects'
                  )}
                </button>
              </div>
            </div>
          )}

          {processedImage && (
            <div className={`result-section ${activeTab === 'result' ? 'active' : ''}`}>
              <div className="result-header">
                <h3>Object Removal Complete</h3>
                <p>Your image has been processed successfully</p>
              </div>
              
              <div className="comparison-container">
                <div className="comparison-item">
                  <h4>Original</h4>
                  <img src={originalImage} alt="Original" className="result-image" />
                </div>
                <div className="comparison-item">
                  <h4>Processed</h4>
                  <img src={processedImage} alt="Processed" className="result-image" />
                </div>
              </div>

              <div className="result-actions">
                <button onClick={resetAll} className="secondary-btn">
                  Process Another Image
                </button>
                <button className="primary-btn" onClick={downloadImage}>
                  Download Result
                </button>
              </div>
            </div>
          )}
        </div>
      </section>

      <section className="features-section">
        <div className="section-header">
          <h2>Why Choose Our AI Tool?</h2>
          <p>Experience the next generation of image editing</p>
        </div>
        <div className="features-grid">
          <div className="feature-card">
            <div className="feature-icon">⚡</div>
            <h4>Lightning Fast</h4>
            <p>Process images in seconds with our optimized AI algorithms</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon">🎯</div>
            <h4>Pixel Perfect</h4>
            <p>Precise object removal without affecting surrounding areas</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon">🛡️</div>
            <h4>Secure & Private</h4>
            <p>Your images are processed securely and never stored</p>
          </div>
        </div>
      </section>

      <section className="how-it-works">
        <div className="section-header">
          <h2>How It Works</h2>
          <p>Three simple steps to perfect images</p>
        </div>
        <div className="steps-container">
          <div className="step-card">
            <div className="step-number">01</div>
            <h4>Upload Image</h4>
            <p>Select your image from your device or drag and drop</p>
          </div>
          <div className="step-card">
            <div className="step-number">02</div>
            <h4>Mark Objects</h4>
            <p>Click on unwanted objects to mark them for removal</p>
          </div>
          <div className="step-card">
            <div className="step-number">03</div>
            <h4>Download Result</h4>
            <p>Get your perfectly edited image in seconds</p>
          </div>
        </div>
      </section>

      <footer className="main-footer">
        <div className="footer-content">
          <p>&copy; 2024 Decora. All rights reserved.</p>
          <div className="footer-links">
            <a href="#">Privacy Policy</a>
            <a href="#">Terms of Service</a>
            <a href="#">Contact Us</a>
          </div>
        </div>
      </footer>

      {error && (
        <div className="error-toast">
          <div className="toast-content">
            <span className="toast-icon">⚠️</span>
            {error}
            <button onClick={() => setError('')} className="toast-close">×</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Erase;