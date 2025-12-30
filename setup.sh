#!/bin/bash

# Metana Reactivation Agent Setup Script

echo "=========================================="
echo "Metana Reactivation Agent Setup"
echo "=========================================="
echo ""

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.8 or higher."
    exit 1
fi

echo "✓ Python 3 found: $(python3 --version)"
echo ""

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "✓ Dependencies installed"
echo ""

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from env.example..."
    cp env.example .env
    echo "✓ .env file created"
    echo ""
    echo "⚠️  IMPORTANT: Edit .env file and add your API keys:"
    echo "   - OPENAI_API_KEY"
    echo "   - TEST_EMAIL (optional, for testing)"
    echo ""
else
    echo "✓ .env file already exists"
fi

# Check for credentials.json
if [ ! -f "credentials.json" ]; then
    echo ""
    echo "⚠️  Gmail API credentials not found!"
    echo "   Please follow the instructions in GMAIL_SETUP.md to:"
    echo "   1. Create a Google Cloud project"
    echo "   2. Enable Gmail API"
    echo "   3. Create OAuth credentials"
    echo "   4. Download credentials.json to this directory"
    echo ""
else
    echo "✓ credentials.json found"
fi

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Edit .env file and add your API keys"
echo "2. Follow GMAIL_SETUP.md to set up Gmail API"
echo "3. Run: source venv/bin/activate"
echo "4. Test: TEST_MODE=true TEST_EMAIL=your-email@gmail.com python main.py"
echo ""

