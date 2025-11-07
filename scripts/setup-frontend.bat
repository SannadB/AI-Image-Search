@echo off
echo 🚀 Setting up Frontend for Windows...
echo ========================================

echo 🧹 Cleaning npm cache...
npm cache clean --force

echo 🗑️ Removing old installations...
if exist node_modules rmdir /s /q node_modules
if exist package-lock.json del package-lock.json

echo 📦 Installing dependencies...
npm install --legacy-peer-deps

if %errorlevel% neq 0 (
    echo ❌ npm install failed, trying alternative...
    npm install --force
)

echo ✅ Verifying Next.js installation...
npx next --version

echo ========================================
echo ✅ FRONTEND SETUP COMPLETE!
echo ========================================
echo.
echo 📋 To start the development server:
echo npm run dev
echo or
echo npx next dev
echo.
pause
