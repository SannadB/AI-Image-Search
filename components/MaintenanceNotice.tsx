"use client"

import { ImagesIcon } from "lucide-react"
import React from "react"

export default function MaintenanceNotice() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-100 via-indigo-100 to-purple-200">
      {/* Glass Card */}
      <div className="bg-white/70 text-center max-w-lg w-full">
        
        {/* Logo + Title */}
        <div className="flex items-center justify-center space-x-3 mb-8">
          <ImagesIcon className="h-10 w-10 text-indigo-600 animate-pulse" />
          <span className="text-2xl font-bold text-gray-800 tracking-wide">AI Image Search</span>
        </div>

        {/* Main Heading */}
        <h1 className="text-4xl font-extrabold text-gray-900 mb-4">
          🚧 Under Maintenance
        </h1>

        {/* Sub text */}
        <p className="text-lg text-gray-600 mb-8">
          We’re upgrading our systems to serve you better.  
          Please check back in <span className="font-semibold text-indigo-700">about an hour</span>.
        </p>

        {/* Progress bar animation */}
        <div className="relative w-full h-2 bg-gray-200 rounded-full overflow-hidden">
          <div className="absolute left-0 top-0 h-full w-1/3 bg-gradient-to-r from-indigo-500 to-purple-500 animate-[progress_2s_linear_infinite]" />
        </div>

        {/* Small footer note */}
        <p className="mt-8 text-sm text-gray-500">Thank you for your patience 💙</p>
      </div>

      {/* Tailwind keyframes for progress animation */}
      <style jsx>{`
        @keyframes progress {
          0% { transform: translateX(-100%); }
          100% { transform: translateX(300%); }
        }
      `}</style>
    </div>
  )
}
