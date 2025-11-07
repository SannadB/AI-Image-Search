"use client"

import type React from "react"

import { useState, useCallback, useEffect, useMemo, useRef } from "react"
import { Search, ImageIcon, Download, ImagesIcon, Eye, Upload, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { useToast } from "@/hooks/use-toast"
import { Slider } from "@/components/ui/slider"
import { Label } from "@/components/ui/label"
import { Lightbox } from "@/components/ui/lightbox"
import MaintenanceNotice from "@/components/MaintenanceNotice"
import { LogoutButton } from "@/components/ui/logout-button"
import { FOLDER_TO_GROUPS, navItems } from "@/lib/constants"
import Link from "next/link"
import { usePathname } from "next/navigation"
import Footer from "@/components/ui/footer";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Badge } from "@/components/ui/badge"
import { LazyLoadImage } from "react-lazy-load-image-component";
import "react-lazy-load-image-component/src/effects/blur.css";

interface SearchResult {
  filename: string
  similarity: number
  url: string
  size_mb: number
  compressed_image_url: string
}

interface Stats {
  total_images: number
  device: string
}

interface SearchSuggestion {
  name: string
  display_name: string
}

export default function ImageSearchApp() {
  const [inputValue, setInputValue] = useState("")
  const [lastSearchQuery, setLastSearchQuery] = useState("")
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [isSearching, setIsSearching] = useState(false)
  const [stats, setStats] = useState<Stats>({ total_images: 0, device: "cpu" })
  const [topK, setTopK] = useState(10)
  const [similarityThreshold, setSimilarityThreshold] = useState(0.2)
  const [hasSearched, setHasSearched] = useState(false)
  const [suggestions, setSuggestions] = useState<SearchSuggestion[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const suggestionRef = useRef<HTMLDivElement>(null)
  const [cursorPosition, setCursorPosition] = useState(0)

  // Image upload states
  const [uploadedImage, setUploadedImage] = useState<File | null>(null)
  const [uploadPreview, setUploadPreview] = useState<string | null>(null)
  const [imageSearchLoading, setImageSearchLoading] = useState(false)
  const [imageSearchResults, setImageSearchResults] = useState<SearchResult[]>([])
  const [hasImageSearched, setHasImageSearched] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [lightboxOpen, setLightboxOpen] = useState(false)
  const [lightboxImages, setLightboxImages] = useState<SearchResult[]>([])
  const [lightboxIndex, setLightboxIndex] = useState(0)
  const [lightboxSearchQuery, setLightboxSearchQuery] = useState<string | undefined>()

  const [selectedFolders, setSelectedFolders] = useState<string[]>([])
  const [statsLoaded, setStatsLoaded] = useState(false)

  const { toast } = useToast()
  const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL

  const isBackendOffline = useMemo(() => stats.device === "backend offline", [stats.device])
  const isBackendConnected = useMemo(
    () => stats.device !== "backend offline" && stats.device !== "cpu" && stats.device !== "cuda",
    [stats.device]
  )

  const fetchStats = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/stats`)
      if (response.ok) {
        const data = await response.json()
        setStats(data)
      } else {
        setStats({ total_images: 0, device: "backend offline" })
      }
    } catch {
      setStats({ total_images: 0, device: "backend offline" })
    } finally {
      setStatsLoaded(true)
    }
  }, [])

  const handleSearch = useCallback(async () => {
    console.log("handleSearch called", inputValue)
    if (isBackendOffline) {
      toast({
        title: "Backend Server Required",
        description: "Please start the backend server first",
        variant: "destructive",
      })
      return
    }

    if (!inputValue.trim()) {
      toast({
        title: "Search Query Required",
        description: "Please enter a search query",
        variant: "destructive",
      })
      return
    }

    if (selectedFolders.length === 0) {
      toast({
        title: "No Folder Selected",
        description: "Please select at least one folder to search in.",
        variant: "destructive",
      })
      return
    }

    setIsSearching(true)
    setHasSearched(true)
    setLastSearchQuery(inputValue.trim())

    const formData = new FormData()
    formData.append("query", inputValue.trim())
    formData.append("top_k", topK.toString())
    formData.append("similarity_threshold", similarityThreshold.toString())

    // Append selected folders
    selectedFolders.forEach((folder) => {
      formData.append("selected_folders", folder)
    })

    try {
      const response = await fetch(`${API_BASE}/search`, {
        method: "POST",
        body: formData,
      })

      if (response.ok) {
        const data = await response.json()
        setSearchResults(data.results)
        toast({
          title: "Search Complete",
          description: `Found ${data.total_found} matching images`,
        })
      } else {
        throw new Error("Search failed")
      }
    } catch {
      toast({
        title: "Search Failed",
        description: "Failed to search images",
        variant: "destructive",
      })
    } finally {
      setIsSearching(false)
    }
  }, [inputValue, topK, similarityThreshold, isBackendOffline, toast, selectedFolders])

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



  const openLightbox = useCallback(
    (images: SearchResult[], index: number, searchQuery?: string) => {
      setLightboxImages(images)
      setLightboxIndex(index)
      setLightboxSearchQuery(searchQuery)
      setLightboxOpen(true)
    },
    []
  )

  const closeLightbox = useCallback(() => {
    setLightboxOpen(false)
    setLightboxImages([])
    setLightboxIndex(0)
    setLightboxSearchQuery(undefined)
  }, [])

  const getCurrentWord = (text: string, position: number) => {
    const words = text.slice(0, position).split(' ')
    return words[words.length - 1]
  }

  const fetchSuggestions = async (prefix: string) => {
    try {
      const response = await fetch(`${API_BASE}/suggest-names/${prefix}`)
      if (response.ok) {
        const data = await response.json()
        setSuggestions(data.suggestions)
        setShowSuggestions(true)
      }
    } catch (error) {
      console.error('Error fetching suggestions:', error)
    }
  }

  const handleInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const newValue = e.target.value
    const cursorPos = e.target.selectionStart || 0
    setCursorPosition(cursorPos)
    setInputValue(newValue)

    const currentWord = getCurrentWord(newValue, cursorPos)
    if (currentWord.startsWith('@') && currentWord.length > 1) {
      fetchSuggestions(currentWord.slice(1))
    } else {
      setShowSuggestions(false)
    }
   
  
  }, [])

   const handleSuggestionClick = (suggestion: SearchSuggestion) => {
    if (inputRef.current) {
      const words = inputValue.split(' ')
      const currentWordIndex = inputValue.slice(0, cursorPosition).split(' ').length - 1
      words[currentWordIndex] = suggestion.display_name
      
      const newValue = words.join(' ')
      setInputValue(newValue)
      setShowSuggestions(false)
      inputRef.current.focus()
    }
  }

  const handleKeyPress = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "Enter") handleSearch()
    },
    [handleSearch]
  )

  const handleTopKChange = useCallback((value: number[]) => {
    setTopK(value[0])
  }, [])

  const handleSimilarityChange = useCallback((value: number[]) => {
    setSimilarityThreshold(value[0])
  }, [])

  const searchByImage = useCallback(
    async (imageFile: File) => {
      setImageSearchLoading(true)
      setHasImageSearched(true)

      try {
        const formData = new FormData()
        formData.append("image", imageFile)
        formData.append("top_k", '20')
        formData.append("similarity_threshold", similarityThreshold.toString())

        // Append selected folders
        selectedFolders.forEach((folder) => {
          formData.append("selected_folders", folder)
        })

        const response = await fetch(`${API_BASE}/search-by-image`, {
          method: "POST",
          body: formData,
        })

        if (response.ok) {
          const data = await response.json()
          setImageSearchResults(data.results)
          toast({
            title: "Image Search Complete",
            description: `Found ${data.total_found} similar images`,
          })
        } else {
          throw new Error("Image search failed")
        }
      } catch {
        toast({
          title: "Image Search Failed",
          description: "Failed to search similar images",
          variant: "destructive",
        })
      } finally {
        setImageSearchLoading(false)
      }
    },
    [topK, similarityThreshold, selectedFolders, toast],
  )

  const handleImageUpload = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0]
      if (file) {
        // Validate file type
        if (!file.type.startsWith("image/")) {
          toast({
            title: "Invalid File",
            description: "Please select an image file",
            variant: "destructive",
          })
          return
        }

        // Validate file size (max 10MB)
        if (file.size > 10 * 1024 * 1024) {
          toast({
            title: "File Too Large",
            description: "Please select an image smaller than 10MB",
            variant: "destructive",
          })
          return
        }

        setUploadedImage(file)

        // Create preview
        const reader = new FileReader()
        reader.onload = (e) => {
          setUploadPreview(e.target?.result as string)
        }
        reader.readAsDataURL(file)
      }
    },
    [toast],
  )

  const clearImageUpload = useCallback(() => {
    setUploadedImage(null)
    setUploadPreview(null)
    setImageSearchResults([])
    setHasImageSearched(false)
    if (fileInputRef.current) {
      fileInputRef.current.value = ""
    }
  }, [])

  const handleImageSearch = useCallback(() => {
    if (uploadedImage) {
      searchByImage(uploadedImage)
    }
  }, [uploadedImage, searchByImage])

  useEffect(() => {
    fetchStats()
  }, [fetchStats])


  const user = useMemo(() => {
    const userData = localStorage.getItem("user_data")
    return userData ? JSON.parse(userData) : null
  }, [])

  const allowedFolders = useMemo(() => {
    if (user && Array.isArray(user.user_groups)) {
      return Object.entries(FOLDER_TO_GROUPS)
        .filter(([folder, groupIds]) =>
          groupIds.some((id) => user.user_groups.includes(id))
        )
        .map(([folder]) => folder)
    }
    return []
  }, [user])

  useEffect(() => {
    if (allowedFolders.length > 0) {
      setSelectedFolders(allowedFolders)
    }
  }, [allowedFolders])

  const pathname = usePathname()

  if (!statsLoaded) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-indigo-100">
        <div className="flex items-center space-x-3 text-gray-700">
          <div className="h-5 w-5 border-2 border-gray-300 border-t-blue-600 rounded-full animate-spin" />
          <span>Loading…</span>
        </div>
      </div>
    )
  }

  if (isBackendOffline) {
    return <MaintenanceNotice />
  }

  // const toggleLike = useCallback(
  //   async (filename: string) => {
  //     try {
  //       if (!user || !user.uidnumber) {
  //         toast({ title: "Login required", description: "Please sign in to like images", variant: "destructive" })
  //         return
  //       }
  //       const response = await fetch(`${API_BASE}/likes/toggle`, {
  //         method: "POST",
  //         headers: { "Content-Type": "application/json" },
  //         body: JSON.stringify({ user_id: user.uidnumber, filename }),
  //       })
  //       if (response.ok) {
  //         const data = await response.json()
  //         toast({ title: data.liked ? "Liked" : "Unliked", description: filename })
  //       } else {
  //         toast({ title: "Action failed", description: "Unable to update like", variant: "destructive" })
  //       }
  //     } catch {
  //       toast({ title: "Network error", description: "Unable to update like", variant: "destructive" })
  //     }
  //   },
  //   [API_BASE, toast, user]
  // )

  return (
    <div className="min-h-screen flex flex-col bg-gradient-to-br from-blue-50 to-indigo-100">
      <header className="bg-white/80 backdrop-blur-sm border-b border-gray-200 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-4">
            {/* Logo and Title */}
            <div className="flex items-center space-x-3">
              <ImagesIcon className="h-9 w-9 text-blue-600" />
              <span className="text-2xl font-semibold text-gray-800">AI Image Search</span>
            </div>

            {/* Navigation Links */}
            <nav className="flex items-center space-x-2">
              {navItems.map((item) => {
                const isActive = pathname === item.href
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`px-3 py-2 rounded-md text-sm font-medium transition ${isActive
                      ? 'bg-blue-100 text-blue-700'
                      : 'text-gray-700 hover:bg-blue-50 hover:text-blue-600'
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

          {/* Offline banner removed; handled by MaintenanceNotice gate */}

          {isBackendConnected && (
            <Card className="border-green-200 bg-green-50">
              <CardContent className="flex items-center p-4">
                <div className="h-3 w-3 rounded-full bg-green-500 mr-3" />
                <div>
                  <p className="text-green-800 font-medium">Backend Server Connected</p>
                  <p className="text-green-600 text-sm">Ready to search images</p>
                </div>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardContent className="flex items-center p-6">
              <ImageIcon className="h-8 w-8 text-blue-600 mr-3" />
              <div>
                <p className="text-2xl font-bold">{stats.total_images}</p>
                <p className="text-sm text-gray-600">Total Images</p>
              </div>
            </CardContent>
          </Card>

          <Tabs defaultValue="search" className="w-full" onValueChange={(value) => {
            if (value === "search") {
              // Clear image search results
              clearImageUpload();
            } else if (value === "image-search") {
              // Clear text search results
              setSearchResults([]);
              setHasSearched(false);
              setInputValue("");
              setLastSearchQuery("");
            }
          }}>
            <TabsList className="grid w-full grid-cols-2">
              <TabsTrigger value="search">Text Search</TabsTrigger>
              <TabsTrigger value="image-search">Image Search</TabsTrigger>
            </TabsList>

            <TabsContent value="search" className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle>Search Your Images</CardTitle>
                  <CardDescription>Enter a natural language query to find matching images</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex gap-2">
                    <Input
                      ref={inputRef}
                      placeholder="e.g., 'birthday party at beach' or '@name'"
                      value={inputValue}
                      onChange={handleInputChange}
                      onKeyPress={handleKeyPress}
                      className="flex-1"
                      disabled={isSearching}
                    />
                    <Button onClick={handleSearch} disabled={isSearching}>
                      <Search className="h-4 w-4 mr-2" />
                      {isSearching ? "Searching..." : "Search"}
                    </Button>
                  </div>

                  {/* Suggestions dropdown */}
                  {showSuggestions && suggestions.length > 0 && (
                    <div
                      ref={suggestionRef}
                      className="absolute z-50 w-full mt-1 bg-white rounded-md shadow-lg border border-gray-200 max-h-60 overflow-auto"
                    >
                      {suggestions.map((suggestion) => (
                        <div
                          key={suggestion.name}
                          className="px-4 py-2 hover:bg-blue-50 cursor-pointer flex items-center space-x-2"
                          onClick={() => handleSuggestionClick(suggestion)}
                        >
                          <div className="flex-1">
                            <div className="text-sm font-medium">{suggestion.display_name}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label>Max Results: {topK}</Label>
                      <Slider value={[topK]} onValueChange={handleTopKChange} max={50} min={1} step={1} />
                    </div>
                    <div className="space-y-2">
                      <Label>Select Folders to Search</Label>
                      <div className="flex flex-col gap-1">
                        {allowedFolders.length === 0 ? (
                          <span className="text-gray-400 text-sm">No folders available for your account.</span>
                        ) : (
                          allowedFolders.map((folder) => (
                            <label key={folder} className="flex items-center gap-2 text-gray-700">
                              <input
                                type="checkbox"
                                checked={selectedFolders.includes(folder)}
                                onChange={() => {
                                  setSelectedFolders((prev) =>
                                    prev.includes(folder)
                                      ? prev.filter((f) => f !== folder)
                                      : [...prev, folder]
                                  )
                                }}
                                className="accent-blue-600"
                              />
                              {folder}
                            </label>
                          ))
                        )}
                      </div>
                    </div>

                    {user && user.uidnumber === "63947" && (<div className="space-y-2">
                      <Label>Similarity Threshold: {(similarityThreshold * 100).toFixed(0)}%</Label>
                      <Slider
                        value={[similarityThreshold]}
                        onValueChange={handleSimilarityChange}
                        max={0.8}
                        min={0.05}
                        step={0.05}
                      />
                      <p className="text-xs text-gray-500">
                        Lower = more results, Higher = more precise matches
                      </p>
                    </div>)}



                  </div>
                </CardContent>
              </Card>

              {searchResults.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Search className="h-5 w-5" />
                      Search Results
                    </CardTitle>
                    <CardDescription>
                      Found {searchResults.length} matching images for "{lastSearchQuery}"
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
                      {searchResults.map((result, index) => {
                        // Generate random heights for Pinterest-style staggered effect
                        const heights = [300, 350, 280, 320, 240, 360, 220, 380];
                        const randomHeight = heights[index % heights.length];

                        return (
                          <div
                            key={`${result.filename}-${index}`}
                            className="group cursor-pointer"
                            onClick={() => openLightbox(searchResults, index, lastSearchQuery)}
                          >
                            <div
                              className="relative w-full rounded-xl overflow-hidden bg-gray-100 shadow-md hover:shadow-2xl transition-all duration-300 group-hover:scale-[1.02] group-hover:-translate-y-1"
                              style={{minHeight: `100px` }}
                            >
                              <LazyLoadImage
                                src={`${API_BASE}${result.compressed_image_url}`}
                                // src={`${API_BASE}${result.url.replace("/images/", "/compressedimages/")}`}
                                alt={result.filename}
                                effect="blur"
                                className="w-full h-full object-contain"
                                // loading="lazy"
                                // height={randomHeight}
                                // width="100%"
                                decoding="async"
                                placeholderSrc="/placeholder.jpg" // show while loading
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
                                downloadImage(result.url, result.filename)
                              }}
                            >
                              <Download className="h-4 w-4 text-gray-700" />
                            </Button>
                          </div> */}

                              {/* Like button - top left */}
                              {/* <div className="absolute top-3 left-3 opacity-0 group-hover:opacity-100 transition-all duration-300 transform translate-y-1 group-hover:translate-y-0">
                            <Button
                              size="sm"
                              variant="secondary"
                              className="h-9 w-9 p-0 bg-white/95 hover:bg-white backdrop-blur-md shadow-lg rounded-full border-0"
                              onClick={(e) => {
                                e.stopPropagation()
                                toggleLike(result.filename)
                              }}
                            >
                              <Heart className="h-4 w-4 text-red-500" />
                            </Button>
                          </div> */}

                              {/* Gradient overlay with info */}
                              <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                                <div className="absolute bottom-0 left-0 right-0 p-4">
                                  <p className="text-white text-sm font-semibold truncate mb-1 drop-shadow-lg">
                                    {result.filename}
                                  </p>
                                  <div className="flex items-center justify-between">
                                    <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-white/20 text-white backdrop-blur-sm">
                                      {result.filename.split(".").pop()?.toUpperCase()}
                                    </span>
                                    <div className="flex items-center gap-1 text-white/90 text-xs">
                                      <Eye className="h-3 w-3" />
                                      <span>View</span>
                                    </div>
                                  </div>

                                  {/* Similarity score as a subtle badge */}
                                  <div className="mt-2">
                                    <div className="inline-flex items-center px-2 py-1 rounded-full text-xs bg-blue-500/20 text-blue-100 backdrop-blur-sm">
                                      {(result.similarity * 100).toFixed(1)}% match
                                    </div>
                                  </div>
                                </div>
                              </div>

                              {/* Subtle Pinterest-style hover effect */}
                              <div className="absolute inset-0 bg-black/5 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </CardContent>
                </Card>
              )}

              {searchResults.length === 0 && hasSearched && !isSearching && lastSearchQuery !== "" && (
                <Card>
                  <CardContent className="text-center py-16">
                    <Search className="h-16 w-16 mx-auto mb-4 text-gray-300" />
                    <h3 className="text-lg font-medium text-gray-900 mb-2">No Results Found</h3>
                    <p className="text-gray-500 mb-4">
                      No images matched your search for "{lastSearchQuery}"
                      {similarityThreshold > 0.2 && (
                        <span className="block text-sm text-orange-600 mt-1">
                          (Similarity threshold: {(similarityThreshold * 100).toFixed(0)}% might be too high)
                        </span>
                      )}
                    </p>
                    <div className="text-sm text-gray-400 space-y-1">
                      <p>• Try different keywords or phrases</p>
                      <p>• Lower the similarity threshold (currently {(similarityThreshold * 100).toFixed(0)}%)</p>
                      <p>• Ensure your images are properly indexed</p>
                      <p>• Check if selected folders contain relevant images</p>
                    </div>
                  </CardContent>
                </Card>
              )}
            </TabsContent>

            <TabsContent value="image-search" className="space-y-6">
              {/* Image Upload Form */}
              <Card>
                <CardHeader>
                  <CardTitle>Search Similar Images</CardTitle>
                  <CardDescription>Upload an image to find visually similar images in your collection</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-4">
                    {/* Upload Area */}
                    <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-gray-400 transition-colors">
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept="image/*"
                        onChange={handleImageUpload}
                        className="hidden"
                      />

                      {uploadPreview ? (
                        <div className="space-y-4">
                          <div className="flex justify-center">
                            <div className="relative inline-block">
                              <img
                                src={uploadPreview || "/placeholder.svg"}
                                alt="Upload preview"
                                className="rounded-lg shadow-md"
                                style={{ height: "300px", width: "auto" }}
                              />
                              <Button
                                size="sm"
                                variant="destructive"
                                className="absolute top-2 right-2 h-6 w-6 p-0 rounded-full"
                                onClick={clearImageUpload}
                              >
                                <X className="h-3 w-3" />
                              </Button>
                            </div>
                          </div>

                          <div className="space-y-2">
                            <p className="text-sm text-gray-600">
                              {uploadedImage?.name} ({Math.round((uploadedImage?.size || 0) / 1024)} KB)
                            </p>
                            <div className="flex space-x-2 justify-center">
                              <Button onClick={handleImageSearch} disabled={imageSearchLoading || isBackendOffline}>
                                {imageSearchLoading ? (
                                  <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
                                ) : (
                                  <Search className="h-4 w-4 mr-2" />
                                )}
                                Find Similar Images
                              </Button>
                              <Button variant="outline" onClick={() => fileInputRef.current?.click()}>
                                <Upload className="h-4 w-4 mr-2" />
                                Change Image
                              </Button>
                            </div>
                          </div>
                        </div>

                      ) : (
                        <div className="space-y-4">
                          <ImageIcon className="h-12 w-12 text-gray-400 mx-auto" />
                          <div>
                            <Button onClick={() => fileInputRef.current?.click()} disabled={isBackendOffline}>
                              <Upload className="h-4 w-4 mr-2" />
                              Upload Image
                            </Button>
                            <p className="text-sm text-gray-500 mt-2">
                              Upload an image to find similar images in your collection
                            </p>
                            <p className="text-xs text-gray-400 mt-1">Supports JPG, PNG, HEIC, WebP (max 10MB)</p>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Image Search Results */}
              {hasImageSearched && (
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <ImageIcon className="h-5 w-5" />
                      Similar Images
                    </CardTitle>
                    <CardDescription>
                      {imageSearchResults.length > 0
                        ? `Found ${imageSearchResults.length} similar images`
                        : imageSearchLoading
                          ? "Searching..."
                          : "No similar images found"}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    {imageSearchResults.length === 0 && hasImageSearched && !imageSearchLoading && uploadedImage != null && (
                      <div className="text-center py-16">
                        <ImageIcon className="h-16 w-16 mx-auto mb-4 text-gray-300" />
                        <h3 className="text-lg font-medium text-gray-900 mb-2">No Similar Images Found</h3>
                        <p className="text-gray-500 mb-4">No images matched your uploaded image</p>
                        <div className="text-sm text-gray-400 space-y-1">
                          <p>• Try uploading a different image</p>
                          <p>• Lower the similarity threshold in settings</p>
                          <p>• Ensure your images are properly indexed</p>
                        </div>
                      </div>
                    )}

                    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
                      {imageSearchResults.map((result, index) => {
                        // Generate random heights for Pinterest-style staggered effect
                        const heights = [300, 350, 280, 320, 240, 360, 220, 380];
                        const randomHeight = heights[index % heights.length];

                        return (
                          <div
                            key={`${result.filename}-${index}`}
                            className="group cursor-pointer"
                            onClick={() => openLightbox(imageSearchResults, index, lastSearchQuery)}
                          >
                            <div
                              className="relative w-full rounded-xl overflow-hidden bg-gray-100 shadow-md hover:shadow-2xl transition-all duration-300 group-hover:scale-[1.02] group-hover:-translate-y-1"
                              style={{ height: `${randomHeight}px` }}
                            >
                              <LazyLoadImage
                                src={`${API_BASE}${result.compressed_image_url}`}
                                alt={result.filename}
                                effect="blur"
                                className="w-full h-full object-cover"
                                height={randomHeight}
                                width="100%"
                                decoding="async"
                                placeholderSrc="/placeholder.jpg" // show while loading
                                onError={(e: React.SyntheticEvent<HTMLImageElement, Event>) => {
                                  e.currentTarget.onerror = null; // prevent infinite loop
                                  e.currentTarget.src = "/placeholder.jpg"; // fallback if load fails
                                }}
                              />
                              <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                                <div className="absolute bottom-0 left-0 right-0 p-4">
                                  <p className="text-white text-sm font-semibold truncate mb-1 drop-shadow-lg">
                                    {result.filename}
                                  </p>
                                  <div className="flex items-center justify-between">
                                    <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-white/20 text-white backdrop-blur-sm">
                                      {result.filename.split(".").pop()?.toUpperCase()}
                                    </span>
                                    <div className="flex items-center gap-1 text-white/90 text-xs">
                                      <Eye className="h-3 w-3" />
                                      <span>View</span>
                                    </div>
                                  </div>

                                  {/* Similarity score as a subtle badge */}
                                  <div className="mt-2">
                                    <div className="inline-flex items-center px-2 py-1 rounded-full text-xs bg-blue-500/20 text-blue-100 backdrop-blur-sm">
                                      {(result.similarity * 100).toFixed(1)}% match
                                    </div>
                                  </div>
                                </div>
                              </div>

                              {/* Subtle Pinterest-style hover effect */}
                              <div className="absolute inset-0 bg-black/5 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </CardContent>
                </Card>
              )}
            </TabsContent>

          </Tabs>



          <Lightbox
            isOpen={lightboxOpen}
            onClose={closeLightbox}
            images={lightboxImages}
            currentIndex={lightboxIndex}
            onNavigate={setLightboxIndex}
            onDownload={downloadImage}
            apiBase={API_BASE ?? ""}
            searchQuery={lightboxSearchQuery ?? ""}
          />
        </div>
      </main>
      <Footer />
    </div>
  )
}