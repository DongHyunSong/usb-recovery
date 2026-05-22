import os
import struct

SIGNATURES = {
    "jpg": {
        "header": b"\xFF\xD8\xFF",
        "footer": b"\xFF\xD9",
        "max_size": 15 * 1024 * 1024,
    },
    "png": {
        "header": b"\x89PNG\r\n\x1a\n",
        "footer": b"IEND\xAE\x42\x60\x82",
        "max_size": 20 * 1024 * 1024,
    },
    "gif": {
        "header": b"GIF89a",
        "footer": b"\x3B",
        "max_size": 10 * 1024 * 1024,
    },
    "pdf": {
        "header": b"%PDF-",
        "footer": b"%%EOF",
        "max_size": 50 * 1024 * 1024,
    },
    "zip": {
        "header": b"PK\x03\x04",
        "footer": b"PK\x05\x06",
        "footer_extra": 22,
        "max_size": 100 * 1024 * 1024,
    },
    "hwp": {
        "header": b"HWP Document File",
        "footer": None,
        "max_size": 30 * 1024 * 1024,
    },
    "ole2": {
        "header": b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1",
        "footer": None,
        "max_size": 30 * 1024 * 1024,
    },
    "mkv": {
        "header": b"\x1A\x45\xDF\xA3",
        "footer": None,
        "max_size": 500 * 1024 * 1024,
    },
    "mp4": {
        "header": b"ftyp",
        "footer": None,
        "max_size": 500 * 1024 * 1024,
    },
    "wav": {
        "header": b"WAVE",
        "footer": None,
        "max_size": 100 * 1024 * 1024,
    },
    "avi": {
        "header": b"AVI ",
        "footer": None,
        "max_size": 500 * 1024 * 1024,
    },
    "mp3": {
        "header": b"ID3",
        "footer": None,
        "max_size": 20 * 1024 * 1024,
    }
}

def carve_drive(stream, dest_dir, progress_callback=None, status_callback=None):
    """
    Sequentially scans a raw drive stream for known signatures and carves files.
    """
    os.makedirs(dest_dir, exist_ok=True)
    
    try:
        stream.seek(0, 2)
        drive_size = stream.tell()
    except Exception:
        drive_size = 250 * 1024 * 1024
        
    try:
        stream.seek(0)
    except Exception:
        pass
    
    block_size = 4 * 1024 * 1024  # 4MB blocks
    overlap_size = 64 * 1024      # 64KB overlap
    
    current_pos = 0
    stats = {"carved": 0, "bytes": 0}
    
    if status_callback:
        status_callback(f"[Carver] Starting deep signature carve of {drive_size / 1024 / 1024 / 1024:.2f} GB drive...")
        
    buffer = bytearray()
    
    while current_pos < drive_size:
        read_size = min(block_size, drive_size - current_pos)
        if read_size == 0:
            break
            
        data = stream.read(read_size)
        buffer.extend(data)
        
        i = 0
        while i < len(buffer) - 100:
            candidates = []
            for ext, sig in SIGNATURES.items():
                idx = buffer.find(sig["header"], i)
                if idx != -1:
                    start_in_buf = idx
                    if ext == "mp4":
                        start_in_buf = idx - 4
                    elif ext in ("wav", "avi"):
                        start_in_buf = idx - 8
                    
                    is_valid = True
                    if start_in_buf < 0:
                        is_valid = False
                    elif ext in ("wav", "avi") and buffer[start_in_buf:start_in_buf+4] != b"RIFF":
                        is_valid = False
                        
                    if is_valid:
                        candidates.append((start_in_buf, idx, ext, sig))
                        
            if not candidates:
                break
                
            candidates.sort(key=lambda x: x[0])
            start_in_buf, header_idx, ext, sig = candidates[0]
            
            abs_start = current_pos + read_size - len(buffer) + start_in_buf
            
            if status_callback:
                status_callback(f"[Carver] Found {ext.upper()} header at offset {abs_start} (0x{abs_start:X}). Carving...")
                
            carved_file_path = os.path.join(dest_dir, f"carved_{abs_start:012d}.{ext}")
            
            carved_size, final_path = carve_file_from_stream(
                stream, abs_start, sig, carved_file_path, drive_size
            )
            
            if carved_size > 0:
                stats["carved"] += 1
                stats["bytes"] += carved_size
                if status_callback:
                    file_basename = os.path.basename(final_path)
                    status_callback(f"[Carver] Successfully carved file: {file_basename} ({carved_size} bytes)")
            
            i = start_in_buf + max(len(sig["header"]), carved_size)
            try:
                stream.seek(current_pos + read_size)
            except Exception:
                pass
                
        if len(buffer) > overlap_size:
            buffer = buffer[-overlap_size:]
        current_pos += read_size
        
        if progress_callback:
            progress_callback(current_pos, drive_size)
            
    if status_callback:
        status_callback(f"[Carver] Deep carve completed! Recovered {stats['carved']} files.")
    return stats

def carve_file_from_stream(stream, start_pos, sig, dest_path, drive_size):
    """
    Helper to carve data from stream starting at start_pos, search for footer,
    and write to dest_path.
    """
    try:
        stream.seek(start_pos)
    except Exception:
        return 0, dest_path
        
    max_size = sig["max_size"]
    footer = sig["footer"]
    footer_extra = sig.get("footer_extra", 0)
    
    if sig.get("header") in (b"WAVE", b"AVI "):
        try:
            stream.seek(start_pos + 4)
            size_bytes = stream.read(4)
            if len(size_bytes) == 4:
                riff_len = struct.unpack("<I", size_bytes)[0]
                max_size = min(max_size, riff_len + 8)
            stream.seek(start_pos)
        except Exception:
            pass
            
    chunk_size = 128 * 1024
    bytes_carved = 0
    buffer = bytearray()
    
    with open(dest_path, "wb") as f_out:
        while bytes_carved < max_size:
            read_len = min(chunk_size, max_size - bytes_carved, drive_size - (start_pos + bytes_carved))
            if read_len <= 0:
                break
                
            data = stream.read(read_len)
            if not data:
                break
                
            buffer.extend(data)
            
            if footer:
                idx = buffer.find(footer)
                if idx != -1:
                    end_idx = idx + len(footer) + footer_extra
                    end_idx = min(end_idx, len(buffer))
                    f_out.write(buffer[:end_idx])
                    bytes_carved += end_idx
                    break
                    
            if footer:
                safety = len(footer) + footer_extra
                if len(buffer) > safety:
                    write_len = len(buffer) - safety
                    f_out.write(buffer[:write_len])
                    bytes_carved += write_len
                    buffer = buffer[write_len:]
            else:
                f_out.write(buffer)
                bytes_carved += len(buffer)
                buffer = bytearray()
                
        if len(buffer) > 0:
            f_out.write(buffer)
            bytes_carved += len(buffer)
            
    # Sub-type classification for ZIP (Office OOXML) and OLE2 document containers
    if bytes_carved > 0:
        if sig["header"] == b"PK\x03\x04":  # ZIP based formats
            try:
                with open(dest_path, "rb") as f_in:
                    inspect_data = f_in.read(512 * 1024)
                
                new_ext = None
                if b"xl/workbook" in inspect_data or b"xl/_rels" in inspect_data:
                    new_ext = "xlsx"
                elif b"ppt/presentation" in inspect_data or b"ppt/_rels" in inspect_data:
                    new_ext = "pptx"
                elif b"word/document" in inspect_data or b"word/_rels" in inspect_data:
                    new_ext = "docx"
                elif b"Contents/section" in inspect_data or b"hwpml" in inspect_data or b"application/x-hwp+zip" in inspect_data:
                    new_ext = "hwpx"
                    
                if new_ext:
                    new_dest_path = dest_path[:-3] + new_ext
                    if os.path.exists(new_dest_path):
                        os.remove(new_dest_path)
                    os.rename(dest_path, new_dest_path)
                    dest_path = new_dest_path
            except Exception:
                pass
                
        elif sig["header"] == b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1":  # OLE2 formats
            try:
                with open(dest_path, "rb") as f_in:
                    inspect_data = f_in.read(512 * 1024)
                
                new_ext = "ole2"
                if b"W\x00o\x00r\x00k\x00b\x00o\x00o\x00k\x00" in inspect_data or b"B\x00o\x00o\x00k\x00" in inspect_data:
                    new_ext = "xls"
                elif b"W\x00o\x00r\x00d\x00D\x00o\x00c\x00u\x00m\x00e\x00n\x00t\x00" in inspect_data:
                    new_ext = "doc"
                elif b"P\x00o\x00w\x00e\x00r\x00P\x00o\x00i\x00n\x00t\x00" in inspect_data:
                    new_ext = "ppt"
                elif b"F\x00i\x00l\x00e\x00H\x00e\x00a\x00d\x00e\x00r\x00" in inspect_data or b"D\x00o\x00c\x00I\x00n\x00f\x00o\x00" in inspect_data:
                    new_ext = "hwp"
                    
                new_dest_path = dest_path[:-4] + new_ext
                if os.path.exists(new_dest_path):
                    os.remove(new_dest_path)
                os.rename(dest_path, new_dest_path)
                dest_path = new_dest_path
            except Exception:
                pass
                
    return bytes_carved, dest_path
