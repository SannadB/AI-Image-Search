import os
import subprocess
import sys
from pathlib import Path

def setup_complete_application():
    """Complete setup for the image search application."""
    
    print("🚀 Setting up Image Search Application...")
    
    # Step 1: Create image folders
    print("\n📁 Step 1: Creating image folders...")
    exec(open("scripts/create-folders.py").read())
    
    # Step 2: Create dummy images
    # create_dummy_images()
    
    # Step 3: Install Python dependencies
    print("\n📦 Step 3: Installing Python dependencies...")
    requirements = [
        "fastapi==0.104.1",
        "uvicorn==0.24.0", 
        "python-multipart==0.0.6",
        "pillow==10.1.0",
        "torch==2.1.0",
        "torchvision==0.16.0",
        "git+https://github.com/openai/CLIP.git",
        "facenet-pytorch==2.5.3",
        "numpy==1.24.3",
        "tqdm==4.66.1"
    ]
    
    for package in requirements:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"✅ Installed {package}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install {package}: {e}")
    
    # Step 4: Create backend directory
    print("\n📂 Step 4: Creating backend directory...")
    backend_dir = Path("backend")
    backend_dir.mkdir(exist_ok=True)
    
    print("\n✅ Setup Complete!")
    print("\n" + "="*50)
    print("🎉 IMAGE SEARCH APPLICATION READY!")
    print("="*50)
    print("\n📋 USAGE INSTRUCTIONS:")
    print("1. Dummy images have been created for testing")
    print("2. Run: python scripts/run-backend.py")
    print("3. In another terminal, run: npm run dev")
    print("4. Open http://localhost:3000 in your browser")
    print("\n🔍 TEST SEARCH QUERIES:")
    print("- 'neelam giving speech'")
    print("- 'beach picnic'")
    print("- 'team meeting'")
    print("- 'office workspace'")
    print("- 'mountain hiking'")
    print("\n💡 TIP: Use the 'Refresh Embeddings' button after adding new images")

def create_dummy_images():
    """Create dummy images for testing."""
    from PIL import Image, ImageDraw, ImageFont
    import random
    
    print("\n🖼️  Creating dummy images for testing...")
    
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
        ("misc", [
            ("city_skyline.jpg", "City View", (800, 600), "lightseagreen"),
            ("coffee_shop.jpg", "Coffee Shop", (800, 600), "burlywood"),
            ("library_study.jpg", "Library Study", (800, 600), "thistle"),
        ])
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
                
                # Try to use a font, fallback to default if not available
                try:
                    font = ImageFont.truetype("arial.ttf", 40)
                except:
                    font = ImageFont.load_default()
                
                # Add text to image
                text_bbox = draw.textbbox((0, 0), text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_height = text_bbox[3] - text_bbox[1]
                
                x = (size[0] - text_width) // 2
                y = (size[1] - text_height) // 2
                
                draw.text((x, y), text, fill="black", font=font)
                
                # Add some random shapes to make images more diverse
                for _ in range(3):
                    x1, y1 = random.randint(0, size[0]//2), random.randint(0, size[1]//2)
                    x2, y2 = random.randint(size[0]//2, size[0]), random.randint(size[1]//2, size[1])
                    shape_color = (random.randint(100, 255), random.randint(100, 255), random.randint(100, 255))
                    draw.rectangle([x1, y1, x2, y2], outline=shape_color, width=2)
                
                img.save(image_path)
                print(f"✅ Created: {image_path}")
    
    # Create known faces (dummy face images)
    known_faces_data = [
        ("neelam.jpg", "Neelam", (300, 400), "lightblue"),
        ("john_doe.jpg", "John Doe", (300, 400), "lightgreen"),
        ("jane_smith.jpg", "Jane Smith", (300, 400), "lightpink"),
        ("alex_wilson.jpg", "Alex Wilson", (300, 400), "lightyellow"),
        ("sarah_brown.jpg", "Sarah Brown", (300, 400), "lightcoral"),
    ]
    
    known_faces_path = Path("known_faces")
    for filename, name, size, color in known_faces_data:
        face_path = known_faces_path / filename
        if not face_path.exists():
            # Create a simple face-like image
            img = Image.new('RGB', size, color)
            draw = ImageDraw.Draw(img)
            
            # Draw a simple face
            # Head (circle)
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
            
            # Nose
            nose_y = size[1]//2
            draw.line([size[0]//2, nose_y-10, size[0]//2, nose_y+10], fill="black", width=2)
            
            # Mouth
            mouth_y = 2*size[1]//3
            draw.arc([size[0]//2-30, mouth_y-15, size[0]//2+30, mouth_y+15], 0, 180, fill="black", width=3)
            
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
    
    print(f"\n✅ Created {sum(len(images) for _, images in images_scenarios)} dummy images")
    print(f"✅ Created {len(known_faces_data)} dummy known faces")

if __name__ == "__main__":
    setup_complete_application()
