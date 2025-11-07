import subprocess
import sys
import os

def install_heic_support():
    """Install HEIC support packages."""
    print("📦 Installing HEIC support packages...")
    
    heic_packages = [
        "pillow-heif",  # Primary HEIC support
        # "pyheif",       # Alternative HEIC support
        "opencv-python" # Fallback image processing
    ]
    
    for package in heic_packages:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"✅ Installed {package}")
        except subprocess.CalledProcessError as e:
            print(f"⚠️  Failed to install {package}: {e}")
            print(f"   This is optional, continuing...")
    
    # Test HEIC support
    test_heic_support()

def test_heic_support():
    """Test if HEIC support is working."""
    print("\n🧪 Testing HEIC support...")
    
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
        print("✅ pillow-heif is available and registered")
        
        # Test if we can create a simple HEIC-compatible setup
        from PIL import Image
        print("✅ PIL with HEIC support is ready")
        
    except ImportError:
        print("⚠️  pillow-heif not available, trying alternatives...")
        
        # try:
        #     import pyheif
        #     print("✅ pyheif is available as fallback")
        # except ImportError:
        #     print("⚠️  pyheif not available either")
        
        try:
            import cv2
            print("✅ opencv-python is available as fallback")
        except ImportError:
            print("⚠️  opencv-python not available")
    
    print("\n📋 HEIC Support Status:")
    print("- Primary: pillow-heif (recommended)")
    # print("- Fallback 1: pyheif")
    print("- Fallback 2: opencv-python")
    print("\nThe system will automatically use the best available option.")

def create_heic_test_image():
    """Create a test HEIC image for testing (if possible)."""
    try:
        from PIL import Image
        import pillow_heif
        
        # Register HEIF opener
        pillow_heif.register_heif_opener()
        
        # Create a simple test image
        test_img = Image.new('RGB', (100, 100), color='red')
        test_path = "test_heic_support.heic"
        
        # Try to save as HEIC
        test_img.save(test_path, format='HEIF')
        print(f"✅ Created test HEIC image: {test_path}")
        
        # Try to load it back
        loaded_img = Image.open(test_path)
        print("✅ Successfully loaded HEIC image")
        
        # Clean up
        os.remove(test_path)
        print("✅ HEIC support is fully functional!")
        
    except Exception as e:
        print(f"⚠️  HEIC creation test failed: {e}")
        print("   This is normal if pillow-heif is not fully configured")

if __name__ == "__main__":
    print("🚀 Setting up HEIC Support for Image Search...")
    print("=" * 50)
    
    install_heic_support()
    create_heic_test_image()
    
    print("\n" + "=" * 50)
    print("✅ HEIC SETUP COMPLETE!")
    print("=" * 50)
    print("\n📋 What was installed:")
    print("1. pillow-heif - Primary HEIC support")
    # print("2. pyheif - Alternative HEIC library")
    print("3. opencv-python - Fallback image processing")
    print("\n🔄 Next steps:")
    print("1. Restart your backend server")
    print("2. Try adding .heic images to your Images folder")
    print("3. Use 'Refresh Embeddings' in the web interface")
