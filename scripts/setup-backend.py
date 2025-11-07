import os
import subprocess
import sys

def install_requirements():
    """Install required Python packages for the backend."""
    requirements = [
        "fastapi==0.104.1",
        "uvicorn==0.24.0",
        "python-multipart==0.0.6",
        "pillow==10.1.0",
        "torch==2.1.0",
        "torchvision==0.16.0",
        "clip-by-openai==1.0",
        "facenet-pytorch==2.5.3",
        "numpy==1.24.3",
        "tqdm==4.66.1",
        "python-jose[cryptography]==3.3.0",
        "passlib[bcrypt]==1.7.4"
    ]
    
    for package in requirements:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"✅ Installed {package}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install {package}: {e}")

def create_directories():
    """Create necessary directories for the application."""
    directories = [
        "backend",
        "backend/models",
        "backend/uploads",
        "backend/uploads/images",
        "backend/uploads/known_faces"
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"📁 Created directory: {directory}")

if __name__ == "__main__":
    print("🚀 Setting up Image Search Backend...")
    install_requirements()
    create_directories()
    print("✅ Backend setup complete!")
