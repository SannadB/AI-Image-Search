import subprocess
import sys
import os

def check_and_install_dependencies():
    """Check if required packages are installed and install them if missing."""
    required_packages = [
        "uvicorn",
        "fastapi",
        "python-multipart",
        "pillow",
        "torch",
        "torchvision", 
        "tqdm",
        "numpy<2.0",
        "chromadb",
        "scikit-learn",
        "pysmb",
        "python-dotenv"
    ]
    
    # Optional HEIC support packages
    heic_packages = [
        "pillow-heif",
        # "pyheif"
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace("-", "_"))
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"📦 Installing missing packages: {', '.join(missing_packages)}")
        for package in missing_packages:
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
                print(f"✅ Installed {package}")
            except subprocess.CalledProcessError as e:
                print(f"❌ Failed to install {package}: {e}")
                return False
    
    # Install HEIC support packages (optional)
    print("📦 Checking HEIC support...")
    for package in heic_packages:
        try:
            __import__(package.replace("-", "_"))
            print(f"✅ {package} is available")
        except ImportError:
            print(f"📦 Installing {package} for HEIC support...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
                print(f"✅ Installed {package}")
            except subprocess.CalledProcessError as e:
                print(f"⚠️  Failed to install {package}: {e} (HEIC support may be limited)")
    
    # Special handling for CLIP
    try:
        import clip
    except ImportError:
        print("📦 Installing CLIP...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "git+https://github.com/openai/CLIP.git"])
            print("✅ Installed CLIP")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install CLIP: {e}")
            return False
    
    # Special handling for facenet-pytorch
    try:
        import facenet_pytorch
    except ImportError:
        print("📦 Installing facenet-pytorch...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "facenet-pytorch"])
            print("✅ Installed facenet-pytorch")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install facenet-pytorch: {e}")
            return False
    
    return True

def test_heic_support():
    """Test HEIC support and provide feedback."""
    print("\n🧪 Testing HEIC support...")
    
    heic_support_methods = []
    
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
        heic_support_methods.append("pillow-heif (recommended)")
    except ImportError:
        pass
    
    # try:
    #     import pyheif
    #     heic_support_methods.append("pyheif (alternative)")
    # except ImportError:
    #     pass
    
    try:
        import cv2
        heic_support_methods.append("opencv-python (fallback)")
    except ImportError:
        pass
    
    if heic_support_methods:
        print("✅ HEIC support available via:")
        for method in heic_support_methods:
            print(f"   - {method}")
    else:
        print("⚠️  No HEIC support detected")
        print("   Run: python scripts/install-heic-support.py")
    
    return len(heic_support_methods) > 0

def run_backend():
    """Run the FastAPI backend server."""
    try:
        # Check and install dependencies first
        if not check_and_install_dependencies():
            print("❌ Failed to install required dependencies")
            return
        
        print("✅ All dependencies are installed")
        
        # Test HEIC support
        has_heic = test_heic_support()
        if has_heic:
            print("✅ HEIC format will be supported")
        else:
            print("⚠️  HEIC format support is limited")
        
        print("🚀 Starting FastAPI server...")
        
        # Run the FastAPI server from root directory
        subprocess.run([
            sys.executable, "-m", "uvicorn", 
            "backend.main:app", 
            "--host", "0.0.0.0", 
            "--port", "8000", 
            "--reload"
        ])
    except KeyboardInterrupt:
        print("\n🛑 Backend server stopped")
    except Exception as e:
        print(f"❌ Error running backend: {e}")

if __name__ == "__main__":
    print("🚀 Starting Image Search Backend...")
    run_backend()
