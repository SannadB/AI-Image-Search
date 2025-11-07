"use client"

import * as React from "react"
import { X, Download, ZoomIn, ZoomOut, RotateCw, Heart } from "lucide-react"
import { Button } from "@/components/ui/button"
import { toast } from "@/hooks/use-toast"
import { useCallback, useMemo } from "react"
import { cn } from "@/lib/utils"

interface SingleImageLightboxProps {
  isOpen: boolean
  onClose: () => void
  image: { filename: string; url: string }
  onDownload: (url: string, filename: string) => void
  apiBase: string
}

export function SingleImageLightbox({
  isOpen,
  onClose,
  image,
  onDownload,
  apiBase,
}: SingleImageLightboxProps) {
  const [zoom, setZoom] = React.useState(1)
  const [rotation, setRotation] = React.useState(0)
  const [isDragging, setIsDragging] = React.useState(false)
  const [dragStart, setDragStart] = React.useState({ x: 0, y: 0 })
  const [imagePosition, setImagePosition] = React.useState({ x: 0, y: 0 })
  const imageRef = React.useRef<HTMLImageElement>(null)
  const [likedSet, setLikedSet] = React.useState<Set<string>>(new Set())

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

  const isCurrentLiked = !!image && likedSet.has(image.filename)

  const toggleLike = useCallback(async () => {
    try {
      if (!image) return
      if (!user || !user.uidnumber) {
        toast({ title: "Login required", description: "Please sign in to like images", variant: "destructive" })
        return
      }
      const response = await fetch(`${apiBase}/likes/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: user.uidnumber, filename: image.filename }),
      })
      if (response.ok) {
        const data = await response.json()
        toast({ title: data.liked ? "Liked" : "Unliked", description: image.filename })
        setLikedSet((prev) => {
          const next = new Set(prev)
          if (data.liked) next.add(image.filename)
          else next.delete(image.filename)
          return next
        })
      } else {
        toast({ title: "Action failed", description: "Unable to update like", variant: "destructive" })
      }
    } catch {
      toast({ title: "Network error", description: "Unable to update like", variant: "destructive" })
    }
  }, [apiBase, image, user])

  // Reset on open
  React.useEffect(() => {
    setZoom(1)
    setRotation(0)
    setImagePosition({ x: 0, y: 0 })
  }, [image])

  React.useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      switch (e.key) {
        case "Escape":
          onClose()
          break
          case "d":
            case "D":
              if (image) {
                onDownload(image.url, image.filename)
              }
              break
      }
    }

    document.addEventListener("keydown", handleKeyDown)
    return () => document.removeEventListener("keydown", handleKeyDown)
  }, [isOpen, onClose])


  const handleZoomIn = () => setZoom((prev) => Math.min(prev + 0.5, 3))
  const handleZoomOut = () => {
    const newZoom = Math.max(zoom - 0.5, 1)
    setZoom(newZoom)
    if (newZoom === 1) {
      setImagePosition({ x: 0, y: 0 })
    }
  }
  const handleRotate = () => setRotation((prev) => (prev + 90) % 360)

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

  const handleMouseUp = () => setIsDragging(false)

  if (!isOpen || !image) return null

  return (
    <div className="fixed inset-0 z-50 bg-black/90 backdrop-blur-sm">
      <div className="absolute top-0 left-0 right-0 z-10 bg-gradient-to-b from-black/50 to-transparent p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <h2 className="text-white text-lg font-medium truncate max-w-md">{image.filename}</h2>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} className="text-white hover:bg-white/20">
            <X className="h-5 w-5" />
          </Button>
        </div>
      </div>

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
            onClick={() => onDownload(image.url, image.filename)}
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

      {/* Image View */}
      <div
        className="absolute inset-0 flex items-center justify-center p-16 cursor-move"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onClick={(e) => {
          if (e.target === e.currentTarget) onClose()
        }}
      >
        <img
          ref={imageRef}
          src={`${apiBase}/remote-image${image.url}`}
          alt={image.filename}
          className="max-w-full max-h-full object-contain transition-transform duration-200 select-none"
          style={{
            transform: `scale(${zoom}) rotate(${rotation}deg) translate(${imagePosition.x / zoom}px, ${imagePosition.y / zoom}px)`,
            cursor: zoom > 1 ? (isDragging ? "grabbing" : "grab") : "default",
          }}
          draggable={false}
        />
      </div>

      {/* Instructions */}
      <div className="absolute bottom-4 right-4 z-10">
        <div className="bg-black/50 backdrop-blur-sm rounded-lg p-3 text-white text-xs space-y-1 max-w-48">
          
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
