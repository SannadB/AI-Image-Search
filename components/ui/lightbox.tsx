"use client"

import * as React from "react"
import { X, Download, ChevronLeft, ChevronRight, ZoomIn, ZoomOut, RotateCw, Heart } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { toast } from "@/hooks/use-toast"
import { useCallback, useMemo } from "react"
import { is } from "date-fns/locale"

interface LightboxProps {
  isOpen: boolean
  onClose: () => void
  images: Array<{ filename: string; url: string; similarity?: number; size_mb?: number }>
  currentIndex: number
  onNavigate: (index: number) => void
  onDownload: (url: string, filename: string) => void
  apiBase: string
  searchQuery?: string
}

export function Lightbox({
  isOpen,
  onClose,
  images,
  currentIndex,
  onNavigate,
  onDownload,
  apiBase,
  searchQuery,
}: LightboxProps) {
  const [zoom, setZoom] = React.useState(1)
  const [rotation, setRotation] = React.useState(0)
  const [isDragging, setIsDragging] = React.useState(false)
  const [dragStart, setDragStart] = React.useState({ x: 0, y: 0 })
  const [imagePosition, setImagePosition] = React.useState({ x: 0, y: 0 })
  const imageRef = React.useRef<HTMLImageElement>(null)
  const [isImageLoading, setIsImageLoading] = React.useState(true)
  const [likedSet, setLikedSet] = React.useState<Set<string>>(new Set())

  const currentImage = images[currentIndex]

  const user = useMemo(() => {
    try {
      const userData = localStorage.getItem("user_data")
      return userData ? JSON.parse(userData) : null
    } catch {
      return null
    }
  }, [])

  // Load user's liked images when lightbox opens
  React.useEffect(() => {
    let aborted = false
    async function loadLikes() {
      try {
        if (!isOpen || !user || !user.uidnumber) return
        const res = await fetch(`${apiBase}/likes/${user.uidnumber}`)
        if (!res.ok) return
        const data = await res.json()
        if (aborted) return
        const next = new Set<string>((data?.results || []).map((r: any) => r.filename))
        setLikedSet(next)
      } catch {
        // ignore
      }
    }
    loadLikes()
    return () => {
      aborted = true
    }
  }, [isOpen, apiBase, user])

  const isCurrentLiked = !!currentImage && likedSet.has(currentImage.filename)

  const toggleLike = useCallback(async () => {
    try {
      if (!currentImage) return
      if (!user || !user.uidnumber) {
        toast({ title: "Login required", description: "Please sign in to like images", variant: "destructive" })
        return
      }
      const response = await fetch(`${apiBase}/likes/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: user.uidnumber, filename: currentImage.filename }),
      })
      if (response.ok) {
        const data = await response.json()
        toast({ title: data.liked ? "Liked" : "Unliked", description: currentImage.filename })
        setLikedSet((prev) => {
          const next = new Set(prev)
          if (data.liked) next.add(currentImage.filename)
          else next.delete(currentImage.filename)
          return next
        })
      } else {
        toast({ title: "Action failed", description: "Unable to update like", variant: "destructive" })
      }
    } catch {
      toast({ title: "Network error", description: "Unable to update like", variant: "destructive" })
    }
  }, [apiBase, currentImage, user])

  // Reset zoom and position when image changes
  React.useEffect(() => {
    setZoom(1)
    setRotation(0)
    setImagePosition({ x: 0, y: 0 })
    setIsImageLoading(true)
  }, [currentIndex])

  // Keyboard navigation
  React.useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      switch (e.key) {
        case "Escape":
          onClose()
          break
        case "ArrowLeft":
          if (currentIndex > 0) onNavigate(currentIndex - 1)
          break
        case "ArrowRight":
          if (currentIndex < images.length - 1) onNavigate(currentIndex + 1)
          break
        case "d":
        case "D":
          if (currentImage) {
            onDownload(currentImage.url, currentImage.filename)
          }
          break
      }
    }

    document.addEventListener("keydown", handleKeyDown)
    return () => document.removeEventListener("keydown", handleKeyDown)
  }, [isOpen, currentIndex, images.length, onClose, onNavigate, currentImage, onDownload])

  // Mouse drag handling
  const handleMouseDown = (e: React.MouseEvent) => {
    if (zoom <= 1) return
    setIsDragging(true)
    setDragStart({ x: e.clientX - imagePosition.x, y: e.clientY - imagePosition.y })
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging || zoom <= 1) return
    setImagePosition({
      x: e.clientX - dragStart.x,
      y: e.clientY - dragStart.y,
    })
  }

  const handleMouseUp = () => {
    setIsDragging(false)
  }

  // Zoom functions
  const handleZoomIn = () => setZoom((prev) => Math.min(prev + 0.5, 3))
  const handleZoomOut = () => {
    const newZoom = Math.max(zoom - 0.5, 1)
    setZoom(newZoom)
    if (newZoom === 1) {
      setImagePosition({ x: 0, y: 0 })
    }
  }

  const handleRotate = () => setRotation((prev) => (prev + 90) % 360)

  if (!isOpen || !currentImage) return null

  return (
    <div className="fixed inset-0 z-50 bg-black/90 backdrop-blur-sm">
      {/* Header */}
      <div className="absolute top-0 left-0 right-0 z-10 bg-gradient-to-b from-black/50 to-transparent p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <h2 className="text-white text-lg font-medium truncate max-w-md">{currentImage.filename}</h2>
            {currentImage.similarity && (
              <Badge variant="secondary" className="bg-white/20 text-white border-white/30">
                {(currentImage.similarity * 100).toFixed(1)}% match
              </Badge>
            )}
            {typeof currentImage.size_mb === "number" && (
              <Badge variant="secondary" className="bg-white/20 text-white border-white/30">
                {currentImage.size_mb.toFixed(2)} MB
              </Badge>
            )}
            {searchQuery && (
              <Badge variant="outline" className="bg-blue-500/20 text-blue-200 border-blue-400/30">
                Search: {searchQuery}
              </Badge>
            )}
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} className="text-white hover:bg-white/20">
            <X className="h-5 w-5" />
          </Button>
        </div>
      </div>

      {/* Navigation Arrows */}
      {images.length > 1 && (
        <>
          <Button
            variant="ghost"
            size="sm"
            className={cn(
              "absolute left-4 top-1/2 -translate-y-1/2 z-10 text-white hover:bg-white/20",
              currentIndex === 0 && "opacity-50 cursor-not-allowed",
            )}
            onClick={() => currentIndex > 0 && onNavigate(currentIndex - 1)}
            disabled={currentIndex === 0}
          >
            <ChevronLeft className="h-6 w-6" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className={cn(
              "absolute right-4 top-1/2 -translate-y-1/2 z-10 text-white hover:bg-white/20",
              currentIndex === images.length - 1 && "opacity-50 cursor-not-allowed",
            )}
            onClick={() => currentIndex < images.length - 1 && onNavigate(currentIndex + 1)}
            disabled={currentIndex === images.length - 1}
          >
            <ChevronRight className="h-6 w-6" />
          </Button>
        </>
      )}

      {/* Controls */}
      <div className="absolute bottom-4 left-1/2 -translate-x-1/2 z-10">
        <div className="flex items-center gap-2 bg-black/50 backdrop-blur-sm rounded-lg p-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleZoomOut}
            disabled={zoom <= 1}
            className="text-white hover:bg-white/20 disabled:opacity-50"
          >
            <ZoomOut className="h-4 w-4" />
          </Button>
          <span className="text-white text-sm px-2 min-w-[60px] text-center">{Math.round(zoom * 100)}%</span>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleZoomIn}
            disabled={zoom >= 3}
            className="text-white hover:bg-white/20 disabled:opacity-50"
          >
            <ZoomIn className="h-4 w-4" />
          </Button>
          <div className="w-px h-6 bg-white/30 mx-1" />
          <Button variant="ghost" size="sm" onClick={handleRotate} className="text-white hover:bg-white/20">
            <RotateCw className="h-4 w-4" />
          </Button>
          <div className="w-px h-6 bg-white/30 mx-1" />
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onDownload(currentImage.url, currentImage.filename)}
            className="text-white hover:bg-white/20"
          >
            <Download className="h-4 w-4" />
          </Button>
          <div className="w-px h-6 bg-white/30 mx-1" />
          <Button
            variant="ghost"
            size="sm"
            onClick={toggleLike}
            className="text-white hover:bg-white/20"
          >
            <Heart
              className={cn("h-4 w-4", isCurrentLiked ? "text-red-500 fill-red-500" : "")}
              fill={isCurrentLiked ? "currentColor" : "none"}
            />
          </Button>
        </div>
      </div>

      {/* Image Counter */}
      {images.length > 1 && (
        <div className="absolute top-4 right-20 z-10">
          <div className="bg-black/50 backdrop-blur-sm rounded-lg px-3 py-1">
            <span className="text-white text-sm">
              {currentIndex + 1} of {images.length}
            </span>
          </div>
        </div>
      )}

      {/* Main Image */}
      <div
        className="absolute inset-0 flex items-center justify-center p-16 cursor-move"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onClick={(e) => {
          // Close on background click, but not on image click
          if (e.target === e.currentTarget) {
            onClose()
          }
        }}
      >
        <img
          ref={imageRef}
          src={`${apiBase}/remote-image${currentImage.url}`}
          alt={currentImage.filename}
          className="max-w-full max-h-full object-contain transition-transform duration-200 select-none"
          style={{
            transform: `scale(${zoom}) rotate(${rotation}deg) translate(${imagePosition.x / zoom}px, ${imagePosition.y / zoom}px)`,
            cursor: zoom > 1 ? (isDragging ? "grabbing" : "grab") : "default",
            visibility: isImageLoading ? "hidden" : "visible",
          }}
          draggable={false}
          onLoad={() => setIsImageLoading(false)}
          onError={() => setIsImageLoading(false)}
        />
      </div>

      {/* Loading indicator */}
      {isImageLoading && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-white opacity-50" />
        </div>
      )}

      {/* Instructions */}
      <div className="absolute bottom-4 right-4 z-10">
        <div className="bg-black/50 backdrop-blur-sm rounded-lg p-3 text-white text-xs space-y-1 max-w-48">
          <p>
            <kbd className="bg-white/20 px-1 rounded">←→</kbd> Navigate
          </p>
          <p>
            <kbd className="bg-white/20 px-1 rounded">Esc</kbd> Close
          </p>
          <p>
            <kbd className="bg-white/20 px-1 rounded">D</kbd> Download
          </p>
          {zoom > 1 && <p>Drag to pan</p>}
        </div>
      </div>
    </div>
  )
}
