"use client"

import { useState, useEffect, useMemo, useCallback, useRef } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useToast } from "@/hooks/use-toast"
import { LogoutButton } from "@/components/ui/logout-button"
import { Search, Download, ImagesIcon, Eye, ImageIcon, Loader2 } from "lucide-react"
import { SingleImageLightbox } from "@/components/ui/single-image-lightbox"
import { usePathname } from "next/navigation"
import Link from "next/link"
import Footer from "@/components/ui/footer"
import { Lightbox } from "@/components/ui/lightbox"
import { navItems } from "@/lib/constants"
import { LazyLoadImage } from "react-lazy-load-image-component";
import "react-lazy-load-image-component/src/effects/blur.css";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL
const IMAGES_PER_PAGE = 20

interface LikedImageItem {
    filename: string
    url: string
    compressed_image_url: string
    liked_at?: number
}

export default function LikedImagesPage() {
    const [likedImages, setLikedImages] = useState<LikedImageItem[]>([])
    const [loading, setLoading] = useState(true)
    const [searchTerm, setSearchTerm] = useState("")
    const [lightboxOpen, setLightboxOpen] = useState(false)
    const [currentImageIndex, setCurrentImageIndex] = useState(0)

    // Pagination states for smoother UX on large lists
    const [displayedImages, setDisplayedImages] = useState<LikedImageItem[]>([])
    const [currentPage, setCurrentPage] = useState(1)
    const [loadingMore, setLoadingMore] = useState(false)
    const [hasMore, setHasMore] = useState(true)

    const { toast } = useToast()
    const pathname = usePathname()
    const observerRef = useRef<HTMLDivElement>(null)
    const observerInstanceRef = useRef<IntersectionObserver | null>(null)

    const user = useMemo(() => {
        const userData = typeof window !== "undefined" ? localStorage.getItem("user_data") : null
        return userData ? JSON.parse(userData) : null
    }, [])

    const fetchLikedImages = useCallback(async () => {
        if (!user || !user.uidnumber) {
            setLikedImages([])
            setLoading(false)
            return
        }
        try {
            const res = await fetch(`${API_BASE}/likes/${user.uidnumber}`)
            if (!res.ok) throw new Error("Failed to fetch liked images")
            const data = await res.json()
            const items: LikedImageItem[] = (data?.results || []).map((r: any) => ({
                filename: r.filename,
                url: r.url,
                compressed_image_url: r.compressed_image_url,
                liked_at: r.liked_at,
            }))
            setLikedImages(items)
        } catch (error) {
            console.error("Error fetching liked images:", error)
            toast({ title: "Error", description: "Failed to load liked images", variant: "destructive" })
        } finally {
            setLoading(false)
        }
    }, [toast, user])

    useEffect(() => {
        setLoading(true)
        fetchLikedImages()
    }, [fetchLikedImages])

    // Filter by search term
    const filteredImages = useMemo(() => {
        if (!searchTerm.trim()) return likedImages
        return likedImages.filter((img) => img.filename.toLowerCase().includes(searchTerm.toLowerCase()))
    }, [likedImages, searchTerm])

    // Reset pagination when filters change
    useEffect(() => {
        setCurrentPage(1)
        setLoadingMore(false)
        const initialImages = filteredImages.slice(0, IMAGES_PER_PAGE)
        setDisplayedImages(initialImages)
        setHasMore(filteredImages.length > IMAGES_PER_PAGE)
    }, [filteredImages])

    // Load more images
    const loadMoreImages = useCallback(() => {
        if (loadingMore || !hasMore) return
        setLoadingMore(true)
        requestAnimationFrame(() => {
            const startIndex = currentPage * IMAGES_PER_PAGE
            const endIndex = startIndex + IMAGES_PER_PAGE
            const newImages = filteredImages.slice(startIndex, endIndex)
            if (newImages.length > 0) {
                setDisplayedImages((prev) => [...prev, ...newImages])
                setCurrentPage((prev) => prev + 1)
                setHasMore(endIndex < filteredImages.length)
            } else {
                setHasMore(false)
            }
            setLoadingMore(false)
        })
    }, [currentPage, filteredImages, loadingMore, hasMore])

    // Intersection Observer for infinite scroll
    useEffect(() => {
        if (observerInstanceRef.current) {
            observerInstanceRef.current.disconnect()
        }
        const observer = new IntersectionObserver(
            (entries) => {
                const target = entries[0]
                if (target.isIntersecting && hasMore && !loadingMore) {
                    loadMoreImages()
                }
            },
            { root: null, rootMargin: "200px", threshold: 0.1 },
        )
        observerInstanceRef.current = observer
        if (observerRef.current) {
            observer.observe(observerRef.current)
        }
        return () => {
            if (observerInstanceRef.current) observerInstanceRef.current.disconnect()
        }
    }, [loadMoreImages, hasMore, loadingMore])

    // Download helper (same UX as images page)
    const downloadImage = useCallback(
        async (imageUrl: string, filename: string) => {
          try {
            // Use remote image endpoint for download, matching preview logic
            const remoteUrl = `${API_BASE}/remote-image${imageUrl}`
    
            const response = await fetch(remoteUrl)
            if (response.ok) {
              const blob = await response.blob()
              const url = window.URL.createObjectURL(blob)
              const a = document.createElement("a")
              a.href = url
              a.download = filename
              a.click()
              window.URL.revokeObjectURL(url)
              toast({ title: "Success", description: `Downloaded ${filename}` })
              return
            }
    
            throw new Error("Primary download failed")
          } catch {
            window.open(`${API_BASE}/remote-image${imageUrl}`, "_blank")
            toast({ title: "Opened in New Tab", description: `${filename} opened in new tab` })
          }
        },
        [toast, API_BASE]
    )

    const openLightbox = useCallback((index: number) => {
        setCurrentImageIndex(index)
        setLightboxOpen(true)
    }, [])

    if (loading) {
        return (
            <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center">
                <div className="text-center">
                    <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
                    <p className="text-gray-600">Loading liked images...</p>
                </div>
            </div>
        )
    }

    return (
        <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
            {/* Header */}
            <header className="bg-white/80 backdrop-blur-sm border-b border-gray-200 sticky top-0 z-40">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                    <div className="flex justify-between items-center py-4">
                        {/* Logo and Title */}
                        <div className="flex items-center space-x-3">
                            <ImagesIcon className="h-9 w-9 text-blue-600" />
                            <span className="text-2xl font-semibold text-gray-800">Liked Images</span>
                        </div>

                        {/* Navigation Links */}
                        <nav className="flex items-center space-x-2">
                            {navItems.map((item) => {
                                const isActive = pathname === item.href
                                return (
                                    <Link
                                        key={item.href}
                                        href={item.href}
                                        className={`px-3 py-2 rounded-md text-sm font-medium transition ${isActive ? "bg-blue-100 text-blue-700" : "text-gray-700 hover:bg-blue-50 hover:text-blue-600"
                                            }`}
                                        onClick={isActive ? (e) => e.preventDefault() : undefined}
                                    >
                                        {item.name}
                                    </Link>
                                )
                            })}
                            <LogoutButton />
                        </nav>
                    </div>
                </div>
            </header>

            <main className="flex-1 p-4">
                <div className="max-w-6xl mx-auto space-y-6">

                    {/* Stats Cards */}
                    <div className="grid grid-cols-1 md:grid-cols-1 gap-6 mb-8">
                        <Card>
                            <CardContent className="flex items-center p-6">
                                <ImageIcon className="h-8 w-8 text-blue-600 mr-3" />
                                <div>
                                    <p className="text-2xl font-bold">{likedImages.length}</p>
                                    <p className="text-sm text-gray-600">Total Liked</p>
                                </div>
                            </CardContent>
                        </Card>
                    </div>

                    {/* Controls */}
                    <div className="flex gap-2 mb-8">
                        <div className="relative w-full">
                            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 h-5 w-5" />
                            <Input
                                type="text"
                                placeholder="Search liked images by filename..."
                                value={searchTerm}
                                onChange={(e) => setSearchTerm(e.target.value)}
                                className="pl-10"
                            />
                        </div>
                    </div>

                    {/* Content */}
                    {filteredImages.length === 0 ? (
                        <Card className="text-center py-12">
                            <CardContent>
                                <ImagesIcon className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                                <h3 className="text-lg font-medium text-gray-900 mb-2">
                                    {searchTerm ? "No matching liked images found" : "You haven't liked any images yet"}
                                </h3>
                                <p className="text-gray-500">
                                    {searchTerm ? "Try adjusting your search terms" : "Like images from search or gallery to see them here"}
                                </p>
                            </CardContent>
                        </Card>
                    ) : (
                        <>
                            <div className="mb-4 flex items-center justify-between">
                                <p className="text-sm text-gray-600">Showing {displayedImages.length} of {filteredImages.length} liked images</p>
                            </div>

                            {/* Masonry Grid similar to images page */}
                            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
                                {displayedImages.map((image, index) => {
                                    const heights = [300, 280, 320, 240]
                                    const randomHeight = heights[index % heights.length]
                                    return (
                                        <div
                                            key={`${image.filename}-${index}`}
                                            className="group cursor-pointer"
                                            onClick={() => openLightbox(index)}
                                        >
                                            <div
                                                className="relative w-full rounded-xl overflow-hidden bg-gray-100 shadow-md hover:shadow-2xl transition-all duration-300 group-hover:scale-[1.02] group-hover:-translate-y-1"
                                                style={{ height: `${randomHeight}px` }}
                                            >
                                                <LazyLoadImage
                                                    src={`${API_BASE}${image.compressed_image_url}`}
                                                    alt={image.filename}
                                                    effect="blur"
                                                    className="w-full h-full object-cover"
                                                    // loading="lazy"
                                                    height={randomHeight}
                                                    width="100%"
                                                    decoding="async"
                                                    placeholderSrc="/placeholder.jpg"
                                                    onError={(e: React.SyntheticEvent<HTMLImageElement, Event>) => {
                                                        e.currentTarget.onerror = null; // prevent infinite loop
                                                        e.currentTarget.src = "/placeholder.jpg"; // fallback if load fails
                                                    }}
                                                />

                                                {/* Download button - top right */}
                                                {/* <div className="absolute top-3 right-3 opacity-0 group-hover:opacity-100 transition-all duration-300 transform translate-y-1 group-hover:translate-y-0">
                                                    <Button
                                                        size="sm"
                                                        variant="secondary"
                                                        className="h-9 w-9 p-0 bg-white/95 hover:bg-white backdrop-blur-md shadow-lg rounded-full border-0"
                                                        onClick={(e) => {
                                                            e.stopPropagation()
                                                            downloadImage(image.url, image.filename)
                                                        }}
                                                    >
                                                        <Download className="h-4 w-4 text-gray-700" />
                                                    </Button>
                                                </div> */}

                                                {/* Gradient overlay with info */}
                                                <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                                                    <div className="absolute bottom-0 left-0 right-0 p-4">
                                                        <p className="text-white text-sm font-semibold truncate mb-1 drop-shadow-lg">{image.filename}</p>
                                                        <div className="flex items-center justify-between">
                                                            <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-white/20 text-white backdrop-blur-sm">
                                                                {image.filename.split(".").pop()?.toUpperCase()}
                                                            </span>
                                                            <div className="flex items-center gap-1 text-white/90 text-xs">
                                                                <Eye className="h-3 w-3" />
                                                                <span>View</span>
                                                            </div>
                                                        </div>
                                                    </div>
                                                </div>

                                                {/* Subtle hover effect */}
                                                <div className="absolute inset-0 bg-black/5 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                                            </div>
                                        </div>
                                    )
                                })}
                            </div>

                            {/* Loading indicator for infinite scroll */}
                            {loadingMore && (
                                <div className="flex justify-center items-center py-8">
                                    <Loader2 className="h-8 w-8 animate-spin text-blue-600" />
                                    <span className="ml-2 text-gray-600">Loading more images...</span>
                                </div>
                            )}

                            {/* Intersection observer target */}
                            {hasMore && !loadingMore && displayedImages.length > 0 && (
                                <div ref={observerRef} className="h-20 flex items-center justify-center" style={{ minHeight: "80px" }}>
                                    <span className="text-sm text-gray-500">Scroll for more images</span>
                                </div>
                            )}

                            {/* End of results indicator */}
                            {!hasMore && displayedImages.length > 0 && (
                                <div className="flex justify-center items-center py-8">
                                    <div className="text-center">
                                        <span className="text-gray-500">You've reached the end of the liked images</span>
                                        <p className="text-sm text-gray-400 mt-1">Total: {displayedImages.length} images loaded</p>
                                    </div>
                                </div>
                            )}
                        </>
                    )}
                </div>
            </main>

            {/* <Footer /> */}

            {/* Lightbox */}
            {lightboxOpen && displayedImages.length > 0 && (
                <Lightbox
                    isOpen={lightboxOpen}
                    onClose={() => setLightboxOpen(false)}
                    images={displayedImages}
                    currentIndex={currentImageIndex}
                    onNavigate={setCurrentImageIndex}
                    onDownload={downloadImage}
                    apiBase={API_BASE ?? ""}
                />
            )}
        </div>
    )
}


