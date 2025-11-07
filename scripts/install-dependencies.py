import subprocess
import sys
import os

def install_python_deps():
    """Install Python dependencies for the backend."""
    print("📦 Installing Python dependencies...")
    
    # Create requirements.txt
    requirements = """fastapi==0.104.1
uvicorn==0.24.0
python-multipart==0.0.6
pillow==10.1.0
torch==2.1.0
torchvision==0.16.0
git+https://github.com/openai/CLIP.git
facenet-pytorch==2.5.3
numpy==1.24.3
tqdm==4.66.1
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4"""

    with open("requirements.txt", "w") as f:
        f.write(requirements)
    
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Python dependencies installed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install Python dependencies: {e}")
        return False
    
    return True

def create_backend_structure():
    """Create the backend directory structure."""
    print("📁 Creating backend directory structure...")
    
    directories = [
        "backend",
        "backend/uploads",
        "backend/uploads/images", 
        "backend/uploads/known_faces"
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"Created: {directory}")
    
    print("✅ Backend structure created!")

if __name__ == "__main__":
    print("🚀 Setting up Image Search Application...")
    
    if install_python_deps():
        create_backend_structure()
        print("\n✅ Setup complete!")
        print("\nNext steps:")
        print("1. Run 'python scripts/run-backend.py' to start the backend server")
        print("2. Run 'npm run dev' to start the frontend")
        print("3. Open http://localhost:3000 in your browser")
    else:
        print("❌ Setup failed. Please check the error messages above.")
