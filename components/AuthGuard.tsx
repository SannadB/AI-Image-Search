"use client"

import { useEffect, useState } from "react"
import { useRouter, usePathname } from "next/navigation"

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const pathname = usePathname()
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Check authentication status
    const checkAuth = () => {
      if (typeof window === "undefined") return

      const isLoggedIn = !!localStorage.getItem("auth_token")

      // Define protected routes that require authentication
      const protectedRoutes = ["/dashboard", "/images", "/profile", "/settings"] // Add more as needed
      const isProtectedRoute = protectedRoutes.includes(pathname) || pathname === "/"

      // If not logged in and trying to access protected route
      if (!isLoggedIn && isProtectedRoute) {
        router.replace("/login")
        return
      }

      // If logged in and on login page, redirect to dashboard
      if (isLoggedIn && pathname === "/login") {
        router.replace("/dashboard")
        return
      }

      if (isLoggedIn && pathname === "/") {
        router.replace("/dashboard")
        return
      }

      setLoading(false)
    }

    checkAuth()
  }, [pathname, router])

  // Optional: Add token validation
  useEffect(() => {
    const validateToken = async () => {
      if (typeof window === "undefined") return

      const token = localStorage.getItem("auth_token")
      if (!token) return

      // try {
      //   // Example token validation - replace with your API endpoint
      //   const response = await fetch("/api/auth/validate", {
      //     headers: {
      //       Authorization: `Bearer ${token}`
      //     }
      //   })

      //   if (!response.ok) {
      //     // Token is invalid, remove it and redirect to login
      //     localStorage.removeItem("auth_token")
      //     router.replace("/login")
      //   }
      // } catch (error) {
      //   console.error("Token validation failed:", error)
      //   // Optionally handle network errors differently
      // }
    }

    // Only validate token on protected routes
    const protectedRoutes = ["/dashboard", "/images", "/profile", "/settings"]
    if (protectedRoutes.includes(pathname) || pathname === "/") {
      validateToken()
    }
  }, [pathname, router])

  // Show loading spinner while checking authentication
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-gray-900 mx-auto mb-2"></div>
          <p>Checking authentication...</p>
        </div>
      </div>
    )
  }

  return <>{children}</>
}