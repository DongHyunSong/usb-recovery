import os
import struct
import io
import traceback
from FATtools.Volume import openvolume

class RecoveryDiskStream(io.RawIOBase):
    def __init__(self, drive_path, sector_size=512, status_callback=None):
        self.file = open(drive_path, "rb")
        self.sector_size = sector_size
        self._pos = 0
        self.mbr = None
        self.partitions = []
        self.mode = "rb"
        
        # Default fallback values
        self.is_exfat = False
        self.dataoffs = 0
        self.cluster_size = 0
        self.root_cluster = 0
        self.dwDataRegionOffset_sector = 0
        self.calculated_checksum = 0
        
        try:
            self.file.seek(0)
            self.vbr_data = bytearray(self.file.read(sector_size * 11))
            
            # Check if it's exFAT
            oem_id = self.vbr_data[3:11]
            if oem_id == b"EXFAT   ":
                self.is_exfat = True
                
                # Unpack exFAT VBR parameters
                default_data_offset_sector = struct.unpack_from("<I", self.vbr_data, 88)[0]
                uchBytesPerSector = struct.unpack_from("B", self.vbr_data, 108)[0]
                uchSectorsPerCluster = struct.unpack_from("B", self.vbr_data, 109)[0]
                self.root_cluster = struct.unpack_from("<I", self.vbr_data, 96)[0]
                
                bytes_per_sector = 1 << uchBytesPerSector
                sectors_per_cluster = 1 << uchSectorsPerCluster
                self.cluster_size = sectors_per_cluster * bytes_per_sector
                
                # Default calculated data region start
                default_dataoffs = default_data_offset_sector * bytes_per_sector
                
                try:
                    self.file.seek(0, 2)
                    drive_size = self.file.tell()
                except Exception:
                    drive_size = 300 * 1024 * 1024
                
                try:
                    self.file.seek(0)
                except Exception:
                    pass
                
                scan_start = max(0, default_dataoffs - 30 * 1024 * 1024)
                scan_end = min(drive_size, default_dataoffs + 200 * 1024 * 1024)
                chunk_size = 10 * 1024 * 1024
                
                if status_callback:
                    status_callback(f"[Engine] Scanning for root directory entries signature in range {scan_start} - {scan_end}...")
                
                root_dir_offset = None
                self.file.seek(scan_start)
                offset = scan_start
                while offset < scan_end:
                    chunk = self.file.read(chunk_size)
                    if not chunk:
                        break
                    
                    idx = 0
                    while True:
                        idx = chunk.find(b"\x83", idx)
                        if idx == -1:
                            break
                        if idx + 96 <= len(chunk):
                            if chunk[idx+32] == 0x81 and chunk[idx+64] == 0x82:
                                root_dir_offset = offset + idx
                                break
                        idx += 1
                    
                    if root_dir_offset is not None:
                        break
                    offset += len(chunk)
                
                if root_dir_offset is not None:
                    # Found root directory! Calculate corrected dataoffs
                    correct_dataoffs = root_dir_offset - (self.root_cluster - 2) * self.cluster_size
                    self.dwDataRegionOffset_sector = correct_dataoffs // bytes_per_sector
                    self.dataoffs = correct_dataoffs
                    
                    if status_callback:
                        status_callback(f"[Engine] Auto-detected corrupted partition boundaries.")
                        status_callback(f"[Engine] Corrected dwDataRegionOffset: {self.dwDataRegionOffset_sector} sectors.")
                else:
                    self.dwDataRegionOffset_sector = default_data_offset_sector
                    self.dataoffs = default_dataoffs
                    if status_callback:
                        status_callback("[Engine] Root directory signature not found. Using default parameters.")
                
                # Spoof corrected dwDataRegionOffset in vbr_data
                struct.pack_into("<I", self.vbr_data, 88, self.dwDataRegionOffset_sector)
                
                # Calculate checksum with spoofed parameters
                self.calculated_checksum = self.get_checksum(self.vbr_data)
                
        except Exception as e:
            if status_callback:
                status_callback(f"[Engine] Error parsing boot sector: {e}")
                
    @staticmethod
    def get_checksum(s):
        hash_val = 0
        for i in range(len(s)):
            if i in (106, 107, 112):
                continue
            hash_val = (((hash_val << 31) | (hash_val >> 1)) & 0xFFFFFFFF) + s[i]
            hash_val &= 0xFFFFFFFF
        return hash_val

    def read(self, size=-1):
        if size < 0 or size == 0:
            return b""
            
        pos = self._pos
        start_sector = pos // self.sector_size
        end_sector = (pos + size + self.sector_size - 1) // self.sector_size
        
        aligned_offset = start_sector * self.sector_size
        aligned_size = (end_sector - start_sector) * self.sector_size
        
        self.file.seek(aligned_offset)
        buffer = bytearray(self.file.read(aligned_size))
        
        if self.is_exfat:
            if aligned_offset == 0 and len(buffer) >= 100:
                struct.pack_into("<I", buffer, 88, self.dwDataRegionOffset_sector)
                
            checksum_offset = 11 * self.sector_size
            if aligned_offset <= checksum_offset < (aligned_offset + len(buffer)):
                offset_in_buf = checksum_offset - aligned_offset
                struct.pack_into("<I", buffer, offset_in_buf, self.calculated_checksum)
                
        slice_start = pos - aligned_offset
        slice_end = slice_start + size
        requested_data = bytes(buffer[slice_start:slice_end])
        
        self._pos += len(requested_data)
        return requested_data

    def seek(self, offset, whence=0):
        if whence == 0:
            self._pos = offset
        elif whence == 1:
            self._pos += offset
        elif whence == 2:
            self._pos = offset
        return self._pos

    def tell(self):
        return self._pos

    def close(self):
        self.file.close()


def copy_file(vol_handle, file_entry, dest_path, progress_callback=None):
    """
    Copies a single file using FATtools handle.
    """
    file_name = file_entry.Name()
    total_size = file_entry.u64DataLength if hasattr(file_entry, "u64DataLength") else 0
    if callable(total_size):
        total_size = total_size()
        
    handle = vol_handle.open(file_name)
    if not handle.IsValid:
        raise Exception(f"FATtools failed to open file {file_name}")
        
    with open(dest_path, "wb") as f_out:
        chunk_size = 256 * 1024 # 256 KB chunks
        bytes_copied = 0
        while True:
            data = handle.File.read(chunk_size)
            if not data:
                break
            f_out.write(data)
            bytes_copied += len(data)
            if progress_callback:
                progress_callback(file_name, bytes_copied, total_size)


def recover_directory_recursive(dir_obj, current_dest_dir, stats, progress_callback=None, status_callback=None):
    """
    Recursively scans and recovers files from a Dirtable directory object.
    """
    os.makedirs(current_dest_dir, exist_ok=True)
    
    try:
        for entry in dir_obj.iterator():
            if getattr(entry, "type", 0) != 5:
                continue
            name = entry.Name()
            is_dir = entry.IsDir()
            
            # Clean up filename for Windows path compatibility
            clean_name = "".join(c for c in name if c not in '<>:"/\\|?*').strip()
            if not clean_name:
                continue
                
            dest_path = os.path.join(current_dest_dir, clean_name)
            
            if is_dir:
                if status_callback:
                    status_callback(f"[Recover] Scanning folder: {name}")
                stats["folders"] += 1
                try:
                    sub_dir = dir_obj.opendir(name)
                    if sub_dir:
                        recover_directory_recursive(sub_dir, dest_path, stats, progress_callback, status_callback)
                except Exception as e:
                    if status_callback:
                        status_callback(f"[Error] Failed to open folder '{name}': {e}")
            else:
                size = entry.u64DataLength if hasattr(entry, "u64DataLength") else 0
                if callable(size):
                    size = size()
                    
                if status_callback:
                    status_callback(f"[Recover] Copying file: {name} ({size} bytes)")
                
                try:
                    copy_file(dir_obj, entry, dest_path, progress_callback)
                    stats["files"] += 1
                    stats["bytes"] += size
                except Exception as e:
                    stats["errors"] += 1
                    if status_callback:
                        status_callback(f"[Error] Failed to copy file '{name}': {e}")
                        
    except Exception as e:
        if status_callback:
            status_callback(f"[Error] Directory iteration failed: {e}")
