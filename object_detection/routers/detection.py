import cv2
import numpy as np
from ultralytics import YOLO
import torch
from fastapi import APIRouter, UploadFile, File, HTTPException
import io
from models.detection_models import DetectionResponse

router = APIRouter(prefix="/api/detection", tags=["object_detection"])

# Load model once at startup
device = 'cuda' if torch.cuda.is_available() else 'cpu'
print(f"Using device: {device}")

try:
    model = YOLO('yolov8n.pt')
    model.to(device)
    print("YOLOv8 model loaded successfully!")
except Exception as e:
    print(f"Error loading model: {e}")
    model = None

@router.post("/detect-centers", response_model=DetectionResponse)
async def detect_objects_center_points(file: UploadFile = File(...)):
    """
    Detect objects in an uploaded image and return their center points using YOLOv8.
    """
    if model is None:
        return DetectionResponse(
            success=False,
            center_points=[],
            total_objects=0,
            message="Model not loaded",
            error="YOLO model failed to load"
        )
    
    # Validate file type
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        # Read image file
        contents = await file.read()
        
        # Convert to OpenCV format
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is None:
            return DetectionResponse(
                success=False,
                center_points=[],
                total_objects=0,
                message="Could not decode image",
                error="Invalid image file"
            )
        
        original_image = image.copy()
        print(f"Image loaded successfully! Dimensions: {image.shape}")
        
        # Perform object detection
        print("Running object detection...")
        results = model(image)
        
        # Extract detection results
        detections = results[0]
        
        # Get bounding boxes, confidence scores, and class IDs
        boxes = detections.boxes.xyxy.cpu().numpy()  # Bounding boxes in [x1, y1, x2, y2] format
        confidences = detections.boxes.conf.cpu().numpy()  # Confidence scores
        class_ids = detections.boxes.cls.cpu().numpy().astype(int)  # Class IDs
        
        print(f"Total detections found: {len(boxes)}")
        
        # Process each detection
        center_points = []
        for i, (box, confidence, class_id) in enumerate(zip(boxes, confidences, class_ids)):
            # Extract bounding box coordinates
            x1, y1, x2, y2 = box
            
            # Calculate center point
            center_x = int((x1 + x2) / 2)
            center_y = int((y1 + y2) / 2)
            
            # Store center point
            center_points.append((center_x, center_y))
            
            # Print debugging information (same as original)
            print(f"Detection {i+1}: Center at ({center_x}, {center_y}), "
                  f"Confidence: {confidence:.3f}, Class: {class_id}")
        
        # Print summary (same as original)
        print(f"\nSummary: Found {len(center_points)} objects with center points:")
        for i, (cx, cy) in enumerate(center_points):
            print(f"  Object {i+1}: ({cx}, {cy})")
        
        return DetectionResponse(
            success=True,
            center_points=center_points,
            total_objects=len(center_points),
            message=f"Successfully detected {len(center_points)} objects",
            error=None
        )
        
    except Exception as e:
        print(f"Error: {e}")
        return DetectionResponse(
            success=False,
            center_points=[],
            total_objects=0,
            message="Detection failed",
            error=str(e)
        )

# Health check endpoint
@router.get("/health")
async def health_check():
    """Check if the detection service is healthy"""
    return {
        "status": "healthy",
        "device": device,
        "model_loaded": model is not None
    }