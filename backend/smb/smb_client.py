from smb.SMBConnection import SMBConnection
import os
from pathlib import Path

class SMBClient:
    def __init__(self, server_ip, share_name, username='', password='', domain='GENETECH'):
        self.server_ip = server_ip
        self.share_name = share_name
        self.username = username or 'guest'
        self.password = password
        self.domain = domain
        self.client_name = 'muhammad-zeeshan'
        self.conn = None
        
    def connect(self):
        """Establish connection to SMB share"""
        try:
            self.conn = SMBConnection(
                self.username, 
                self.password, 
                self.client_name, 
                self.server_ip,
                domain=self.domain,
                use_ntlm_v2=True,
                is_direct_tcp=True
            )
            
            # Connect to server (port 445 for direct TCP)
            connected = self.conn.connect(self.server_ip, 445)
            
            if connected:
                print(f"Successfully connected to {self.server_ip}")
                return True
            else:
                print(f"✗ Failed to connect to {self.server_ip}")
                return False
                
        except Exception as e:
            print(f"✗ Connection error: {str(e)}")
            return False
    
    def list_files(self, path=''):
        """
        List files in the shared folder (single level only)
        
        Args:
            path: Subdirectory path (e.g., 'Images' or 'Images/subfolder')
        """
        if not self.conn:
            print("Not connected. Call connect() first.")
            return []
        
        try:
            files = self.conn.listPath(self.share_name, path or '/TestImages/')
            file_list = []
            
            for f in files:
                # Skip navigation entries and hidden/temporary files
                if f.filename in ['.', '..'] or f.filename.startswith('.'):
                    continue
                    
                file_info = {
                    'name': f.filename,
                    'size': f.file_size,
                    'is_directory': f.isDirectory,
                    'path': os.path.join(path, f.filename) if path else f.filename
                }
                file_list.append(file_info)
            
            return file_list
            
        except Exception as e:
            print(f"✗ Error listing files: {str(e)}")
            return []
    
    def download_file(self, remote_path, local_path):
        """
        Download a file from SMB share
        
        Args:
            remote_path: Path to file on SMB share (e.g., 'Images/photo.jpg')
            local_path: Local path to save the file
        """
        if not self.conn:
            print("Not connected. Call connect() first.")
            return False
        
        try:
            with open(local_path, 'wb') as f:
                self.conn.retrieveFile(self.share_name, remote_path, f)
            print(f"Downloaded: {remote_path} -> {local_path}")
            return True
            
        except Exception as e:
            print(f"✗ Download error: {str(e)}")
            return False
    
    def read_file(self, remote_path):
        """
        Read file content directly into memory
        
        Args:
            remote_path: Path to file on SMB share
            
        Returns:
            File content as bytes
        """
        if not self.conn:
            print("Not connected. Call connect() first.")
            return None
        
        try:
            from io import BytesIO
            file_obj = BytesIO()
            self.conn.retrieveFile(self.share_name, remote_path, file_obj)
            file_obj.seek(0)
            return file_obj.read()
            
        except Exception as e:
            print(f"✗ Read error: {str(e)}")
            return None
    
    def list_all_files_recursive(self, path='', indent_level=0):
        """
        Recursively list all files/folders and return all image file paths.

        Args:
            path: Starting directory (e.g., 'Images')
            indent_level: Used internally for printing indentation

        Returns:
            List[str]: All image file paths (e.g., ['Genetech/cricket/picture1.jpg', ...])
        """
        image_files = []

        if not self.conn:
            print("Not connected. Call connect() first.")
            return image_files

        try:
            entries = self.conn.listPath(self.share_name, path or '/TestImages/')
            for entry in entries:
                if entry.filename in ['.', '..'] or entry.filename.startswith('.'):
                    continue

                # Full path relative to root (no leading '/')
                full_path = os.path.join(path, entry.filename) if path else entry.filename
                indent = " " * (indent_level * 4)

                if entry.isDirectory:
                    print(f"{indent}{full_path}/")
                    # Recursively collect images from subfolder
                    image_files.extend(self.list_all_files_recursive(full_path, indent_level + 1))
                else:
                    # print(f"{indent}{full_path}")
                    # Optionally filter by image extensions
                    if full_path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                        image_files.append(full_path)

        except Exception as e:
            print(f"{' ' * (indent_level * 4)}✗ Error accessing {path}: {e}")

        return image_files
    
    def get_all_files(self, path='', file_extension=None):
        """
        Get all files recursively with full paths, optionally filtered by extension
        
        Args:
            path: Starting directory path
            file_extension: Filter by extension (e.g., '.jpg', '.png')
            
        Returns:
            List of file paths (e.g., ['Genetech/cricket/IMG_001.jpg', ...])
        """
        if not self.conn:
            print("Not connected. Call connect() first.")
            return []
        
        all_files = []
        
        def _scan_directory(dir_path):
            try:
                items = self.conn.listPath(self.share_name, dir_path or '/TestImages/')
                
                for item in items:
                    # Skip navigation entries and hidden/temporary files
                    if item.filename in ['.', '..'] or item.filename.startswith('.'):
                        continue
                    
                    # Build full path
                    full_path = os.path.join(dir_path, item.filename) if dir_path else item.filename
                    
                    if item.isDirectory:
                        # Recursively scan subdirectory
                        _scan_directory(full_path)
                    else:
                        # Add file if it matches extension filter
                        if file_extension is None or full_path.lower().endswith(file_extension.lower()):
                            all_files.append(full_path)
            except Exception as e:
                print(f"Error scanning {dir_path}: {str(e)}")
        
        _scan_directory(path)
        return all_files
    
   
    def smb_file_exists(self, remote_path: str) -> bool:
        """
        Check if a file exists on the SMB share
        
        Args:
            remote_path: Path to file on SMB share (e.g., 'Images/photo.jpg')
        """
        try:
            parent_dir = os.path.dirname(remote_path)
            filename = os.path.basename(remote_path)
            files = self.conn.listPath(self.share_name, parent_dir or '/TestImages/')
            return any(f.filename == filename for f in files)
        except Exception:
            return False
    
    def get_content_type(self, file_path: str) -> str:
        """Determine content type based on file extension"""
        ext = os.path.splitext(file_path)[1].lower()
        content_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
            '.bmp': 'image/bmp',
            '.webp': 'image/webp',
            '.svg': 'image/svg+xml',
            '.ico': 'image/x-icon'
        }
        return content_types.get(ext, 'image/jpeg')

    def close(self):
        """Close the SMB connection"""
        if self.conn:
            self.conn.close()
            print("Connection closed")