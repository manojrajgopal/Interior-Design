import os
import cv2
import torch
import numpy as np
from PIL import Image
import time
import io
import base64
from flask import Flask, request, jsonify, send_file
from diffusers import (
    StableDiffusionControlNetPipeline,
    ControlNetModel,
    StableDiffusionInpaintPipeline,
    UniPCMultistepScheduler
)
from transformers import pipeline
from dotenv import load_dotenv
import pymongo
from bson import ObjectId
from datetime import datetime
import matplotlib.pyplot as plt
import threading
from queue import Queue
import requests

load_dotenv()

app = Flask(__name__)

# MongoDB connection setup
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/interior_design")
client = pymongo.MongoClient(MONGODB_URI)
db = client.get_database(os.getenv("DB_Name", "interior_design"))
designs_collection = db.designs

# Check for GPU availability - CPU task
device = "cuda" if torch.cuda.is_available() else "cpu"
torch_dtype = torch.float16 if device == "cuda" else torch.float32
print(f"Using device: {device}, dtype: {torch_dtype}")

# Global variables for models
controlnet_mlsd = None
controlnet_depth = None
controlnet_seg = None
pipe = None
inpainting_pipe = None
depth_estimator = None

# Add after your model global variables
request_queue = Queue()
processing_lock = threading.Lock()
current_task = None

# Style presets - CPU data
STYLE_PRESETS = {
    "Modern": "modern interior, sleek, clean lines, minimalist, contemporary design, high-end furniture, open space, natural light",
    "Industrial": "industrial interior, exposed brick, metal fixtures, warehouse style, urban loft, concrete floors, vintage furniture",
    "Bohemian": "bohemian interior, eclectic, vibrant colors, patterns, plants, cozy textiles, macrame, tapestries, layered rugs",
    "Traditional": "traditional interior, classic furniture, rich woods, elegant details, formal, ornate moldings, chandeliers",
    "Rustic": "rustic interior, natural materials, wood beams, stone, cozy cabin feel, farmhouse style, reclaimed wood",
    "Minimalist": "minimalist interior, simple, clutter-free, neutral colors, functional furniture, clean spaces, monochromatic",
    "Coastal": "coastal interior, beachy, light colors, nautical elements, relaxed atmosphere, sea colors, wicker furniture",
    "Scandinavian": "scandinavian interior, light woods, hygge, functional, clean design, pastel colors, cozy textiles"
}

# Furniture keywords - CPU data
FURNITURE_KEYWORDS = {
    "Modern": "modular sofa, glass table, designer chairs, minimalist lighting, sleek cabinets",
    "Industrial": "metal shelving, reclaimed wood table, factory lighting, industrial stools, wire baskets",
    "Bohemian": "floor pillows, vintage rug, hanging plants, mosaic table, embroidered textiles",
    "Traditional": "wingback chair, mahogany table, crystal chandelier, Persian rug, velvet sofa",
    "Rustic": "wooden dining table, rocking chair, stone fireplace, farmhouse sink, barn doors",
    "Minimalist": "platform bed, floating shelves, simple desk, unobtrusive storage, clean-lined furniture",
    "Coastal": "wicker chair, driftwood decor, nautical lighting, blue and white palette, seashell accents",
    "Scandinavian": "light wood furniture, sheepskin rug, simple pendant lights, functional storage, pale colors"
}

def load_models():
    """Load all required models - GPU if available, else CPU"""
    global controlnet_mlsd, controlnet_depth, controlnet_seg, pipe, inpainting_pipe, depth_estimator
    
    print("Loading models... This may take several minutes.")
    
    try:
        # Load ControlNet models on GPU if available
        controlnet_mlsd = ControlNetModel.from_pretrained(
            "./models/sd-controlnet-mlsd/models--lllyasviel--sd-controlnet-mlsd/snapshots/456fc1af4dc8f7d5fa6c949c5040d3828a24e3ad", 
            torch_dtype=torch_dtype
        ).to(device)
        
        controlnet_depth = ControlNetModel.from_pretrained(
            "./models/sd-controlnet-depth/models--lllyasviel--sd-controlnet-depth/snapshots/35e42a3ea49845b3c76f202f145f257b9fb1b7d4",
            torch_dtype=torch_dtype
        ).to(device)
        
        controlnet_seg = ControlNetModel.from_pretrained(
            "./models/sd-controlnet-seg/models--lllyasviel--sd-controlnet-seg/snapshots/ecdcb5645b5099c9a7500a504fb9ab3f743c4d96",
            torch_dtype=torch_dtype
        ).to(device)
        
        # Load main pipeline on GPU if available
        pipe = StableDiffusionControlNetPipeline.from_pretrained(
            "./models/Realistic_Vision_V3.0/models--SG161222--Realistic_Vision_V3.0_VAE/snapshots/74923bd9d4ca21350afe558823115decd9803685",
            controlnet=[controlnet_mlsd, controlnet_depth, controlnet_seg],
            torch_dtype=torch_dtype,
            safety_checker=None,
            requires_safety_checker=False
        ).to(device)
        
        # Load inpainting pipeline on GPU if available
        inpainting_pipe = StableDiffusionInpaintPipeline.from_single_file(
            "./models/Realistic_Vision_V3.0/models--SG161222--Realistic_Vision_V3.0_VAE/snapshots/74923bd9d4ca21350afe558823115decd9803685/Realistic_Vision_V3.0-inpainting.safetensors",
            torch_dtype=torch_dtype,
            safety_checker=None,
            requires_safety_checker=False
        ).to(device)
        
        # Load depth estimator with GPU support if available
        depth_estimator = pipeline(
            "depth-estimation",
            model="./models/dpt-large/models--Intel--dpt-large/snapshots/bc15f29aa3a80d532f2ed650b5e16ac48d8958f9",
            device=0 if device == "cuda" else -1
        )
        
        # Set schedulers for better performance
        pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config)
        inpainting_pipe.scheduler = UniPCMultistepScheduler.from_config(inpainting_pipe.scheduler.config)
        
        # Enable memory optimizations if using CUDA
        if device == "cuda":
            try:
                # GPU memory optimization
                pipe.enable_xformers_memory_efficient_attention()
                inpainting_pipe.enable_xformers_memory_efficient_attention()
                print("XFormers enabled for memory efficiency")
            except:
                print("XFormers not available, using default attention")
            
            # Clear GPU cache
            torch.cuda.empty_cache()
        
        print("All models loaded successfully!")
        
    except Exception as e:
        print(f"Error loading models: {e}")
        # Fallback to CPU if GPU fails
        if "CUDA" in str(e) or "memory" in str(e).lower():
            print("Falling back to CPU due to GPU error")
            # Update globals directly
            globals()["device"] = "cpu"
            globals()["torch_dtype"] = torch.float32
            # Retry loading on CPU
            load_models()
        else:
            raise e

def preprocess_image(input_image, max_size):
    """Preprocess the input image - CPU task"""
    # Convert to PIL if needed
    if isinstance(input_image, np.ndarray):
        # Convert BGR to RGB if needed
        if input_image.shape[2] == 3:
            input_image = cv2.cvtColor(input_image, cv2.COLOR_BGR2RGB)
        input_image = Image.fromarray(input_image)
    
    # Convert to RGB if not already
    if input_image.mode != 'RGB':
        input_image = input_image.convert('RGB')
    
    # Resize to optimal size for processing (multiple of 64 for better performance)
    width, height = input_image.size
    max_size = max_size

    print(max_size)
    
    if width > max_size or height > max_size:
        ratio = min(max_size/width, max_size/height)
        new_width = int(width * ratio)
        new_height = int(height * ratio)
        # Ensure dimensions are multiples of 64 for optimal performance
        new_width = (new_width // 64) * 64
        new_height = (new_height // 64) * 64
        input_image = input_image.resize((new_width, new_height), Image.LANCZOS)
    
    return input_image

def generate_control_images(input_image):
    """Generate control images - Mixed CPU/GPU tasks"""
    # Convert to numpy array for OpenCV processing - CPU
    image_np = np.array(input_image)
    
    # Ensure image is in RGB format - CPU
    if len(image_np.shape) == 2:  # Grayscale
        image_np = cv2.cvtColor(image_np, cv2.COLOR_GRAY2RGB)
    elif image_np.shape[2] == 4:  # RGBA
        image_np = cv2.cvtColor(image_np, cv2.COLOR_RGBA2RGB)
    
    # MLSD Edge Detection - CPU
    mlsd_image = cv2.Canny(image_np, 100, 200)
    mlsd_image = cv2.cvtColor(mlsd_image, cv2.COLOR_GRAY2RGB)
    mlsd_image = Image.fromarray(mlsd_image)
    
    # Depth Estimation - GPU if available
    depth_result = depth_estimator(input_image)
    depth_image = depth_result["depth"]
    depth_image = np.array(depth_image)
    depth_image = depth_image[:, :, None] if len(depth_image.shape) == 2 else depth_image
    depth_image = np.concatenate([depth_image, depth_image, depth_image], axis=2)
    depth_image = Image.fromarray(depth_image)
    
    # Segmentation - CPU
    seg_image = image_np.copy()
    gray = cv2.cvtColor(seg_image, cv2.COLOR_RGB2GRAY)
    _, seg_image = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
    seg_image = cv2.cvtColor(seg_image, cv2.COLOR_GRAY2RGB)
    seg_image = Image.fromarray(seg_image)
    
    return mlsd_image, depth_image, seg_image

def enhance_prompt(style, custom_prompt=None):
    """Enhance the prompt - CPU task"""
    style_prompt = STYLE_PRESETS.get(style, "interior design")
    furniture_keywords = FURNITURE_KEYWORDS.get(style, "")
    image_details = "professional interior design, photorealistic, high quality, detailed, 4k, ultra detailed"
    try:
        if custom_prompt and custom_prompt.strip():
            # Calling the server-side enhance_prompt function to combine prompts with openAI
            
            main_backend = os.getenv("AI_BACKEND_URL", "http://localhost:5000") + "/api/enhancePrompt"

            data = {
                'style_prompt': style_prompt,
                'custom_prompt': custom_prompt,
                'furniture_keywords': furniture_keywords,
                'image_details': image_details
            }

            response = requests.post(main_backend, json=data)

            if response.status_code == 200:
                enhanced_prompt = response.json().get('enhanced_prompt', '')
                return enhanced_prompt
            else:
                print(f"Error enhancing prompt: {response.status_code}, {response.text}")
                
                # Fallback to basic combination if API fails
                enhanced_prompt = f"{style_prompt}, {custom_prompt}, {furniture_keywords}, {image_details}"
        else:
            enhanced_prompt = f"{style_prompt}, {furniture_keywords}, {image_details}"
    
    except Exception as e:
        print("Error occured while enhancing the prompt: ",e)
        enhanced_prompt = f"{style_prompt}, {furniture_keywords}, {image_details}"

    return enhanced_prompt

def save_design_to_db(input_image, generated_image, style, prompt=None):
    """Save generated design to MongoDB - CPU task"""
    try:
        # Convert images to base64 for storage
        input_buffer = io.BytesIO()
        input_image.save(input_buffer, format='JPEG', quality=95)
        input_base64 = base64.b64encode(input_buffer.getvalue()).decode('utf-8')
        
        output_buffer = io.BytesIO()
        generated_image.save(output_buffer, format='JPEG', quality=95)
        output_base64 = base64.b64encode(output_buffer.getvalue()).decode('utf-8')
        
        # Create design document
        design_doc = {
            "input_image": input_base64,
            "generated_image": output_base64,
            "style": style,
            "prompt": prompt or f"A beautiful {style.lower()} interior design",  # Add this line
            "created_at": datetime.now()
        }
        
        # Insert into database
        result = designs_collection.insert_one(design_doc)
        print(f"Design saved to database with ID: {result.inserted_id}")
        
        return str(result.inserted_id)
        
    except Exception as e:
        print(f"Error saving design to database: {e}")
        return None

def generate_interior_design(input_image, style, custom_prompt=None, steps=10, max_size=256):
    """Generate interior design - GPU intensive task"""
    print("Generating interior design...")

    try:
        # Validate input - CPU
        if input_image is None:
            raise ValueError("Please upload an image of a room")
        
        # Preprocess input image - CPU
        input_image = preprocess_image(input_image, max_size)
        
        # Generate control images - Mixed CPU/GPU
        mlsd_image, depth_image, seg_image = generate_control_images(input_image)
        
        # Prepare enhanced prompt - CPU
        prompt = enhance_prompt(style, custom_prompt)
        negative_prompt = "blurry, low quality, distorted, deformed, ugly, bad anatomy, disfigured, poorly drawn, empty room, no furniture, blank walls, empty, bare"
        
        print(f"Generating design with prompt: {prompt}")
        
        print(steps)
        
        # Generate image using ControlNet pipeline - GPU intensive
        start_time = time.time()
        
        # Handle GPU memory issues
        try:
            generated_image = pipe(
                prompt,
                image=[mlsd_image, depth_image, seg_image],
                num_inference_steps=steps,
                guidance_scale=7.5,
                negative_prompt=negative_prompt,
                generator=torch.Generator(device=device).manual_seed(int(time.time())),
                width=input_image.width,
                height=input_image.height,
                # callback=show_step,
                # callback_steps=1 
            ).images[0]

        except RuntimeError as e:
            if "CUDA out of memory" in str(e):
                print("GPU out of memory, falling back to CPU")
                globals()["device"] = "cpu"
                # Move models to CPU
                globals()["pipe"] = pipe.to("cpu")
                # Retry on CPU
                generated_image = pipe(
                    prompt,
                    image=[mlsd_image, depth_image, seg_image],
                    num_inference_steps=steps,
                    guidance_scale=7.5,
                    negative_prompt=negative_prompt,
                    generator=torch.Generator(device="cpu").manual_seed(int(time.time())),
                    width=input_image.width,
                    height=input_image.height,
                    # callback=show_step,
                    # callback_steps=1 
                ).images[0]
            else:
                raise e
        
        cv2.destroyAllWindows()

        generation_time = time.time() - start_time
        print(f"Image generated in {generation_time:.2f} seconds")
        
        # Final result processing - CPU
        result = generated_image.resize(input_image.size, Image.LANCZOS)
        
        # Save to database - CPU
        save_design_to_db(input_image, result, style, prompt)
        
        return result
        
    except Exception as e:
        print(f"Error generating image: {e}")
        import traceback
        traceback.print_exc()
        raise Exception(f"Failed to generate image: {str(e)}")

def process_in_queue(image_file, style, custom_prompt, steps, max_size):
    """Process request in queue with locking"""
    with processing_lock:
        try:
            # Load image
            input_image = Image.open(image_file.stream)
            
            # Generate design
            result = generate_interior_design(input_image, style, custom_prompt, steps, max_size)
            
            # Prepare response
            img_buffer = io.BytesIO()
            result.save(img_buffer, format='JPEG', quality=95)
            img_buffer.seek(0)
            img_base64 = base64.b64encode(img_buffer.getvalue()).decode('utf-8')
            
            return {
                'image': f"data:image/jpeg;base64,{img_base64}",
                'success': True
            }
            
        except Exception as e:
            return {'error': str(e)}
        
@app.route('/api/generate', methods=['POST'])
def generate_design():
    """Flask route for generating designs with queuing"""
    try:
        if 'image' not in request.files:
            return jsonify({'error': 'No image file provided'}), 400
        
        # Store request data for processing
        image_file = request.files['image']
        style = request.form.get('style', 'Modern')
        custom_prompt = request.form.get('custom_prompt', '')
        steps = int(request.form.get('steps', '12'))
        max_size = int(request.form.get('max_size', '256'))

        print("steps: ", steps, "max_size: ", max_size)
        
        # Add to queue and wait for processing
        result = process_in_queue(image_file, style, custom_prompt, steps, max_size)
        
        if result.get('error'):
            return jsonify({'error': result['error']}), 500
        
        # Clear GPU cache after generation
        if device == "cuda":
            torch.cuda.empty_cache()

        return jsonify({
            'success': True,
            'image': result['image'],
            'message': 'Design generated successfully'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Clear GPU cache after generation
if device == "cuda":
    torch.cuda.empty_cache()

if __name__ == "__main__":
    print("🔄 Initializing models at startup...")
    load_models()   # <-- Load your AI models here
    print("✅ Models loaded, starting Flask server")
    app.run(host="0.0.0.0", port=8010, debug=False)