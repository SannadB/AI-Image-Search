import subprocess
import sys
import os
from pathlib import Path

def setup_frontend():
    """Set up the frontend dependencies and start the development server."""
    
    print("🚀 Setting up Frontend...")
    
    # Check if we're in the right directory
    if not Path("package.json").exists():
        print("❌ package.json not found. Make sure you're in the project root directory.")
        return False
    
    # Clear npm cache
    print("🧹 Clearing npm cache...")
    try:
        subprocess.run(["npm", "cache", "clean", "--force"], check=True, shell=True)
        print("✅ npm cache cleared")
    except subprocess.CalledProcessError:
        print("⚠️  Could not clear npm cache, continuing...")
    
    # Delete node_modules and package-lock.json if they exist
    print("🗑️  Cleaning existing installations...")
    if Path("node_modules").exists():
        import shutil
        shutil.rmtree("node_modules")
        print("✅ Removed node_modules")
    
    if Path("package-lock.json").exists():
        os.remove("package-lock.json")
        print("✅ Removed package-lock.json")
    
    # Install dependencies
    print("📦 Installing dependencies...")
    try:
        subprocess.run(["npm", "install"], check=True, shell=True)
        print("✅ Dependencies installed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        print("\n🔧 Trying alternative installation methods...")
        
        # Try with --legacy-peer-deps
        try:
            subprocess.run(["npm", "install", "--legacy-peer-deps"], check=True, shell=True)
            print("✅ Dependencies installed with --legacy-peer-deps!")
        except subprocess.CalledProcessError:
            # Try with yarn if available
            try:
                subprocess.run(["yarn", "install"], check=True, shell=True)
                print("✅ Dependencies installed with yarn!")
            except subprocess.CalledProcessError:
                print("❌ All installation methods failed")
                return False
    
    # Verify Next.js is installed
    try:
        result = subprocess.run(["npx", "next", "--version"], capture_output=True, text=True, shell=True)
        if result.returncode == 0:
            print(f"✅ Next.js version: {result.stdout.strip()}")
        else:
            print("⚠️  Next.js not found, installing manually...")
            subprocess.run(["npm", "install", "next@15.2.4", "react@19", "react-dom@19"], check=True, shell=True)
    except Exception as e:
        print(f"⚠️  Could not verify Next.js: {e}")
    
    return True

def start_dev_server():
    """Start the development server."""
    print("\n🚀 Starting development server...")
    try:
        # Try npx first
        subprocess.run(["npx", "next", "dev"], shell=True)
    except KeyboardInterrupt:
        print("\n🛑 Development server stopped")
    except Exception as e:
        print(f"❌ Error starting dev server: {e}")
        print("\n🔧 Try running manually:")
        print("npx next dev")

def main():
    print("🎯 Frontend Setup Script")
    print("=" * 40)
    
    if setup_frontend():
        print("\n" + "=" * 40)
        print("✅ FRONTEND SETUP COMPLETE!")
        print("=" * 40)
        
        user_input = input("\n🚀 Start development server now? (y/n): ").lower()
        if user_input in ['y', 'yes', '']:
            start_dev_server()
        else:
            print("\n📋 To start the server later, run:")
            print("npm run dev")
            print("or")
            print("npx next dev")
    else:
        print("\n❌ Frontend setup failed")
        print("\n🔧 Manual steps to try:")
        print("1. npm cache clean --force")
        print("2. rm -rf node_modules package-lock.json")
        print("3. npm install --legacy-peer-deps")
        print("4. npx next dev")

if __name__ == "__main__":
    main()
