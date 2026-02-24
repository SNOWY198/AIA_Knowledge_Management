#!/bin/bash

# IntelliKnow KMS Startup Script

echo "🚀 Starting IntelliKnow KMS..."

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "📌 Python version: $python_version"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
cd backend
pip install -q -r requirements.txt

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p ../data ../logs

# Check environment file
if [ ! -f ".env" ]; then
    echo "⚠️  Warning: .env file not found. Copying from .env.example..."
    cp .env.example .env
    echo "📝 Please edit .env file to configure your settings."
fi

# Start the application
echo "🎯 Starting application..."
echo "=================================="
echo "IntelliKnow KMS will be available at:"
echo "  - Web UI:     http://localhost:8000"
echo "  - API Docs:   http://localhost:8000/docs"
echo "  - API:        http://localhost:8000/api/v1"
echo "=================================="

python main.py
