import os
from pathlib import Path

def create_image_folders():
    """Create the required image folders in the root directory."""
    
    folders = [
        "Images",
        "known_faces"
        "CompressedImages"
    ]
    
    print("📁 Creating image folders...")
    
    for folder in folders:
        folder_path = Path(folder)
        folder_path.mkdir(exist_ok=True)
        print(f"✅ Created folder: {folder}")
        
        # Create a sample README file in each folder
        readme_content = {
            "Images": """# Images Folder

Place all your searchable images in this folder.
Supported formats: JPG, JPEG, PNG, HEIC, HEIF

You can organize images in subfolders - the search will work recursively.

Example structure:
Images/
├── events/
│   ├── conference_2023/
│   └── team_meeting/
├── personal/
└── misc/
""",
            "known_faces": """# Known Faces Folder

Place reference photos of people you want to recognize in searches.
Each image should contain a clear face of the person.

Supported formats: JPG, JPEG, PNG, HEIC, HEIF

Example:
known_faces/
├── john_doe.jpg
├── jane_smith.png
└── neelam_profile.jpg

Use descriptive filenames as they help identify the person.
"""
        }
        
        readme_path = folder_path / "README.md"
        if not readme_path.exists():
            with open(readme_path, "w") as f:
                f.write(readme_content[folder])
            print(f"📝 Created README for {folder}")
    
    print("\n✅ Folder setup complete!")
    print("\nNext steps:")
    print("1. Add your images to the 'Images' folder")
    print("2. Add reference face photos to the 'known_faces' folder")
    print("3. Start the backend server: python scripts/run-backend.py")
    print("4. Start the frontend: npm run dev")

if __name__ == "__main__":
    create_image_folders()
