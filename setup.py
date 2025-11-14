#!/usr/bin/env python3
"""
Nepal Legal Assistant Setup and Run Script
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def run_command(command, cwd=None):
    """Run a command and return success status"""
    try:
        result = subprocess.run(command, shell=True, cwd=cwd, check=True, 
                              capture_output=True, text=True)
        print(f"✅ {command}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {command}")
        print(f"Error: {e.stderr}")
        return False

def check_requirements():
    """Check if required software is installed"""
    print("🔍 Checking requirements...")
    
    # Check Python
    if not shutil.which("python") and not shutil.which("python3"):
        print("❌ Python not found. Please install Python 3.8+")
        return False
    
    # Check Ollama
    if not shutil.which("ollama"):
        print("❌ Ollama not found. Please install Ollama from https://ollama.ai")
        return False
    
    print("✅ All requirements met!")
    return True

def setup_environment():
    """Setup Python environment and install dependencies"""
    print("\n📦 Setting up environment...")
    
    # Create virtual environment if it doesn't exist
    if not os.path.exists("venv"):
        if not run_command("python -m venv venv"):
            return False
    
    # Activate virtual environment and install dependencies
    if os.name == 'nt':  # Windows
        pip_cmd = "venv\\Scripts\\pip"
        python_cmd = "venv\\Scripts\\python"
    else:  # Unix/Linux/Mac
        pip_cmd = "venv/bin/pip"
        python_cmd = "venv/bin/python"
    
    backend_dir = Path("backend")
    if backend_dir.exists():
        requirements_file = backend_dir / "requirements.txt"
        if requirements_file.exists():
            if not run_command(f"{pip_cmd} install -r {requirements_file}", cwd="."):
                return False
        else:
            print("❌ requirements.txt not found in backend directory")
            return False
    
    return True

def setup_ollama_models():
    """Download required Ollama models"""
    print("\n🤖 Setting up Ollama models...")
    
    models = ["mistral:7b", "mxbai-embed-large"]
    
    for model in models:
        print(f"Downloading {model}...")
        if not run_command(f"ollama pull {model}"):
            print(f"❌ Failed to download {model}")
            return False
    
    return True

def copy_vector_module():
    """Copy vector.py from parent directory if it exists"""
    print("\n📄 Setting up document processing...")
    
    parent_vector = Path("../vector.py")
    parent_document = Path("../document.pdf")
    
    if parent_vector.exists():
        shutil.copy2(parent_vector, "backend/vector.py")
        print("✅ Copied vector.py")
    else:
        print("⚠️  vector.py not found in parent directory")
        print("   You may need to create it or update the import path in main.py")
    
    if parent_document.exists():
        shutil.copy2(parent_document, "backend/document.pdf")
        print("✅ Copied document.pdf")
    else:
        print("⚠️  document.pdf not found in parent directory")
        print("   Please place your PDF legal documents in the backend directory")

def start_application():
    """Start the FastAPI application"""
    print("\n🚀 Starting Nepal Legal Assistant...")
    
    if os.name == 'nt':  # Windows
        python_cmd = "venv\\Scripts\\python"
    else:  # Unix/Linux/Mac
        python_cmd = "venv/bin/python"
    
    backend_main = Path("backend/main.py")
    if backend_main.exists():
        print("Starting server at http://localhost:8000")
        print("Press Ctrl+C to stop the server")
        print("-" * 50)
        
        try:
            subprocess.run([python_cmd, str(backend_main)], cwd=".")
        except KeyboardInterrupt:
            print("\n👋 Server stopped. Goodbye!")
    else:
        print("❌ backend/main.py not found")

def main():
    """Main setup and run function"""
    print("🇳🇵 Nepal Legal Assistant Setup")
    print("=" * 40)
    
    # Check if we're in the right directory
    if not os.path.exists("backend") or not os.path.exists("frontend"):
        print("❌ Please run this script from the nepali_legal_app directory")
        sys.exit(1)
    
    # Setup steps
    steps = [
        ("Checking requirements", check_requirements),
        ("Setting up environment", setup_environment),
        ("Setting up Ollama models", setup_ollama_models),
        ("Copying required files", copy_vector_module),
    ]
    
    for step_name, step_func in steps:
        print(f"\n{step_name}...")
        if not step_func():
            print(f"❌ Failed at step: {step_name}")
            sys.exit(1)
    
    print("\n" + "=" * 40)
    print("✅ Setup completed successfully!")
    print("=" * 40)
    
    # Ask if user wants to start the application
    response = input("\nStart the application now? (y/n): ").lower().strip()
    if response in ['y', 'yes']:
        start_application()
    else:
        print("\n📝 To start the application later, run:")
        if os.name == 'nt':
            print("   venv\\Scripts\\python backend\\main.py")
        else:
            print("   venv/bin/python backend/main.py")
        print("\nThen open http://localhost:8000 in your browser")

if __name__ == "__main__":
    main()
