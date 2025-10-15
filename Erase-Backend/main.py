import io
import base64
import torch
import numpy as np
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image, ImageFilter, ImageEnhance
import yaml
from omegaconf import OmegaConf

from sam_segment import build_sam_model
from lama_inpaint import build_lama_model
from stable_diffusion_inpaint import build_sd_model, fill_img_with_sd, replace_img_with_sd
from utils.utils import dilate_mask

app = FastAPI(title="Image Inpainting API")

# CORS middleware to allow React frontend to communicate
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pre-loaded models (initialize once)
sam_model = None
lama_model = None
lama_config = None
sd_model = None

# Configuration (set your paths here)
SAM_MODEL_TYPE = "vit_h"
SAM_CKPT_PATH = "./models/sam_vit_h_4b8939.pth"
LAMA_CONFIG_PATH = "./lama/configs/prediction/default.yaml"
LAMA_CKPT_PATH = "./models/big-lama"
SD_CKPT_PATH = "./models/stable-diffusion-2-inpainting"
DILATE_KERNEL_SIZE = 15
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

def resize_image_if_large(image_np, max_size=1500):
    """Resize image if larger than max_size while maintaining aspect ratio"""
    h, w = image_np.shape[:2]
    
    if max(h, w) <= max_size:
        return image_np, 1.0
    
    # Calculate scaling factor
    scale_factor = max_size / max(h, w)
    new_width = int(w * scale_factor)
    new_height = int(h * scale_factor)
    
    # Resize using PIL for better quality
    img_pil = Image.fromarray(image_np)
    img_resized = img_pil.resize((new_width, new_height), Image.LANCZOS)
    
    return np.array(img_resized), scale_factor

def enhance_image_quality(image_np, original_scale_factor):
    """Enhance image quality and size for better output"""
    h, w = image_np.shape[:2]
    
    # If image was scaled down, scale it back up with enhancement
    if original_scale_factor < 1.0:
        # Calculate original dimensions
        original_width = int(w / original_scale_factor)
        original_height = int(h / original_scale_factor)
        
        # Use high-quality upscaling
        img_pil = Image.fromarray(image_np)
        img_enhanced = img_pil.resize((original_width, original_height), Image.LANCZOS)
        
        # Apply sharpening for clarity
        img_enhanced = img_enhanced.filter(ImageFilter.SHARPEN)
        
        # Enhance contrast
        enhancer = ImageEnhance.Contrast(img_enhanced)
        img_enhanced = enhancer.enhance(1.1)
        
        return np.array(img_enhanced)
    
    return image_np

def parse_coordinates(point_coords, point_labels, scale_factor=1.0):
    """Parse coordinates and labels with optional scaling"""
    coords_list = []
    labels_list = []
    
    coords_pairs = point_coords.split(';')
    labels = point_labels.split(',')
    
    for i, coord_pair in enumerate(coords_pairs):
        if coord_pair:
            x, y = map(float, coord_pair.split(','))
            # Scale coordinates if image was resized
            if scale_factor < 1.0:
                x = x * scale_factor
                y = y * scale_factor
            coords_list.append([x, y])
            if i < len(labels):
                labels_list.append(int(labels[i]))
    
    return coords_list, labels_list

def predict_mask_with_sam(img_np, coords_list, labels_list):
    """Predict mask using SAM model"""
    sam_model.set_image(img_np)
    masks, scores, logits = sam_model.predict(
        point_coords=np.array(coords_list),
        point_labels=np.array(labels_list),
        multimask_output=True,
    )
    masks = masks.astype(np.uint8) * 255
    
    # Dilate mask if needed
    if DILATE_KERNEL_SIZE is not None:
        masks = [dilate_mask(mask, DILATE_KERNEL_SIZE) for mask in masks]
    
    return masks

@app.on_event("startup")
async def startup_event():
    """Initialize models on startup"""
    global sam_model, lama_model, lama_config, sd_model
    
    # Build SAM model
    sam_model = build_sam_model(SAM_MODEL_TYPE, SAM_CKPT_PATH, DEVICE)
    
    # Build LaMa model and load config
    lama_config = OmegaConf.load(LAMA_CONFIG_PATH)
    lama_config.model.path = LAMA_CKPT_PATH
    lama_model = build_lama_model(LAMA_CONFIG_PATH, LAMA_CKPT_PATH, DEVICE)
    
    # Build Stable Diffusion model
    try:
        sd_model = build_sd_model(SD_CKPT_PATH, DEVICE)
        print("Stable Diffusion model loaded successfully")
    except Exception as e:
        print(f"Failed to load Stable Diffusion model: {e}")
        sd_model = None

@app.post("/api/inpaint")
async def inpaint_image(
    image: UploadFile = File(...),
    point_coords: str = Form(...),  # Format: "x1,y1;x2,y2;..."
    point_labels: str = Form(...)   # Format: "1,0,1,..."
):
    try:
        # Read and process image
        image_data = await image.read()
        img_pil = Image.open(io.BytesIO(image_data)).convert("RGB")
        img_np = np.array(img_pil)
        
        # Resize if image is larger than 1500px on any side
        img_np, scale_factor = resize_image_if_large(img_np, max_size=1500)
        
        # Parse coordinates and labels
        coords_list, labels_list = parse_coordinates(point_coords, point_labels, scale_factor)
        
        if not coords_list:
            return JSONResponse(
                status_code=400,
                content={"error": "No valid coordinates provided"}
            )
        
        # Predict masks with SAM
        masks = predict_mask_with_sam(img_np, coords_list, labels_list)
        
        # Use the first mask for inpainting
        if len(masks) > 0:
            if len(masks) > 1:
                mask = masks[1]
                print("mask is second")
            else:
                print("mask is first")
                mask = masks[0]
            
            # Inpaint with LaMa
            img_inpainted = inpaint_img_with_builded_lama(
                lama_model,
                img_np,
                mask,
                lama_config,
                device=DEVICE
            )
            
            # Enhance image quality and restore original size
            img_inpainted = enhance_image_quality(img_inpainted, scale_factor)
            
            # Convert result to base64
            img_pil_result = Image.fromarray(img_inpainted)
            buffered = io.BytesIO()
            img_pil_result.save(buffered, format="PNG", optimize=True)
            img_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            return {
                "status": "success",
                "image": f"data:image/png;base64,{img_base64}",
                "message": f"Inpainting completed with {len(coords_list)} points"
            }
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "No masks generated"}
            )
            
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Processing failed: {str(e)}"}
        )

@app.post("/api/fill")
async def fill_image(
    image: UploadFile = File(...),
    point_coords: str = Form(...),
    point_labels: str = Form(...),
    text_prompt: str = Form(...)
):
    """Fill masked area with content based on text prompt using Stable Diffusion"""
    try:
        if sd_model is None:
            return JSONResponse(
                status_code=500,
                content={"error": "Stable Diffusion model not available"}
            )
        
        # Read and process image
        image_data = await image.read()
        img_pil = Image.open(io.BytesIO(image_data)).convert("RGB")
        img_np = np.array(img_pil)
        
        # Resize if image is larger than 1500px on any side
        img_np, scale_factor = resize_image_if_large(img_np, max_size=1500)
        
        # Parse coordinates and labels
        coords_list, labels_list = parse_coordinates(point_coords, point_labels, scale_factor)
        
        if not coords_list:
            return JSONResponse(
                status_code=400,
                content={"error": "No valid coordinates provided"}
            )
        
        # Predict masks with SAM
        masks = predict_mask_with_sam(img_np, coords_list, labels_list)
        
        # Use the first mask for filling
        if len(masks) > 0:
            mask = masks[0]  # Use first mask for Stable Diffusion
            
            # Fill with Stable Diffusion
            img_filled = fill_img_with_sd(
                img_np, 
                mask, 
                text_prompt, 
                device=DEVICE
            )
            
            # Enhance image quality and restore original size
            img_filled = enhance_image_quality(img_filled, scale_factor)
            
            # Convert result to base64
            img_pil_result = Image.fromarray(img_filled)
            buffered = io.BytesIO()
            img_pil_result.save(buffered, format="PNG", optimize=True)
            img_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            return {
                "status": "success",
                "image": f"data:image/png;base64,{img_base64}",
                "message": f"Fill completed with prompt: {text_prompt}"
            }
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "No masks generated"}
            )
            
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Fill processing failed: {str(e)}"}
        )

@app.post("/api/replace")
async def replace_image(
    image: UploadFile = File(...),
    point_coords: str = Form(...),
    point_labels: str = Form(...),
    text_prompt: str = Form(...)
):
    """Replace masked object with content based on text prompt using Stable Diffusion"""
    try:
        if sd_model is None:
            return JSONResponse(
                status_code=500,
                content={"error": "Stable Diffusion model not available"}
            )
        
        # Read and process image
        image_data = await image.read()
        img_pil = Image.open(io.BytesIO(image_data)).convert("RGB")
        img_np = np.array(img_pil)
        
        # Resize if image is larger than 1500px on any side
        img_np, scale_factor = resize_image_if_large(img_np, max_size=1500)
        
        # Parse coordinates and labels
        coords_list, labels_list = parse_coordinates(point_coords, point_labels, scale_factor)
        
        if not coords_list:
            return JSONResponse(
                status_code=400,
                content={"error": "No valid coordinates provided"}
            )
        
        # Predict masks with SAM
        masks = predict_mask_with_sam(img_np, coords_list, labels_list)
        
        # Use the first mask for replacement
        if len(masks) > 0:
            mask = masks[0]  # Use first mask for Stable Diffusion
            
            # Replace with Stable Diffusion
            img_replaced = replace_img_with_sd(
                img_np, 
                mask, 
                text_prompt, 
                device=DEVICE
            )
            
            # Enhance image quality and restore original size
            img_replaced = enhance_image_quality(img_replaced, scale_factor)
            
            # Convert result to base64
            img_pil_result = Image.fromarray(img_replaced)
            buffered = io.BytesIO()
            img_pil_result.save(buffered, format="PNG", optimize=True)
            img_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            return {
                "status": "success",
                "image": f"data:image/png;base64,{img_base64}",
                "message": f"Replace completed with prompt: {text_prompt}"
            }
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "No masks generated"}
            )
            
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Replace processing failed: {str(e)}"}
        )

@app.get("/")
async def root():
    return {"message": "Image Inpainting API is running"}

@app.get("/health")
async def health_check():
    models_loaded = {
        "sam": sam_model is not None,
        "lama": lama_model is not None,
        "stable_diffusion": sd_model is not None
    }
    return {"status": "healthy", "device": DEVICE, "models_loaded": models_loaded}

# Helper function for inpainting with pre-built model (maintaining your exact functionality)
@torch.no_grad()
def inpaint_img_with_builded_lama(
        model,
        img: np.ndarray,
        mask: np.ndarray,
        config_p,
        mod=8,
        device="cuda"
):
    from lama_inpaint import pad_tensor_to_modulo, move_to_device
    
    assert len(mask.shape) == 2
    if np.max(mask) == 1:
        mask = mask * 255
    img = torch.from_numpy(img).float().div(255.)
    mask = torch.from_numpy(mask).float()

    batch = {}
    batch['image'] = img.permute(2, 0, 1).unsqueeze(0)
    batch['mask'] = mask[None, None]
    unpad_to_size = [batch['image'].shape[2], batch['image'].shape[3]]
    batch['image'] = pad_tensor_to_modulo(batch['image'], mod)
    batch['mask'] = pad_tensor_to_modulo(batch['mask'], mod)
    batch = move_to_device(batch, device)
    batch['mask'] = (batch['mask'] > 0) * 1

    batch = model(batch)
    cur_res = batch["inpainted"][0].permute(1, 2, 0)
    cur_res = cur_res.detach().cpu().numpy()

    if unpad_to_size is not None:
        orig_height, orig_width = unpad_to_size
        cur_res = cur_res[:orig_height, :orig_width]

    cur_res = np.clip(cur_res * 255, 0, 255).astype('uint8')
    return cur_res

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8012)