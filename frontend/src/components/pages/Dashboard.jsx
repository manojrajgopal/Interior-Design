// src/components/pages/Dashboard.jsx
import React, { useState, useEffect } from 'react';
import Header from '../Header';
import './Dashboard.css';
import BeforeAfterSlider from "react-before-after-slider-component";
import "react-before-after-slider-component/dist/build.css";
import { useNavigate } from 'react-router-dom';

const BackendURL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:5000';

const Dashboard = () => {
  const [designs, setDesigns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [usingMockData, setUsingMockData] = useState(false);
  const [selectedDesign, setSelectedDesign] = useState(null);
  const navigate = useNavigate();
  const [pagination, setPagination] = useState({
    page: 1,
    limit: 10,
    count: 0
  });

  useEffect(() => {
    fetchDesigns();
  }, []);

  const fetchDesigns = async (page = 1, limit = 12) => {
    try {
      setLoading(true);
      setError(null);

      const response = await fetch(
        `${BackendURL}/api/designs?page=${page}&limit=${limit}`,
        {
          method: 'GET',
          headers: { 'Content-Type': 'application/json' },
        }
      );

      if (!response.ok) {
        throw new Error(`Server responded with status: ${response.status}`);
      }

      const data = await response.json();
      setDesigns(data.data);
      setPagination({
        page: data.page,
        limit: data.limit,
        count: data.count
      });
    } catch (err) {
      console.error('Error fetching designs:', err);
      setError('Unable to connect to server.');
      loadMockData();
      setUsingMockData(true);
    } finally {
      setLoading(false);
    }
  };

  const loadMockData = () => {
    const mockDesigns = [
      {
        id: 1,
        style: "Modern",
        prompt: "A modern living room with minimalist furniture and large windows",
        input_image: "https://images.unsplash.com/photo-1540518614846-7eded433c457?w=400&h=300&fit=crop",
        generated_image: "https://images.unsplash.com/photo-1505691938895-1758d7feb511?w=400&h=300&fit=crop",
        created_at: new Date().toISOString()
      },
      {
        id: 2,
        style: "Industrial",
        prompt: "Industrial style loft with exposed brick and metal accents",
        input_image: "https://images.unsplash.com/photo-1493663284031-b7e3aaa4c4b9?w=400&h=300&fit=crop",
        generated_image: "https://images.unsplash.com/photo-1513694203232-719a280e022f?w=400&h=300&fit=crop",
        created_at: new Date().toISOString()
      }
    ];
    
    setDesigns(mockDesigns);
    setPagination({
      page: 1,
      limit: 12,
      count: mockDesigns.length
    });
  };

  const handleGenerateNew = () => {
    navigate('/workspace');
  };

  const Nav3DDesign = () => {
    window.open("http://localhost:3000", "_blank");
  };

  const handleDesignClick = (design) => {
    setSelectedDesign(design);
  };

  const handleCloseModal = () => {
    setSelectedDesign(null);
  };

  const handleDownload = (imageUrl) => {
    if (imageUrl.startsWith('data:image/')) {
      const link = document.createElement('a');
      link.href = imageUrl;
      link.download = 'interior-design.jpg';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } else {
      const a = document.createElement('a');
      a.href = imageUrl;
      a.download = 'interior-design.jpg';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  };

  if (loading) {
    return (
      <div className="dashboard-container">
        <Header />
        <div className="loading-container">
          <div className="spinner"></div>
          <p>Loading your designs...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="dashboard-container">
      <Header />
      
      <div className="dashboard-content">
        {designs.length === 0 ? (
          <div className="empty-state">
            <div className="empty-image-container">
              <img 
                src="https://images.unsplash.com/photo-1540518614846-7eded433c457?w=400&h=300&fit=crop" 
                alt="Interior design example" 
                className="empty-state-image"
              />
              <div className="image-overlay">
                <h2>Transform Your Space</h2>
                <p>Generate stunning interior designs with AI</p>
              </div>
            </div>
            <button className="generate-button-large" onClick={handleGenerateNew}>
              + Generate
            </button>
          </div>
        ) : (
          <>
            <div className="dashboard-header">
              <h1>Your Design Projects</h1>
              <div className="header-actions">
                <button className="generate-button" onClick={Nav3DDesign}>
                  Create 3D Design
                </button>
                <button className="generate-button" onClick={handleGenerateNew}>
                  + New Design
                </button>
              </div>
            </div>
            
            {error && (
              <div className="api-error-banner">
                <span>{error}</span>
                <button onClick={() => setError(null)}>Dismiss</button>
                {usingMockData && (
                  <button onClick={fetchDesigns} className="retry-button">
                    Retry Connection
                  </button>
                )}
              </div>
            )}
            
            <div className="designs-grid">
              {designs.map((design) => (
                <DesignCard 
                  key={design.id} 
                  design={design} 
                  onClick={() => handleDesignClick(design)}
                />
              ))}
            </div>
            
            <div className="pagination-controls">
              <button 
                disabled={pagination.page === 1} 
                onClick={() => fetchDesigns(pagination.page - 1)}
              >
                Previous
              </button>

              <span>Page {pagination.page}</span>

              <button 
                disabled={designs.length < pagination.limit} 
                onClick={() => fetchDesigns(pagination.page + 1)}
              >
                Next
              </button>
            </div>
          </>
        )}
      </div>

      {selectedDesign && (
        <DesignModal 
          design={selectedDesign} 
          onClose={handleCloseModal}
          onDownload={handleDownload}
        />
      )}
    </div>
  );
};

const DesignCard = ({ design, onClick }) => {
  const inputImageUrl = design.input_image.startsWith('/9j/') 
    ? `data:image/jpeg;base64,${design.input_image}`
    : design.input_image;
  
  const generatedImageUrl = design.generated_image.startsWith('/9j/') 
    ? `data:image/jpeg;base64,${design.generated_image}`
    : design.generated_image;

  return (
    <div className="design-card" onClick={onClick}>
      <div className="card-header">
        <span className="design-style">{design.style}</span>
        <span className="design-date">{new Date(design.created_at).toLocaleDateString()}</span>
      </div>
      
      <div className="before-after-container">
        <BeforeAfterSlider
          firstImage={{ 
            imageUrl: inputImageUrl,
            alt: "Original design"
          }}
          secondImage={{ 
            imageUrl: generatedImageUrl,
            alt: "Generated design"
          }}
          delimiterIcon={<div className="delimiter-icon">↔</div>}
          currentPercentPosition={50}
        />
      </div>
      
      <div className="card-footer">
        <p className="design-prompt">
          {design.prompt || `A beautiful ${design.style} interior design`}
        </p>
      </div>
    </div>
  );
};

const DesignModal = ({ design, onClose, onDownload }) => {
  const inputImageUrl = design.input_image.startsWith('/9j/') 
    ? `data:image/jpeg;base64,${design.input_image}`
    : design.input_image;
  
  const generatedImageUrl = design.generated_image.startsWith('/9j/') 
    ? `data:image/jpeg;base64,${design.generated_image}`
    : design.generated_image;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose}>×</button>
        
        <div className="modal-header">
          <h2>{design.style} Design</h2>
          <button 
            className="download-button"
            onClick={() => onDownload(generatedImageUrl)}
          >
            Download Generated Image
          </button>
        </div>
        
        <div className="modal-image-container">
          <div className="modal-comparison-slider">
            <BeforeAfterSlider
              firstImage={{ 
                imageUrl: inputImageUrl,
                alt: "Original design"
              }}
              secondImage={{ 
                imageUrl: generatedImageUrl,
                alt: "Generated design"
              }}
              delimiterIcon={<div className="delimiter-icon">↔</div>}
              currentPercentPosition={50}
            />
          </div>
        </div>
        
        <div className="modal-prompt">
          <p>{design.prompt || `A beautiful ${design.style} interior design`}</p>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;