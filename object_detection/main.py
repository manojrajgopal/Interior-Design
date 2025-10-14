from fastapi import FastAPI
from routers.detection import router as detection_router

app = FastAPI(
    title="Object Detection API",
    description="API for object detection and center point calculation using YOLOv8",
    version="1.0.0"
)

# Include routers
app.include_router(detection_router)

@app.get("/")
async def root():
    return {
        "message": "Object Detection API", 
        "endpoints": {
            "detection": "/api/detection/detect-centers",
            "health": "/api/detection/health"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)