# Base image
FROM python:3.9-slim

# Set working directory inside container
WORKDIR /app

# System dependencies (needed for opencv, etc.)
RUN apt-get update && apt-get install -y \
    git \
    curl \
    wget \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch with CUDA first using the specific index URL
RUN pip install --no-cache-dir torch==2.3.1+cu121 torchvision==0.18.1+cu121 torchaudio==2.3.1+cu121 --index-url https://download.pytorch.org/whl/cu121

# Copy requirements.txt and install rest of dependencies (excluding torch/torchvision/torchaudio)
COPY requirements.txt .
RUN pip install --no-cache-dir --no-deps -r requirements.txt

# Install numpy separately to ensure compatibility
RUN pip install --no-cache-dir numpy==1.26.4

# Copy backend code into container
COPY . .

# Expose FastAPI port
EXPOSE 8010

# Start FastAPI with uvicorn (no reload)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8010", "--workers", "4"]