import os
from flask import Flask, request, jsonify
from dotenv import load_dotenv
import pymongo
from datetime import datetime
import requests
from flask_cors import CORS
from openai import OpenAI
from groq import Groq

load_dotenv()

app = Flask(__name__)
CORS(app) 

# MongoDB connection setup
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/interior_design")
client = pymongo.MongoClient(MONGODB_URI)
db = client.get_database(os.getenv("DB_Name", "interior_design"))
designs_collection = db.designs

# Check for GPU availability - CPU task
device = "cpu"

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

@app.route('/api/generate', methods=['POST'])
def generate_design():
    try:
        print("Received request to /api/generate")

        # Check if image is provided
        if 'image' not in request.files:
            return jsonify({'error': 'No image file provided'}), 400
        
        # Get form data
        image_file = request.files['image']
        style = request.form.get('style', 'Modern')
        custom_prompt = request.form.get('custom_prompt', '')
        steps = request.form.get('steps', '13')
        max_size = request.form.get('max_size', '500')

        # Get the AI backend URL from environment variable
        print("Ready to send request to AI backend")
        ai_backend_url = os.getenv("GEN_IMAGE_AI_BACKEND_URL", "http://localhost:8010") + "/api/generate"

        # Prepare the request to the AI backend
        files = {'image': (image_file.filename, image_file.stream, image_file.content_type)}
        data = {
            'style': style,
            'custom_prompt': custom_prompt,
            "steps": steps,
            "max_size": max_size
        }
        
        # Send request to AI backend
        response = requests.post(ai_backend_url, files=files, data=data)
        print("Received response from AI backend")

        # Check if the request was successful
        if response.status_code == 200:
            return jsonify(response.json()), 200
        else:
            return jsonify({'error': f'AI backend returned error: {response.status_code}'}), response.status_code

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/', methods=['GET'])
def index():
    """Basic health check endpoint - CPU task"""
    return "Interior Design Generation API is running."

@app.route('/api/styles', methods=['GET'])
def get_styles():
    """Get available styles - CPU task"""
    return jsonify({'styles': list(STYLE_PRESETS.keys())})

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint - CPU task"""
    return jsonify({
        'status': 'healthy',
        'device': device,
        'gpu_available': torch.cuda.is_available()
    })

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

@app.route('/api/enhancePrompt', methods=['POST'])
def enhance_prompt():
    """Enhance prompt using Groq (LLaMA/Mixtral/Gemma) with all provided fields."""
    try:
        # Accept JSON body
        data = request.json or request.form.to_dict()

        style_prompt = data.get('style_prompt', '')
        custom_prompt = data.get('custom_prompt', '')
        furniture_keywords = data.get('furniture_keywords', '')
        image_details = data.get('image_details', '')

        # Ensure at least user prompt is present
        if not custom_prompt.strip():
            return jsonify({'error': 'custom_prompt is required'}), 400

        # Build content for LLM
        full_input = (
            f"Style Prompt: {style_prompt}\n"
            f"User Prompt (High Priority): {custom_prompt}\n"
            f"Furniture Keywords: {furniture_keywords}\n"
            f"Image Details: {image_details}\n\n"
            "Generate ONE clean enhanced prompt for image generation. "
            "⚠ IMPORTANT: Return ONLY the final prompt. Do not add explanations, notes, or introductions."
        )

        # Call Groq
        response = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",  # you can use "llama3-70b-8192" or "gemma-7b-it"
            messages=[
                {"role": "system", "content": "You are a professional prompt enhancer. Return only the enhanced prompt text."},
                {"role": "user", "content": full_input}
            ],
            temperature=0.7,
            max_tokens=300
        )

        enhanced_prompt = response.choices[0].message.content.strip()

        print(enhanced_prompt)
        return jsonify({'enhanced_prompt': enhanced_prompt})

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# In app.py, update the /api/designs endpoint
@app.route('/api/designs', methods=['GET'])
def get_designs():
    """Get all stored designs from database - CPU task"""
    try:
        # Get pagination parameters
        page = int(request.args.get('page', 1))
        limit = int(request.args.get('limit', 12))
        skip = (page - 1) * limit
        
        # Query database for designs
        designs_cursor = designs_collection.find().sort('created_at', -1).skip(skip).limit(limit)
        designs = list(designs_cursor)
        
        # Convert ObjectId to string and format response
        formatted_designs = []
        for design in designs:
            # Create a default prompt based on style if prompt doesn't exist
            style = design.get('style', 'Modern')
            default_prompt = f"A beautiful {style.lower()} interior design"
            
            # Handle missing created_at field
            created_at = design.get('created_at')
            if not created_at:
                created_at = datetime.now()
            
            formatted_designs.append({
                'id': str(design['_id']),
                'input_image': design['input_image'],
                'generated_image': design['generated_image'],
                'style': style,
                'prompt': design.get('prompt', default_prompt),  # Use default if prompt missing
                'created_at': created_at.isoformat() if isinstance(created_at, datetime) else created_at,
            })
        
        # Get total count for pagination
        total_count = designs_collection.count_documents({})
        
        return jsonify({
            'success': True,
            'data': formatted_designs,
            'page': page,
            'limit': limit,
            'count': total_count
        })
        
    except Exception as e:
        print(f"Error retrieving designs: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)