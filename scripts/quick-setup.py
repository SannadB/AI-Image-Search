import subprocess
import sys
import os
from pathlib import Path

def install_all_dependencies():
    """Install all required Python dependencies."""
    print("📦 Installing Python dependencies...")
    
    # Basic packages
    basic_packages = [
        "fastapi==0.104.1",
        "uvicorn==0.24.0",
        "python-multipart==0.0.6",
        "pillow==10.1.0",
        "numpy==1.24.3",
        "tqdm==4.66.1"
    ]
    
    # Install basic packages
    for package in basic_packages:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"✅ Installed {package}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install {package}: {e}")
    
    # Install PyTorch (CPU version for compatibility)
    print("📦 Installing PyTorch...")
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", 
            "torch==2.1.0", "torchvision==0.16.0", 
            "--index-url", "https://download.pytorch.org/whl/cpu"
        ])
        print("✅ Installed PyTorch")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install PyTorch: {e}")
    
    # Install CLIP
    print("📦 Installing CLIP...")
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", 
            "git+https://github.com/openai/CLIP.git"
        ])
        print("✅ Installed CLIP")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install CLIP: {e}")
    
    # Install facenet-pytorch
    print("📦 Installing facenet-pytorch...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "facenet-pytorch"])
        print("✅ Installed facenet-pytorch")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install facenet-pytorch: {e}")

def create_folders_and_images():
    """Create folders and dummy images."""
    print("\n📁 Creating folders and dummy images...")
    
    # Create folders
    folders = ["Images", "known_faces", "backend"]
    for folder in folders:
        Path(folder).mkdir(exist_ok=True)
        print(f"✅ Created folder: {folder}")
    
    # Create dummy images
    create_dummy_images()

def create_dummy_images():
    """Create dummy images for testing."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        import random
        
        print("🖼️  Creating dummy images...")
        
        # Create Images folder structure with dummy images
        images_scenarios = [
            ("events/conference_2023", [
                ("neelam_giving_speech.jpg", "Conference Speech", (800, 600), "lightblue"),
                ("team_meeting.jpg", "Team Meeting", (800, 600), "lightgreen"),
                ("presentation_slide.jpg", "Presentation", (800, 600), "lightyellow"),
            ]),
            ("personal/vacation", [
                ("beach_picnic.jpg", "Beach Picnic", (800, 600), "lightcoral"),
                ("mountain_hiking.jpg", "Mountain Hike", (800, 600), "lightgray"),
                ("family_dinner.jpg", "Family Dinner", (800, 600), "wheat"),
            ]),
            ("work/projects", [
                ("office_workspace.jpg", "Office Work", (800, 600), "lavender"),
                ("brainstorming_session.jpg", "Brainstorming", (800, 600), "lightpink"),
                ("product_demo.jpg", "Product Demo", (800, 600), "lightsteelblue"),
            ]),
        ]
        
        # Create dummy images
        for folder, images in images_scenarios:
            folder_path = Path("Images") / folder
            folder_path.mkdir(parents=True, exist_ok=True)
            
            for filename, text, size, color in images:
                image_path = folder_path / filename
                if not image_path.exists():
                    # Create image
                    img = Image.new('RGB', size, color)
                    draw = ImageDraw.Draw(img)
                    
                    # Add text to image
                    try:
                        font = ImageFont.truetype("arial.ttf", 40)
                    except:
                        font = ImageFont.load_default()
                    
                    text_bbox = draw.textbbox((0, 0), text, font=font)
                    text_width = text_bbox[2] - text_bbox[0]
                    text_height = text_bbox[3] - text_bbox[1]
                    
                    x = (size[0] - text_width) // 2
                    y = (size[1] - text_height) // 2
                    
                    draw.text((x, y), text, fill="black", font=font)
                    
                    # Add some random shapes
                    for _ in range(2):
                        x1, y1 = random.randint(0, size[0]//2), random.randint(0, size[1]//2)
                        x2, y2 = random.randint(size[0]//2, size[0]), random.randint(size[1]//2, size[1])
                        shape_color = (random.randint(100, 255), random.randint(100, 255), random.randint(100, 255))
                        draw.rectangle([x1, y1, x2, y2], outline=shape_color, width=2)
                    
                    img.save(image_path)
                    print(f"✅ Created: {image_path}")
        
        # Create known faces
        known_faces_data = [
            ("neelam.jpg", "Neelam", (300, 400), "lightblue"),
            ("john_doe.jpg", "John Doe", (300, 400), "lightgreen"),
            ("jane_smith.jpg", "Jane Smith", (300, 400), "lightpink"),
        ]
        
        known_faces_path = Path("known_faces")
        for filename, name, size, color in known_faces_data:
            face_path = known_faces_path / filename
            if not face_path.exists():
                # Create a simple face-like image
                img = Image.new('RGB', size, color)
                draw = ImageDraw.Draw(img)
                
                # Draw a simple face
                head_margin = 50
                draw.ellipse([head_margin, head_margin, size[0]-head_margin, size[1]-head_margin*2], 
                            outline="black", width=3)
                
                # Eyes
                eye_y = size[1]//3
                eye_size = 20
                draw.ellipse([size[0]//3-eye_size, eye_y-eye_size, size[0]//3+eye_size, eye_y+eye_size], 
                            fill="black")
                draw.ellipse([2*size[0]//3-eye_size, eye_y-eye_size, 2*size[0]//3+eye_size, eye_y+eye_size], 
                            fill="black")
                
                # Add name
                try:
                    font = ImageFont.truetype("arial.ttf", 24)
                except:
                    font = ImageFont.load_default()
                
                text_bbox = draw.textbbox((0, 0), name, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                x = (size[0] - text_width) // 2
                y = size[1] - 40
                
                draw.text((x, y), name, fill="black", font=font)
                
                img.save(face_path)
                print(f"✅ Created: {face_path}")
        
        print("✅ Dummy images created successfully!")
        
    except ImportError:
        print("⚠️  Pillow not installed yet, skipping dummy image creation")
        print("   Run this script again after dependencies are installed")

def main():
    print("🚀 Quick Setup for Image Search Application")
    print("=" * 50)
    
    # Step 1: Install dependencies
    install_all_dependencies()
    
    # Step 2: Create folders and images
    # create_folders_and_images()
    
    print("\n" + "=" * 50)
    print("✅ SETUP COMPLETE!")
    print("=" * 50)
    print("\n📋 NEXT STEPS:")
    print("1. Run: python scripts/run-backend.py")
    print("2. In another terminal, run: npm run dev")
    print("3. Open http://localhost:3000 in your browser")
    print("\n🔍 TEST SEARCH QUERIES:")
    print("- 'neelam giving speech'")
    print("- 'beach picnic'")
    print("- 'team meeting'")
    print("- 'office workspace'")

if __name__ == "__main__":
    main()
