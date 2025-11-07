from io import BytesIO
import io
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from pydantic import BaseModel
import torch
import clip
from facenet_pytorch import MTCNN, InceptionResnetV1
from PIL import Image, ImageOps, UnidentifiedImageError
import os
from pathlib import Path
import json
from typing import List, Optional
import sqlite3
import shutil
from tqdm import tqdm
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging
import signal
import time
from contextlib import contextmanager
import hashlib
import chromadb
from chromadb.config import Settings
import numpy as np
from numpy.linalg import norm
from sklearn.metrics.pairwise import cosine_similarity
from dotenv import load_dotenv

Image.MAX_IMAGE_PIXELS = None  # Disable DecompressionBombError

from backend.smb.smb_client import SMBClient

# Load environment variables from .env.local
load_dotenv('.env.local')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Performance Configuration - Adjust these based on your needs
PERFORMANCE_CONFIG = {
    'IMAGE_LOAD_TIMEOUT': 60,
    'CLIP_PROCESSING_TIMEOUT': 120,
    'FACE_PROCESSING_TIMEOUT': 120,
    'GPU_CLEANUP_INTERVAL': 50,
    'PROGRESS_UPDATE_INTERVAL': 200,
    'MAX_IMAGE_DIMENSION': 12000,
    'MAX_FILE_SIZE_MB': 50,
}

app = FastAPI(title="Image Search API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
# Mount static files for local directories
app.mount("/images", StaticFiles(directory="Images"), name="images")
app.mount("/compressedimages", StaticFiles(directory="CompressedImages"), name="compressedimages")
app.mount("/known_faces", StaticFiles(directory="known_faces"), name="known_faces")

# Global variables for models and embeddings
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
clip_model = None
preprocess_clip = None
mtcnn = None
facenet_model = None
image_embeddings = {}
face_db = {}
image_face_embeddings = {}
image_files = []

# Paths
# Paths - now pointing to root directories
BASE_PATH = Path(".")
IMAGES_PATH = BASE_PATH / "Images"
COMPRESSED_IMAGES_PATH = BASE_PATH / "CompressedImages"
KNOWN_FACES_PATH = BASE_PATH / "known_faces"
CHROMA_DB_PATH = BASE_PATH / "chroma_db"
LIKES_DB_PATH = BASE_PATH / "likes.db"

def normalize_path(image_path):
        abs_path = os.path.abspath(image_path)
        rel_path = os.path.relpath(abs_path, IMAGES_PATH)
        return rel_path.replace("\\", "/")

def dynamic_alpha(context_text):
    word_count = len(context_text.split())
    if word_count >= 4:
        return 0.8  # Strong scene/context influence
    elif word_count == 1:
        return 0.6  # Still some context, but not huge
    else:
        return 0.7  # Medium context


# ------------------------------
# Likes storage (SQLite)
# ------------------------------

def init_likes_db():
    """Initialize the likes SQLite database and tables."""
    conn = sqlite3.connect(str(LIKES_DB_PATH))
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS likes (
                user_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                PRIMARY KEY (user_id, filename)
            )
            """
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_likes_user_id ON likes(user_id)")
        conn.commit()
    finally:
        conn.close()

def toggle_like(user_id: str, filename: str) -> bool:
    """Toggle like for a given user and image. Returns True if now liked, False if unliked."""
    conn = sqlite3.connect(str(LIKES_DB_PATH))
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM likes WHERE user_id=? AND filename=?", (user_id, filename))
        exists = cur.fetchone() is not None
        if exists:
            cur.execute("DELETE FROM likes WHERE user_id=? AND filename=?", (user_id, filename))
            conn.commit()
            return False
        else:
            cur.execute(
                "INSERT OR REPLACE INTO likes(user_id, filename, created_at) VALUES(?,?,?)",
                (user_id, filename, int(time.time())),
            )
            conn.commit()
            return True
    finally:
        conn.close()

def set_like(user_id: str, filename: str, like: bool) -> bool:
    """Explicitly set like/unlike. Returns the resulting like state (True/False)."""
    conn = sqlite3.connect(str(LIKES_DB_PATH))
    try:
        cur = conn.cursor()
        if like:
            cur.execute(
                "INSERT OR REPLACE INTO likes(user_id, filename, created_at) VALUES(?,?,?)",
                (user_id, filename, int(time.time())),
            )
            conn.commit()
            return True
        else:
            cur.execute("DELETE FROM likes WHERE user_id=? AND filename=?", (user_id, filename))
            conn.commit()
            return False
    finally:
        conn.close()

def get_liked_images_for_user(user_id: str):
    """Return list of liked images (with url) for a user, most recent first."""
    conn = sqlite3.connect(str(LIKES_DB_PATH))
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT filename, created_at FROM likes WHERE user_id=? ORDER BY created_at DESC",
            (user_id,),
        )
        rows = cur.fetchall()
        results = [
            {
                "filename": filename,
                "url": f"/images/{filename}",
                "compressed_image_url": f"/compressedimages/{filename}",
                "liked_at": created_at,
            }
            for (filename, created_at) in rows
        ]
        return results
    finally:
        conn.close()

def check_image_integrity(image_path):
    """Check if an image file is valid and can be opened."""
    try:
        with Image.open(image_path) as img:
            img.verify()
        return True, "OK"
    except Exception as e:
        return False, str(e)

@contextmanager
def timeout(seconds):
    """Context manager for timeout functionality with cross-platform support."""
    import platform
    
    if platform.system() == 'Windows':
        # For Windows, we'll skip timeout functionality for now
        # as it's complex to implement properly with threading
        yield
    else:
        # Unix-like systems can use SIGALRM
        def signal_handler(signum, frame):
            raise TimeoutError(f"Operation timed out after {seconds} seconds")
        
        # Set the signal handler and alarm
        old_handler = signal.signal(signal.SIGALRM, signal_handler)
        signal.alarm(seconds)
        try:
            yield
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)

def load_image_with_heic_support(image_bytes: bytes | io.BytesIO | None = None,
                                 image_path: str | Path | None = None,
                                 timeout_seconds: int | None = None):
    """
        Load image (from bytes or file path) with HEIC and OpenCV fallback support.

        Args:
            image_bytes: Raw image bytes or BytesIO (e.g. from SMB, S3, HTTP).
            image_path: Path or string to a local image file.
            timeout_seconds: Optional timeout for image loading.
        Returns:
            PIL.Image object in RGB mode.
        """
    # Use configurable timeout if not specified
    if timeout_seconds is None:
        timeout_seconds = PERFORMANCE_CONFIG['IMAGE_LOAD_TIMEOUT']
    
    try:
        # ---------------------------
        # Case 1: Load from bytes
        # ---------------------------
        if image_bytes is not None:
            try:
                with timeout(timeout_seconds):
                    if isinstance(image_bytes, bytes):
                        image_data = io.BytesIO(image_bytes)
                    else:
                        image_data = image_bytes
                        image_data.seek(0)

                    image = Image.open(image_data).convert("RGB")

                    # Resize if too large
                    max_dim = PERFORMANCE_CONFIG['MAX_IMAGE_DIMENSION']
                    if image.size[0] > max_dim or image.size[1] > max_dim:
                        image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                    return image
            except Exception as e:
                raise RuntimeError(f"Failed to load image from bytes: {e}")

        # ---------------------------
        # Case 2: Load from local path
        # ---------------------------
        elif image_path is not None:
            image_path = Path(image_path).resolve()

            if not image_path.exists():
                raise FileNotFoundError(f"Image file not found: {image_path}")

            file_size = image_path.stat().st_size
            if file_size == 0:
                raise ValueError(f"Image file is empty: {image_path}")

            max_size_bytes = PERFORMANCE_CONFIG['MAX_FILE_SIZE_MB'] * 1024 * 1024
            if file_size > max_size_bytes:
                raise ValueError(f"Image too large ({file_size / (1024*1024):.1f}MB): {image_path}")

            if not os.access(image_path, os.R_OK):
                raise PermissionError(f"Cannot read image file: {image_path}")

            # Try PIL first
            try:
                with timeout(timeout_seconds):
                    image = Image.open(image_path).convert("RGB")
                    if image.size[0] == 0 or image.size[1] == 0:
                        raise ValueError("Image has zero dimensions")

                    max_dim = PERFORMANCE_CONFIG['MAX_IMAGE_DIMENSION']
                    if image.size[0] > max_dim or image.size[1] > max_dim:
                        image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                    return image
            except Exception as pil_error:
                if "cannot identify image file" not in str(pil_error).lower():
                    raise pil_error

            # HEIC fallback
            if image_path.suffix.lower() in ['.heic', '.heif']:
                try:
                    import pillow_heif
                    pillow_heif.register_heif_opener()
                    image = Image.open(image_path).convert("RGB")

                    max_dim = PERFORMANCE_CONFIG['MAX_IMAGE_DIMENSION']
                    if image.size[0] > max_dim or image.size[1] > max_dim:
                        image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                    return image
                except Exception as e:
                    logger.warning(f"HEIC fallback failed for {image_path}: {e}")

            # OpenCV fallback
            try:
                import cv2
                img_array = cv2.imread(str(image_path))
                if img_array is not None and img_array.size > 0:
                    img_array = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
                    image = Image.fromarray(img_array)

                    max_dim = PERFORMANCE_CONFIG['MAX_IMAGE_DIMENSION']
                    if image.size[0] > max_dim or image.size[1] > max_dim:
                        image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                    return image
                else:
                    raise ValueError("OpenCV could not read the image")
            except Exception as e:
                raise RuntimeError(f"All loaders failed for {image_path}: {e}")

        # ---------------------------
        # Case 3: Invalid usage
        # ---------------------------
        else:
            raise ValueError("Either 'image_bytes' or 'image_path' must be provided.")

    except Exception as e:
        logger.error(f"Failed to load image ({image_path or 'in-memory'}): {e}")
        raise
    

def diagnose_failed_images(failed_images_list):
    """Diagnose why certain images failed to load."""
    diagnosis = []
    
    for failed in failed_images_list:
        path = Path(failed['path'])
        info = {
            'path': str(path),
            'exists': path.exists(),
            'size_bytes': path.stat().st_size if path.exists() else 0,
            'extension': path.suffix.lower(),
            'readable': os.access(path, os.R_OK) if path.exists() else False,
            'error': failed['error']
        }
        
        if path.exists():
            is_valid, check_msg = check_image_integrity(path)
            info['valid_image'] = is_valid
            info['check_message'] = check_msg
        
        diagnosis.append(info)
    
    return diagnosis

def get_file_hash(file_path):
    """Calculate a hash of the file to detect changes."""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

class ChromaDBManager:
    """Manages ChromaDB operations for storing and retrieving image embeddings."""
    
    def __init__(self, db_path=CHROMA_DB_PATH):
        """Initialize ChromaDB client and collection."""
        self.db_path = db_path
        self.client = chromadb.PersistentClient(path=str(db_path))

        self.collection = self.client.get_or_create_collection(
            name="image_embeddings",
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity for CLIP embeddings
        )

        # Collection for FaceNet embeddings
        self.face_collection = self.client.get_or_create_collection(
            name="face_embeddings",
            metadata={"hnsw:space": "cosine"}
        )

    def add_embedding(self, image_id, embedding, metadata):
        """Add an embedding to the collection."""
        # Convert tensor to list for storage
        embedding_list = embedding.cpu().numpy().tolist()[0]
        
        self.collection.add(
            ids=[image_id],
            embeddings=[embedding_list],
            metadatas=[metadata]
        )

    def add_face_embedding(self, face_id, embedding, metadata=None):
        """Add a face embedding to ChromaDB."""
        """Upsert a face embedding to ChromaDB to prevent duplicate-ID warnings."""
        embedding_list = embedding.detach().cpu().numpy().flatten().tolist()
        try:
            existing = self.face_collection.get(ids=[face_id])
            if existing and len(existing.get("ids", [])) > 0:
                # Update existing embedding/metadata
                self.face_collection.update(
                    ids=[face_id],
                    embeddings=[embedding_list],
                    metadatas=[metadata or {}]
                )
            else:
                # Insert new
                self.face_collection.add(
                    ids=[face_id],
                    embeddings=[embedding_list],
                    metadatas=[metadata or {}]
                )
        except Exception:
            # Fallback: try update first then add, covering older client versions
            try:
                self.face_collection.update(
                    ids=[face_id],
                    embeddings=[embedding_list],
                    metadatas=[metadata or {}]
                )
            except Exception:
                self.face_collection.add(
                    ids=[face_id],
                    embeddings=[embedding_list],
                    metadatas=[metadata or {}]
                )

    def query_face_embedding(self, embedding, top_k=5, only_database=True):
        """Find nearest neighbors for a face embedding using cosine similarity.
        If only_database=True, ignores known_face reference images."""
        # flatten to numpy
        target_embedding = embedding.detach().cpu().numpy().flatten()

        # fetch all stored embeddings + metadata
        all_data = self.face_collection.get(include=["embeddings", "metadatas"])
        comparisons = []

        for emb, meta in zip(all_data["embeddings"], all_data["metadatas"]):
            # Skip known faces if only_database is True
            if only_database and meta.get("known_face", False):
                continue

            emb = np.array(emb, dtype=np.float32)
            sim = np.dot(target_embedding, emb) / (
                np.linalg.norm(target_embedding) * np.linalg.norm(emb)
            )
            comparisons.append({"path": meta.get("path"), "similarity": float(sim)})

        # sort highest similarity first
        comparisons = sorted(comparisons, key=lambda x: x["similarity"], reverse=True)

        return comparisons[:top_k]


    def get_embedding(self, image_id):
        """Get an embedding by image ID."""
        result = self.collection.get(ids=[image_id])
        if result['ids']:
            # Convert list back to tensor
            embedding = torch.tensor(result['embeddings'][0]).unsqueeze(0).to(device)
            metadata = result['metadatas'][0]
            return embedding, metadata
        return None, None
    
    def get_all_embeddings(self):
        """Get all embeddings from the collection."""
        result = self.collection.get(include=['embeddings', 'metadatas'])
        embeddings = {}
        for i, image_id in enumerate(result['ids']):
            # Convert list back to tensor
            embedding = torch.tensor(result['embeddings'][i]).unsqueeze(0).to(device)
            embeddings[image_id] = embedding
        return embeddings, result['metadatas']
    
    def get_all_face_embeddings(self):
        """Get all embeddings from the face collection."""
        result = self.face_collection.get(include=['embeddings', 'metadatas'])
        embeddings = {}
        for i, face_id in enumerate(result['ids']):
            # Convert list back to tensor
            embedding = torch.tensor(result['embeddings'][i]).to(device)
            embeddings[face_id] = embedding
        return embeddings, result['metadatas']


    def check_exists(self, image_id):
        """Check if an embedding exists for the given image ID."""
        result = self.collection.get(ids=[image_id])
        return len(result['ids']) > 0

class ImageSearchEngine:
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.load_models()

        # Assign the globals to instance attributes
        global clip_model, preprocess_clip, mtcnn, facenet_model
        self.clip_model = clip_model
        self.preprocess_clip = preprocess_clip
        self.mtcnn = mtcnn
        self.facenet_model = facenet_model

        self.chroma_db = ChromaDBManager()
        # Face recognition
        self.face_db = {}  # {person_name: embedding tensor}
        self.image_face_embeddings = {}  # {img_path: embedding tensor}

    def load_models(self):
        """Load all ML models."""
        global clip_model, preprocess_clip, mtcnn, facenet_model

        try:
            logger.info("Loading CLIP model...")
            # clip_model, preprocess_clip = clip.load("ViT-L/14", device=self.device)
            clip_model, preprocess_clip = clip.load("ViT-L/14@336px", device=self.device)  # Slowest but most accurate

            logger.info("Loading MTCNN for face detection...")
            mtcnn = MTCNN(image_size=160, margin=0, device=self.device, keep_all=False)

            logger.info("Loading FaceNet model...")
            facenet_model = InceptionResnetV1(pretrained="vggface2").eval().to(self.device)

            logger.info("✅ All models loaded successfully!")
        except Exception as e:
            logger.error(f"❌ Error loading models: {e}")
            raise e

    def compress_images(self, quality: int = 15, max_size: tuple = None):
        """
        Compress images from SMB and save locally under 'CompressedImages' folder.
        Skips compression if the file already exists.

        Args:
            quality (int): JPEG/WebP quality (1–95). Lower = smaller size.
            max_size (tuple): Optional (width, height) to resize before saving.

        Returns:
            list[str]: List of successfully compressed image paths.
        """
        compressed_files = []
        image_paths = []

        try:
            if not smb.connect():
                print("❌ SMB connection failed.")
                return []

            print("📂 Listing remote images...")
            image_paths = smb.list_all_files_recursive('Images')
            print(f'Found {len(image_paths)} image files in total.')

            for path in image_paths:
                try:
                    # Derive local compressed file path
                    rel_path = os.path.relpath(path, "Images")
                    compressed_path = os.path.join("CompressedImages", rel_path)

                    # Skip if compressed file already exists
                    if os.path.exists(compressed_path):
                        compressed_files.append(compressed_path)
                        print(f"{len(compressed_files)}/{len(image_paths)} Skipped (already exists): {compressed_path}")
                        continue

                    # Read image data from SMB
                    file_obj = BytesIO()
                    smb.conn.retrieveFile(smb.share_name, path, file_obj)
                    data = file_obj.getvalue()

                    # Load the image
                    img = Image.open(BytesIO(data))

                    # Optional resize
                    if max_size:
                        img.thumbnail(max_size)

                    # Convert to RGB if saving as JPEG
                    if img.mode in ("RGBA", "P"):
                        img = img.convert("RGB")

                    # Ensure directory exists
                    os.makedirs(os.path.dirname(compressed_path), exist_ok=True)

                    # Save compressed image
                    img.save(compressed_path, format="JPEG", optimize=True, quality=quality)
                    compressed_files.append(compressed_path)

                    print(f"{len(compressed_files)}/{len(image_paths)} Compressed saved at: {compressed_path}")

                except UnidentifiedImageError:
                    print(f"Invalid image skipped: {path}")
                except Exception as e:
                    print(f"Error compressing {path}: {e}")

        finally:
            smb.close()

        print(f"📦 Compressed {len(compressed_files)}/{len(image_paths)} images.")
        return compressed_files


    def generate_clip_embeddings(self):
        """Generate CLIP embeddings for all images stored on SMB with optimized performance using ChromaDB."""
        global image_embeddings, image_files

        try:
            if not smb.connect():
                logger.error("❌ SMB connection failed.")
                return {"failed": [], "new": 0, "updated": 0, "total": 0}

            logger.info("📂 Listing remote images...")
            image_paths = smb.list_all_files_recursive('Images')
            logger.info(f"Found {len(image_paths)} image files in total.")

            # Load existing embeddings
            logger.info("Loading existing embeddings from ChromaDB...")
            existing_embeddings, _ = self.chroma_db.get_all_embeddings()
            image_embeddings = existing_embeddings
            image_files = list(existing_embeddings.keys())
            logger.info(f"Loaded {len(image_embeddings)} existing embeddings from ChromaDB.")

            failed_images, new_images, updated_images = [], 0, 0

            logger.info(f"Checking {len(image_paths)} images for new or updated embeddings...")

            for i, image_path in enumerate(tqdm(image_paths, desc="CLIP Embeddings")):
                try:
                    relative_path = os.path.normpath(image_path).replace("\\", "/")

                    # Fetch SMB file bytes and hash
                    file_obj = BytesIO()
                    smb.conn.retrieveFile(smb.share_name, image_path, file_obj)
                    data = file_obj.getvalue()
                    file_hash = hashlib.md5(data).hexdigest()

                    # Check ChromaDB for existing embedding
                    if relative_path in image_embeddings:
                        stored_metadata = self.chroma_db.collection.get(ids=[relative_path])['metadatas'][0]
                        if stored_metadata.get('file_hash') == file_hash:
                            continue  # unchanged

                        logger.info(f"File modified, regenerating embedding: {relative_path}")
                        updated_images += 1

                    # Load image
                    try:
                        image_pil = Image.open(BytesIO(data)).convert("RGB")
                    except Exception as e:
                        failed_images.append({'path': image_path, 'error': str(e)})
                        continue

                    # CLIP embedding generation
                    image_tensor = preprocess_clip(image_pil).unsqueeze(0).to(device)

                    with torch.no_grad():
                        embedding = clip_model.encode_image(image_tensor)
                    normalized_embedding = embedding / embedding.norm(dim=-1, keepdim=True)

                    # Save to ChromaDB
                    metadata = {'file_path': relative_path, 'file_hash': file_hash}
                    self.chroma_db.add_embedding(relative_path, normalized_embedding, metadata)

                    image_embeddings[relative_path] = normalized_embedding
                    if relative_path not in image_files:
                        image_files.append(relative_path)
                        new_images += 1

                    if device.type == 'cuda' and (i + 1) % PERFORMANCE_CONFIG['GPU_CLEANUP_INTERVAL'] == 0:
                        torch.cuda.empty_cache()

                except Exception as e:
                    failed_images.append({'path': str(image_path), 'error': str(e)})
                    continue

            logger.info(f"✅ New: {new_images}, Updated: {updated_images}, Failed: {len(failed_images)}")
            logger.info(f"✅ Total embeddings in DB: {len(image_embeddings)}")

            return {
                "failed": failed_images,
                "new": new_images,
                "updated": updated_images,
                "total": len(image_embeddings)
            }

        finally:
            try:
                smb.close()
            except Exception:
                pass


    def generate_known_face_embeddings(self):
        """Generate FaceNet embeddings for known faces."""
        valid_exts = [".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tiff", ".tif"]
        face_paths = [p for p in KNOWN_FACES_PATH.rglob("*") if p.suffix.lower() in valid_exts and not p.name.startswith("._")]

        failed_faces = []
        for face_path in tqdm(face_paths, desc="Known Face Embeddings"):
            try:
                img = load_image_with_heic_support(image_path=face_path)
                face_tensor = mtcnn(img)
                if face_tensor is not None: 
                    face_tensor = face_tensor.unsqueeze(0).to(self.device)
                    with torch.no_grad():
                        embedding = facenet_model(face_tensor)
                        embedding = embedding / embedding.norm(dim=-1, keepdim=True)

                    relative_path = str(face_path.relative_to(KNOWN_FACES_PATH))
                    metadata = {"name": face_path.stem.lower(), "path": relative_path, "known_face": True}
                    self.chroma_db.add_face_embedding(face_id=str(face_path.name) + "_known", embedding=embedding, metadata=metadata)
                    self.face_db[face_path.stem.lower()] = [embedding]
            except Exception as e:
                failed_faces.append({"path": str(face_path), "error": str(e)})

        return failed_faces


    def generate_image_face_embeddings(self):
        """Generate FaceNet embeddings for all images stored on SMB, supporting multiple faces per image."""
        
        try:
            if not smb.connect():
                logger.error("❌ SMB connection failed.")
                return {"success": 0, "failed": [], "total": 0}
            
            logger.info("📂 Listing remote images...")
            image_paths = smb.list_all_files_recursive('Images')
            logger.info(f"Found {len(image_paths)} image files in total.")
            
            success_count = 0
            failed_faces = []
            
            for i, image_path in enumerate(tqdm(image_paths, desc="Image Face Embeddings")):
                try:
                    # Fetch image from SMB
                    file_obj = BytesIO()
                    smb.conn.retrieveFile(smb.share_name, image_path, file_obj)
                    file_obj.seek(0)

                    img = load_image_with_heic_support(file_obj)
                    faces = mtcnn(img)

                    if faces is None:
                        continue

                    if faces.ndim == 3:  # single face
                        faces = faces.unsqueeze(0)
                    
                    faces = faces.to(self.device)

                    relative_path = normalize_path(image_path).replace(os.sep, "/")

                    for face_idx, face_tensor in enumerate(faces):
                        with torch.no_grad():
                            embedding = facenet_model(face_tensor.unsqueeze(0))
                            embedding = embedding / embedding.norm(dim=-1, keepdim=True)
                            embedding = embedding.cpu()

                        face_id = f"{relative_path}_face_{face_idx}"

                        metadata = {
                            "name": "",
                            "path": relative_path,
                            "url": f"/images/{relative_path}",
                            "known_face": False
                        }

                        self.chroma_db.add_face_embedding(face_id=face_id, embedding=embedding, metadata=metadata)

                        if relative_path not in self.image_face_embeddings:
                            self.image_face_embeddings[relative_path] = embedding.unsqueeze(0)
                        else:
                            self.image_face_embeddings[relative_path] = torch.cat(
                                [self.image_face_embeddings[relative_path], embedding.unsqueeze(0)], dim=0
                            )

                        success_count += 1

                except Exception as e:
                    failed_faces.append({"path": str(image_path), "error": str(e)})
            
            logger.info(f"✅ Successfully created embeddings for {success_count} faces across {len(image_paths)} images")
            return {"success": success_count, "failed": failed_faces, "total": len(image_paths)}

        finally:
            try:
                smb.close()
            except Exception:
                pass

    
    def search_face(self, name: str = None, top_k: int = 5):
        """Search by person name using FaceNet embeddings."""
        if not name:
            return []
        
        name_normalized = name.lower()
        if name_normalized not in self.face_db or len(self.face_db[name_normalized]) == 0:
            return []

        # Ensure self.face_db[name] is a list of tensors
        embeddings_list = (
            self.face_db[name_normalized]
            if isinstance(self.face_db[name_normalized], list)
            else [self.face_db[name_normalized]]
        )

        target_embedding = torch.stack(embeddings_list).mean(dim=0).unsqueeze(0).to(self.device)
        matches = []
        for rel_path, embeddings in self.image_face_embeddings.items():
            if embeddings is None or len(embeddings) == 0:
                continue
            sims = torch.nn.functional.cosine_similarity(target_embedding, torch.stack(embeddings).to(self.device))
            best_sim = sims.max().item()
            matches.append({"filename": normalize_path(rel_path), "similarity": best_sim, "url": f"/images/{normalize_path(rel_path)}"})

        matches.sort(key=lambda x: x["similarity"], reverse=True)
        return matches[:top_k]

    @staticmethod
    def file_size_mb(path: str) -> float:
            try:
                return round(os.path.getsize(path) / (1024 * 1024), 2)
            except Exception:
                return 0.0

    def search_images(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.2,
        selected_folders: Optional[List[str]] = None,
    ):
        """Search images by known face (name) or by text (CLIP) with folder filtering."""
        
        # logger.info(f"DEBUG: face_db keys={list(self.face_db.keys())[:5]}")
        # logger.info(f"DEBUG: image_face_embeddings keys={list(self.image_face_embeddings.keys())[:5]}")
        # logger.info(f"DEBUG: image_embeddings keys={list(image_embeddings.keys())[:5]}")
        
        results = []

        # Check that embeddings exist
        if not image_embeddings:
            raise HTTPException(
                status_code=400,
                detail="No image embeddings found. Please upload images first.",
            )

        try:
            # --- CASE 1: Search by name in face embeddings ---
            if query.lower() in self.face_db:  # stored embeddings for this person
                similarity_threshold = 0.5  # Higher threshold for face matches
                embeddings_list = (
                    self.face_db[query.lower()]
                    if isinstance(self.face_db[query.lower()], list)
                    else [self.face_db[query.lower()]]
                )
                query_embedding = torch.stack(embeddings_list).mean(dim=0).unsqueeze(0).to(self.device)
                similarities = []
                for img_path, face_embedding in self.image_face_embeddings.items():
                    # Get the top-level folder for the image
                    # Add folder filtering 
                    image_folder = Path(img_path).parts[0]
                    if image_folder not in selected_folders:
                        continue
                        
                    if face_embedding is not None:
                        # Cosine similarity
                        query_vec = query_embedding.cpu().numpy().flatten()
                        face_vec = face_embedding.cpu().numpy().flatten()
                        sim = np.dot(query_vec, face_vec) / (
                            np.linalg.norm(query_vec) * np.linalg.norm(face_vec)
                        )
                        if sim >= similarity_threshold:
                            similarities.append((img_path, sim))

                # Sort descending
                similarities.sort(key=lambda x: x[1], reverse=True)

                results = []
                for img, score in similarities[:top_k]:
                    filename = Path(img).as_posix()  # ensures relative path string like CLIP uses
                    results.append({
                        "filename": filename,
                        "similarity": float(score),
                        "url": f"/images/{filename}",
                        "compressed_image_url": f"/compressedimages/{filename}",
                        "size_mb": search_engine.file_size_mb(str(COMPRESSED_IMAGES_PATH / filename)),
                    })
                return results

            # --- CASE 2: Search by text using CLIP ---
            global clip_model, preprocess_clip
            try:
                text_tokens = clip.tokenize([query]).to(self.device)
                with torch.no_grad():
                    text_embedding = clip_model.encode_text(text_tokens)
                    text_embedding /= text_embedding.norm(dim=-1, keepdim=True)
                # --- If not hybrid, fall back to pure CLIP ---
                results = []
                for filename, image_emb in image_embeddings.items():
                   # Get the top-level folder for the image
                    # Add folder filtering
                    filename = normalize_path(filename)
                    image_folder = Path(filename).parts[0]
                    if image_folder not in selected_folders:
                        continue
                        
                    similarity = torch.cosine_similarity(
                        text_embedding, image_emb.to(self.device)
                    ).item()
                    if similarity > similarity_threshold:
                        results.append({
                            "filename": filename,
                            "similarity": similarity,
                            "url": f"/images/{filename}",
                            "compressed_image_url": f"/compressedimages/{filename}",
                            "size_mb": search_engine.file_size_mb(str(COMPRESSED_IMAGES_PATH / filename)),
                        })

                results.sort(key=lambda x: x["similarity"], reverse=True)
                clip_results = results[:top_k]

            except Exception as e:
                logger.error(f"Error in search: {e}")
                raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

            # --- CASE 3: Hybrid query (face + text) ---
            similarity_threshold = 0.5  # Higher threshold for hybrid matches
            names_in_query = [name for name in self.face_db.keys() if name in query.lower()]
            
            if names_in_query:
                # Remove all names from query to get pure context
                context = query.lower()
                for name in names_in_query:
                    context = context.replace(name, "")
                context = context.strip()
                
                # Precompute embeddings for all names
                name_embeddings = {}
                for name in names_in_query:
                    emb_list = self.face_db[name]
                    if isinstance(emb_list, list):
                        name_emb = torch.stack(emb_list).mean(dim=0).unsqueeze(0).to(self.device)
                    else:
                        name_emb = emb_list.unsqueeze(0).to(self.device)
                    name_embeddings[name] = name_emb
                
                # Precompute context embedding if exists
                context_emb = None
                if context:
                    context_tokens = clip.tokenize([context]).to(self.device)
                    with torch.no_grad():
                        context_emb = clip_model.encode_text(context_tokens)
                        context_emb /= context_emb.norm(dim=-1, keepdim=True)
                
                # Calculate combined scores for all images
                combined_scores = []
                for img_path, face_emb in self.image_face_embeddings.items():
                    # Get the top-level folder for the image
                    # Add folder filtering 
                    image_folder = Path(img_path).parts[0]
                    if image_folder not in selected_folders:
                        continue
                        
                    if face_emb is None:
                        continue
                    
                    # Check which names are present in this image
                    present_names = []
                    name_similarities = {}
                    
                    for name in names_in_query:
                        name_emb = name_embeddings[name]
                        q_vec = name_emb.cpu().numpy().flatten()
                        f_vec = face_emb.cpu().numpy().flatten()
                        sim = np.dot(q_vec, f_vec) / (np.linalg.norm(q_vec) * np.linalg.norm(f_vec))
                        
                        # Consider name present if similarity is above threshold
                        if sim >= similarity_threshold:
                            present_names.append(name)
                            name_similarities[name] = sim
                    
                    # Skip if no names present
                    if not present_names:
                        continue
                    
                    # Calculate presence score (0 to 1)
                    presence_score = len(present_names) / len(names_in_query)
                    
                    # Calculate face similarity (average of all present names)
                    face_sim = sum(name_similarities.values()) / len(name_similarities)
                    
                    # Calculate text similarity if context exists
                    text_sim = None
                    if context_emb is not None and img_path in image_embeddings:
                        text_sim = torch.cosine_similarity(
                            context_emb, image_embeddings[img_path].to(self.device)
                        ).item()
                    
                    # Combine scores with presence boost
                    if text_sim is not None:
                        alpha = dynamic_alpha(context)
                        base_score = alpha * text_sim + (1 - alpha) * face_sim
                    else:
                        base_score = face_sim
                    
                    # Apply presence boost (higher boost for more names present)
                    presence_boost = 0.3 * presence_score  # 30% max boost for all names
                    combined_score = base_score * (1 + presence_boost)
                    
                    if combined_score >= similarity_threshold:
                        filename = Path(img_path).as_posix()
                        combined_scores.append({
                            "filename": filename,
                            "similarity": float(combined_score),
                            "presence_score": float(presence_score),
                            "present_names": present_names,
                            "url": f"/images/{filename}",
                            "compressed_image_url": f"/compressedimages/{filename}",
                            "size_mb": search_engine.file_size_mb(str(COMPRESSED_IMAGES_PATH / filename)),
                        })
                
                # Sort results: first by presence_score (descending), then by similarity (descending)
                combined_scores.sort(key=lambda x: (-x["presence_score"], -x["similarity"]))
                
                # Format results for output
                results = [
                    {
                        "filename": item["filename"],
                        "similarity": item["similarity"],
                        "url": item["url"],
                        "compressed_image_url": item["compressed_image_url"],
                        "size_mb": item["size_mb"],
                    }
                    for item in combined_scores[:top_k]
                ]
                return results
            
            else:
                # Fallback to pure CLIP if no names found
                return clip_results

        
        except Exception as e:
            logger.error(f"Unexpected error in search: {e}")
            raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
    

    def search_by_reference_image(
        self,
        image_pth: str,
        top_k: int = 5,
        alpha: float = 0.5,
    ):
        """
        Find images similar to the uploaded reference image using both CLIP and FaceNet embeddings.
        Combines results with a weighted score. Skips the uploaded reference image and deduplicates.
        """

        # --- Load and preprocess reference image ---
        img = load_image_with_heic_support(image_path=Path(image_pth)).convert("RGB")

        # CLIP embedding
        img_tensor = preprocess_clip(img).unsqueeze(0).to(self.device)
        with torch.no_grad():
            clip_ref = self.clip_model.encode_image(img_tensor)
            clip_ref = clip_ref / clip_ref.norm(dim=-1, keepdim=True)

        # FaceNet embedding(s) from the uploaded image
        face_ref = None
        face_tensor = self.mtcnn(img)
        if face_tensor is not None:
            face_tensor = face_tensor.unsqueeze(0).to(self.device)
            with torch.no_grad():
                face_ref = self.facenet_model(face_tensor)
                face_ref = face_ref / face_ref.norm(dim=-1, keepdim=True)

        # --- Retrieve stored embeddings ---
        clip_embeddings, _ = self.chroma_db.get_all_embeddings()
        face_embeddings, _ = self.chroma_db.get_all_face_embeddings()

        similarities = {}

        # --- CLIP similarity ---
        for image_id, emb in clip_embeddings.items():
            sim_clip = torch.cosine_similarity(clip_ref.cpu(), emb.cpu(), dim=-1).item()
            similarities[image_id] = sim_clip * (1 - alpha)

        # --- Face similarity (if reference face exists) ---
        if face_ref is not None:
            for image_id, emb in face_embeddings.items():
                sim_face = torch.cosine_similarity(face_ref.cpu(), emb.cpu(), dim=-1).item()
                similarities[image_id] = similarities.get(image_id, 0) + sim_face * alpha

        # --- Deduplicate & skip uploaded reference image ---
        ref_name = Path(image_pth).name.replace("tmp_", "").lower()
        ranked_dict = {}

        for image_id, score in similarities.items():
            norm_path = Path(image_id).name.replace("tmp_", "").lower()

            # Skip the reference image itself
            if norm_path == ref_name:
                continue

            # Keep the highest score if duplicates
            if norm_path not in ranked_dict or score > ranked_dict[norm_path][1]:
                ranked_dict[norm_path] = (image_id, score)

        # --- Sort & build results ---
        ranked = sorted(ranked_dict.values(), key=lambda x: x[1], reverse=True)[:top_k]
        results = []
        for img_path, score in ranked:
            filename = Path(img_path).as_posix()
            relative_path = normalize_path(filename)

            results.append({
                "filename": relative_path,
                "similarity": float(score),
                "url": f"/images/{relative_path}",
                "compressed_image_url": f"/compressedimages/{relative_path}",
                "size_mb": search_engine.file_size_mb(str(COMPRESSED_IMAGES_PATH / relative_path)),
            })

        return results



# Initialize the search engine
search_engine = ImageSearchEngine()

# Load SMB credentials from environment variables
SMB_SERVER_IP = os.getenv('SMB_SERVER_IP')
SMB_SHARE_NAME = os.getenv('SMB_SHARE_NAME')
SMB_USERNAME = os.getenv('SMB_USERNAME')
SMB_PASSWORD = os.getenv('SMB_PASSWORD')

smb = SMBClient(
    server_ip=SMB_SERVER_IP,
    share_name=SMB_SHARE_NAME,
    username=SMB_USERNAME,
    password=SMB_PASSWORD,
)

@app.on_event("startup")
async def startup_event():
    """Initialize embeddings on startup if images exist."""

    # if smb.connect():
    #     print("Folder Structure (from Images):")
    #     smb.list_all_files_recursive('Images')
    #     smb.close()

    # Ensure likes DB is ready
    init_likes_db()
    # if IMAGES_PATH.exists() and any(IMAGES_PATH.iterdir()):
    search_engine.compress_images()
    # search_engine.generate_clip_embeddings()
    # Generate known face embeddings if known faces exist
    if KNOWN_FACES_PATH.exists() and any(KNOWN_FACES_PATH.iterdir()):
        try:
            # search_engine.generate_known_face_embeddings()
            # search_engine.generate_image_face_embeddings()
            pass
        except Exception as e:
            logger.warning(f"⚠️ Failed to generate face embeddings: {e}")
    else:
        logger.info("ℹ️ Known faces folder is empty, skipping face embeddings generation.")

@app.post("/search")
async def search_images_endpoint(
    query: str = Form(...),
    top_k: int = Form(5),
    similarity_threshold: float = Form(0.2),
    selected_folders: List[str] = Form(None)
):
    """Search images based on text query."""
    try:
        results = search_engine.search_images(
            query, top_k, similarity_threshold, selected_folders
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

    return {"query": query, "results": results, "total_found": len(results)}


@app.post("/search-by-image")
async def search_by_image_endpoint(
    image: UploadFile = File(...),
    top_k: int = Form(5),
    similarity_threshold: float = Form(0.5),
    ):
    """Search images based on a reference image."""
    try:
        # Save uploaded file temporarily
        tmp_path = IMAGES_PATH / f"tmp_{image.filename}"
        with open(tmp_path, "wb") as buffer:
            buffer.write(await image.read())

        # Call your search function
        results = search_engine.search_by_reference_image(
            str(tmp_path),
            top_k=top_k,
            alpha=similarity_threshold,
        )

        # Clean up temp file
        tmp_path.unlink(missing_ok=True)

        return {"results": results, "total_found": len(results)}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_stats():
    """Get statistics about uploaded images and known faces."""
    return {
        "total_images": len(image_embeddings),
        "known_faces": len(image_face_embeddings),
        "device": str(device)
    }

@app.get("/list-images")
async def list_images():
    """List all images in the Images folder."""
    valid_exts = [".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tiff", ".tif"]
    
    images = []
    if COMPRESSED_IMAGES_PATH.exists():
        for image_path in COMPRESSED_IMAGES_PATH.rglob("*"):
            if image_path.suffix.lower() in valid_exts and not image_path.name.startswith("._"):
                relative_path = str(image_path.relative_to(COMPRESSED_IMAGES_PATH))
                images.append({
                    "filename": relative_path,
                    "url": f"/images/{relative_path}",
                    "compressed_image_url": f"/compressedimages/{relative_path}"
                })
    
    return {"images": images, "total": len(images)}

@app.get("/list-known-faces")
async def list_known_faces():
    """List all known faces."""
    valid_exts = [".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tiff", ".tif"]
    faces = []
    if KNOWN_FACES_PATH.exists():
        for face_path in KNOWN_FACES_PATH.rglob("*"):
            if face_path.suffix.lower() in valid_exts and not face_path.name.startswith("._"):
                faces.append({
                    "filename": face_path.name,
                    "url": f"/known_faces/{face_path.name}"
                })
    
    return {"faces": faces, "total": len(faces)}

@app.post("/refresh-embeddings")
async def refresh_embeddings():
    """Manually refresh all embeddings."""
    try:
        search_engine.compress_images()
        failed_images = search_engine.generate_clip_embeddings()
        failed_known_faces = search_engine.generate_known_face_embeddings()
        failed_image_faces = search_engine.generate_image_face_embeddings()

        # Combine face failures into one list
        # failed_faces = []
        # if failed_known_faces:
        #     failed_faces.extend(failed_known_faces)
        # if failed_image_faces:
        #     failed_faces.extend(failed_image_faces)

        response = {
            "message": "Embeddings refreshed successfully",
            # "total_images": len(image_embeddings),
            # "total_faces": len(face_db),
            # "failed_images": len(failed_images) if failed_images else 0,
            # "failed_faces": len(failed_faces) if failed_faces else 0
        }

        # if failed_images:
        #     response["failed_image_details"] = failed_images[:10]  # First 10 failures
        # if failed_faces:
        #     response["failed_face_details"] = failed_faces[:10]

        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to refresh embeddings: {str(e)}")

@app.get("/supported-formats")
async def get_supported_formats():
    """Get list of supported image formats."""
    return {
        "formats": [".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tiff", ".tif"],
        "heic_support": True,
        "note": "HEIC support requires pillow-heif package"
    }

@app.get("/download/images/{file_path:path}")
async def download_image(file_path: str):
    """Download an image file."""
    try:
        # Construct the full file path
        full_path = IMAGES_PATH / file_path
        
        # Check if file exists
        if not full_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        # Return the file with headers that force download
        return FileResponse(
            path=str(full_path),
            filename=full_path.name,
            media_type='application/octet-stream',
            headers={"Content-Disposition": f"attachment; filename={full_path.name}"}
        )
    except Exception as e:
        logger.error(f"Download error: {e}")
        raise HTTPException(status_code=500, detail=f"Download failed: {str(e)}")

@app.get("/download/known_faces/{file_path:path}")
async def download_known_face(file_path: str):
    """Download a known face file."""
    try:
        # Construct the full file path
        full_path = KNOWN_FACES_PATH / file_path
        
        # Check if file exists
        if not full_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        # Return the file with headers that force download
        return FileResponse(
            path=str(full_path),
            filename=full_path.name,
            media_type='application/octet-stream',
            headers={"Content-Disposition": f"attachment; filename={full_path.name}"}
        )
    except Exception as e:
        logger.error(f"Download error: {e}")
        raise HTTPException(status_code=500, detail=f"Download failed: {str(e)}")

@app.get("/diagnose-failures")
async def diagnose_failures():
    """Diagnose failed image loading issues."""
    try:
        # Try to generate embeddings again to get fresh failure data
        failed_images = search_engine.generate_clip_embeddings()
        
        if not failed_images:
            return {"message": "No failed images to diagnose", "all_successful": True}
        
        diagnosis = diagnose_failed_images(failed_images)
        
        return {
            "total_failures": len(failed_images),
            "diagnosis": diagnosis,
            "recommendations": [
                "Check file permissions for unreadable files",
                "Remove or repair corrupted image files",
                "Install additional image libraries: pip install pillow-heif opencv-python",
                "Consider renaming files with special characters"
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Diagnosis failed: {str(e)}")

@app.get("/test-image/{file_path:path}")
async def test_single_image(file_path: str):
    """Test loading a specific image file."""
    try:
        full_path = IMAGES_PATH / file_path
        
        if not full_path.exists():
            return {"success": False, "error": "File not found"}
        
        # Test the image loading
        try:
            image = load_image_with_heic_support(image_path=full_path)
            return {
                "success": True,
                "file_path": str(full_path),
                "image_size": image.size,
                "image_mode": image.mode,
                "file_size_bytes": full_path.stat().st_size
            }
        except Exception as e:
            return {
                "success": False,
                "file_path": str(full_path),
                "error": str(e),
                "file_size_bytes": full_path.stat().st_size,
                "file_exists": full_path.exists(),
                "file_readable": os.access(full_path, os.R_OK)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")
    

@app.get("/memory-status")
async def get_memory_status():
    """Get current memory usage status."""
    try:
        import psutil
        
        # System memory
        memory = psutil.virtual_memory()
        
        # GPU memory if available
        gpu_memory = None
        if device.type == 'cuda':
            try:
                gpu_memory = torch.cuda.memory_stats()
                gpu_memory_allocated = torch.cuda.memory_allocated() / (1024**3)  # GB
                gpu_memory_reserved = torch.cuda.memory_reserved() / (1024**3)    # GB
            except:
                gpu_memory = "GPU memory stats unavailable"
        
        return {
            "system_memory": {
                "total_gb": memory.total / (1024**3),
                "available_gb": memory.available / (1024**3),
                "used_gb": memory.used / (1024**3),
                "percent_used": memory.percent
            },
            "gpu_memory": gpu_memory,
            "gpu_memory_allocated_gb": gpu_memory_allocated if device.type == 'cuda' else None,
            "gpu_memory_reserved_gb": gpu_memory_reserved if device.type == 'cuda' else None,
            "device": str(device)
        }
    except ImportError:
        return {"error": "psutil not available for memory monitoring"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get memory status: {str(e)}")

@app.get("/performance-config")
async def get_performance_config():
    """Get current performance configuration settings."""
    return {
        "current_config": PERFORMANCE_CONFIG,
        "recommendations": {
            "fast_processing": {
                "IMAGE_LOAD_TIMEOUT": 5,
                "CLIP_PROCESSING_TIMEOUT": 60,
                "GPU_CLEANUP_INTERVAL": 100,
                "MAX_IMAGE_DIMENSION": 4000
            },
            "balanced_processing": {
                "IMAGE_LOAD_TIMEOUT": 10,
                "CLIP_PROCESSING_TIMEOUT": 30,
                "GPU_CLEANUP_INTERVAL": 50,
                "MAX_IMAGE_DIMENSION": 8000
            },
            "thorough_processing": {
                "IMAGE_LOAD_TIMEOUT": 20,
                "CLIP_PROCESSING_TIMEOUT": 60,
                "GPU_CLEANUP_INTERVAL": 25,
                "MAX_IMAGE_DIMENSION": 12000
            }
        }
    }

@app.post("/update-performance-config")
async def update_performance_config(
    image_load_timeout: int = Form(None),
    clip_processing_timeout: int = Form(None),
    face_processing_timeout: int = Form(None),
    gpu_cleanup_interval: int = Form(None),
    progress_update_interval: int = Form(None),
    max_image_dimension: int = Form(None),
    max_file_size_mb: int = Form(None)
):
    """Update performance configuration settings."""
    try:
        global PERFORMANCE_CONFIG
        
        # Update only the provided values
        if image_load_timeout is not None:
            PERFORMANCE_CONFIG['IMAGE_LOAD_TIMEOUT'] = max(1, min(60, image_load_timeout))
        
        if clip_processing_timeout is not None:
            PERFORMANCE_CONFIG['CLIP_PROCESSING_TIMEOUT'] = max(5, min(120, clip_processing_timeout))
        
        if face_processing_timeout is not None:
            PERFORMANCE_CONFIG['FACE_PROCESSING_TIMEOUT'] = max(5, min(120, face_processing_timeout))
        
        if gpu_cleanup_interval is not None:
            PERFORMANCE_CONFIG['GPU_CLEANUP_INTERVAL'] = max(10, min(500, gpu_cleanup_interval))
        
        if progress_update_interval is not None:
            PERFORMANCE_CONFIG['PROGRESS_UPDATE_INTERVAL'] = max(50, min(1000, progress_update_interval))
        
        if max_image_dimension is not None:
            PERFORMANCE_CONFIG['MAX_IMAGE_DIMENSION'] = max(1000, min(20000, max_image_dimension))
        
        if max_file_size_mb is not None:
            PERFORMANCE_CONFIG['MAX_FILE_SIZE_MB'] = max(10, min(200, max_file_size_mb))
        
        logger.info(f"Performance configuration updated: {PERFORMANCE_CONFIG}")
        
        return {
            "message": "Performance configuration updated successfully",
            "new_config": PERFORMANCE_CONFIG
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update configuration: {str(e)}")

# ------------------------------
# Like/Unlike Endpoints
# ------------------------------

class LikeRequest(BaseModel):
    user_id: str
    filename: str
    like: Optional[bool] = None  # if omitted, toggle

@app.post("/likes/toggle")
async def like_toggle(payload: LikeRequest):
    """Toggle like state for a given user and image. If 'like' is provided, set explicitly."""
    try:
        # Validate the file exists relative to IMAGES_PATH for safety
        # We accept path-like filenames as stored in embeddings (relative paths from IMAGES_PATH)
        if not payload.filename:
            raise HTTPException(status_code=400, detail="filename is required")
        if not payload.user_id:
            raise HTTPException(status_code=400, detail="user_id is required")

        # Prevent directory traversal
        safe_path = Path(payload.filename)
        if safe_path.is_absolute() or ".." in safe_path.parts:
            raise HTTPException(status_code=400, detail="Invalid filename")

        full_path = COMPRESSED_IMAGES_PATH / safe_path
        if not full_path.exists():
            # We allow liking even if not present locally, but prefer to enforce presence
            logger.warning(f"Like requested for missing image: {payload.filename}")

        if payload.like is None:
            liked = toggle_like(payload.user_id, payload.filename)
        else:
            liked = set_like(payload.user_id, payload.filename, payload.like)

        return {"user_id": payload.user_id, "filename": payload.filename, "liked": liked}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Like toggle failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to toggle like")

@app.get("/likes/{user_id}")
async def get_likes(user_id: str):
    """Get all liked images for a user."""
    try:
        results = get_liked_images_for_user(user_id)
        return {"user_id": user_id, "results": results, "total": len(results)}
    except Exception as e:
        logger.error(f"Get likes failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch likes")

@app.get("/suggest-names/{prefix}")
async def suggest_names(prefix: str):
    """Get name suggestions based on prefix."""
    try:
        # Remove @ symbol if present
        prefix = prefix.replace("@", "").lower()
        
        # Get all known names from face_db
        known_names = list(search_engine.face_db.keys())
        
        # Filter names that contain the prefix
        suggestions = [
            {
                "name": name,
                "display_name": name.title(),  # Capitalize first letter of each word
                "type": "person"
            }
            for name in known_names
            if prefix in name.lower()
        ]
        
        return {
            "suggestions": sorted(suggestions, key=lambda x: x["name"])[:10]  # Limit to 10 suggestions
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get suggestions: {str(e)}")


@app.get("/remote-image/{image_path:path}")
async def get_remote_image(image_path: str):
    """
    Retrieve an image from SMB share and return it as a streaming response.

    Args:
        image_path: The path to the image on the SMB share (e.g., Images/Genetech/cricket/IMG_20231125_200603.jpg)

    Returns:
        StreamingResponse with image bytes

    Usage:
        <img src="http://localhost:8000/remote-image/Images/Genetech/cricket/IMG_20231125_200603.jpg" />
    """
    # Remove leading slash if present
    if image_path.startswith('/'):
        image_path = image_path[1:]

    try:
        # Ensure connection is active
        if smb.connect():
            # Check if file exists
            if not smb.smb_file_exists(image_path):
                raise HTTPException(
                    status_code=404,
                    detail=f"Image not found: {image_path}"
                )
            
            # Use your SMBClient's read_file method or retrieve directly
            file_obj = BytesIO()
            smb.conn.retrieveFile(
                smb.share_name,
                image_path,
                file_obj
            )
            file_obj.seek(0)
            
            # Determine content type
            content_type = smb.get_content_type(image_path)
            
            # Return as streaming response
            return StreamingResponse(
                file_obj,
                media_type=content_type,
                headers={
                    "Cache-Control": "public, max-age=3600",  # Cache for 1 hour
                    "Content-Disposition": f"inline; filename={os.path.basename(image_path)}"
                }
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving image: {str(e)}"
        )
    finally:
        smb.close()



if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7376)