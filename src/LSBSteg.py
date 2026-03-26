import cv2
import numpy as np
import os
import subprocess
import imageio_ffmpeg
import math
from matplotlib.figure import Figure
from A51 import A51

class LSBSteganogrphy:
    def __init__(self):
        # Header 271 byte yang menyimpan metadata dengan rincian:
        # 3 byte signature 
        # 1 byte flag penanda tipe pesan rahasia (teks atau file), 
        #   apakah dienkripsi, dan mode penyisipan (sekuensial atau acak)
        # 4 byte ukuran pesan rahasia 
        # 8 byte penandan extension pesan rahasia (jika file)
        # 255 byte nama file pesan rahasia
        self.HEADER_SIZE = 271 
        self.SIGNATURE = b"STG"
    
    # Membuat header
    def create_header(self, type, is_enc, mode, size, ext="", fname=""):
        # Menggunakan 3 bit pertama (dari kanan) pada byte flag
        if type == 'F':
            bit_type = 1   # 1 untuk file
        else:
            bit_type = 0   # 0 untuk teks
        if is_enc:
            bit_enc = 1    # 1 jika pakai enkripsi
        else:
            bit_enc = 0    # 0 jika tidak pakai enkripsi
        if mode == 'R':
            bit_mode = 1   # 1 untuk mode acal
        else:
            bit_mode = 0   # 0 untuk mode sekuensial
        flags_int = (bit_type << 2) | (bit_enc << 1) | bit_mode
        flags_byte = flags_int.to_bytes(1, byteorder='big') 
        ext_bytes = ext.encode('utf-8')[:8].ljust(8, b' ')
        fname_bytes = fname.encode('utf-8')[:255].ljust(255, b' ')
        header = (
            self.SIGNATURE + 
            flags_byte + 
            size.to_bytes(4, byteorder='big') + 
            ext_bytes + 
            fname_bytes
        )
        return header
    
    # Parsing header yang sudah diekstrak
    def parse_header(self, header_bytes):
        # Validasi signature
        if not header_bytes.startswith(self.SIGNATURE): 
            return None

        # Ekstrak byte flag
        flags_int = header_bytes[3] 
        bit_type = (flags_int >> 2) & 1
        bit_enc  = (flags_int >> 1) & 1
        bit_mode = flags_int & 1
        if bit_type == 1:
            type_val = 'F'
        else:
            type_val = 'T'
        if bit_enc == 1:
            is_enc_val = True
        else:
            is_enc_val = False
        if bit_mode == 1:
            mode_val = 'R'
        else:
            mode_val = 'S'

        # Parsing header
        return {
            'type': type_val,
            'is_enc': is_enc_val,
            'mode': mode_val,
            'size': int.from_bytes(header_bytes[4:8], byteorder='big'),
            'ext': header_bytes[8:16].decode('utf-8', errors='ignore').strip(),
            'fname': header_bytes[16:271].decode('utf-8', errors='ignore').strip()
        }
    
    # Menghitung kapasitas video cover
    def get_capacity(self, video_path):
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened(): 
            return 0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        max_bytes = total_frames * width * height
        cap.release()
        return max_bytes - self.HEADER_SIZE
    
    # Mengembalikan audio ke video stego
    def restore_audio(self, video_in, video_temp, video_out):
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        
        command = [
            ffmpeg_exe,
            "-y",                     # Menimpa file output jika sudah ada
            "-i", video_temp,         # Video stego openCV tanpa suara (input 0)
            "-i", video_in,           # Video asli sebagai sumber audio (input 1)
            "-c:v", "copy",           # Salin bit video 
            "-c:a", "copy",           # Salin bit audio 
            "-map", "0:v:0",          # Ambil stream video dari input 0
            "-map", "1:a:0?",         # Ambil stream audio dari input 1, abaikan jika audio tidak ada
            video_out         
        ]
        try:
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except subprocess.CalledProcessError as e:
            raise Exception(f"Gagal memproses audio: {e}")
        
   # Menyisipkan pesan pada posisi piksel berurutan
    def embed_sequential(self, video_in, video_out, message_bytes, type, is_enc, mode, ext="", fname="", a51_key="", r_bits=3, g_bits=3, b_bits=2):
        message_size = len(message_bytes)
        header_bytes = self.create_header(type, is_enc, mode, message_size, ext, fname)
        full_message = header_bytes + message_bytes
        if is_enc:
            full_message = self.encrypt_a51(full_message, a51_key)
        bits = np.unpackbits(np.frombuffer(full_message, dtype=np.uint8)).tolist()
        total_bits = len(bits)

        # Konversi r_bits, g_bits, b_bits menjadi 24 bit awal (prefix)
        config_bytes = bytes([r_bits, g_bits, b_bits])
        config_bits = np.unpackbits(np.frombuffer(config_bytes, dtype=np.uint8)).tolist()

        # Membuka video input dan menyiapkan video output
        cap = cv2.VideoCapture(video_in)
        fps = cap.get(cv2.CAP_PROP_FPS)
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        video_temp = "temp_stego_opencv.avi" # Pakai avi temp yang akan digabungkan dengan audio asli nanti
        fourcc = cv2.VideoWriter_fourcc(*'FFV1') # Pakai FFV1 karena loseless
        out = cv2.VideoWriter(video_temp, fourcc, fps, (width, height))

        # Masking dinamis sesuai konfigurasi LSB
        if r_bits > 0:
            r_mask = 256 - (1 << r_bits)
        else:
            r_mask = 255
        if g_bits > 0:
            g_mask = 256 - (1 << g_bits)
        else:
            g_mask = 255
        if b_bits > 0:
            b_mask = 256 - (1 << b_bits)
        else:
            b_mask = 255

        idx = 0 # indeks pada bit
        config_idx = 0 # indeks pada bit konfigurasi
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: 
                break
            if idx < total_bits:
                flat_frame = frame.reshape(-1, 3)    
                for i in range(len(flat_frame)):
                    # Sisipkan 24 bit konfigurasi di 24 piksel pertama 
                    if config_idx < 24:
                        flat_frame[i, 0] = (flat_frame[i, 0] & 254) | config_bits[config_idx]
                        config_idx += 1
                        continue

                    if idx >= total_bits: 
                        break
                    
                    # Proses penyisipan bit pesan rahasia
                    chunk = bits[idx : idx + 8]
                    if len(chunk) < 8: 
                        chunk += [0] * (8 - len(chunk))
                    r_chunk = chunk[0 : r_bits]
                    g_chunk = chunk[r_bits : r_bits + g_bits]
                    b_chunk = chunk[r_bits + g_bits : 8]
                    if r_bits > 0:
                        r_val = int("".join(str(x) for x in r_chunk), 2)
                    else:
                        r_val = 0
                    if g_bits > 0:
                        g_val = int("".join(str(x) for x in g_chunk), 2)
                    else:
                        g_val = 0
                    if b_bits > 0:
                        b_val = int("".join(str(x) for x in b_chunk), 2)
                    else:
                        b_val = 0
                    flat_frame[i, 2] = (flat_frame[i, 2] & r_mask) | r_val 
                    flat_frame[i, 1] = (flat_frame[i, 1] & g_mask) | g_val 
                    flat_frame[i, 0] = (flat_frame[i, 0] & b_mask) | b_val 
                    idx += 8

                frame = flat_frame.reshape(height, width, 3)
            out.write(frame)
        cap.release()
        out.release()
        # Restore audio dan hapus avi temp
        self.restore_audio(video_in, video_temp, video_out)
        if os.path.exists(video_temp):
            os.remove(video_temp)
        return True
    
    def embed_random(self, video_in, video_out, message_bytes, type, is_enc, mode,ext="", fname="", a51_key="", stego_key="",r_bits=3, g_bits=3, b_bits=2):
        message_size = len(message_bytes)
        header_bytes_unencrypt = self.create_header(type, is_enc, mode, message_size, ext, fname)
        header_len = len(header_bytes_unencrypt)
        full_message = header_bytes_unencrypt + message_bytes
        if is_enc:
            full_message = self.encrypt_a51(full_message, a51_key)
        header_bytes = full_message[:header_len]
        encrypted_message_bytes = full_message[header_len:] # Ambil message bytes hasil enkripsi, akan sama saja seperti message_bytes jika tidak pakai enkripsi
        header_bits = np.unpackbits(np.frombuffer(header_bytes, dtype=np.uint8)).tolist()
        message_bits = np.unpackbits(np.frombuffer(encrypted_message_bytes, dtype=np.uint8)).tolist()

        # Config (24 bits)
        config_bytes = bytes([r_bits, g_bits, b_bits])
        config_bits = np.unpackbits(np.frombuffer(config_bytes, dtype=np.uint8)).tolist()

        # Open video
        cap = cv2.VideoCapture(video_in)
        fps = cap.get(cv2.CAP_PROP_FPS)
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        video_temp = "temp_stego_opencv.avi"
        fourcc = cv2.VideoWriter_fourcc(*'FFV1')
        out = cv2.VideoWriter(video_temp, fourcc, fps, (width, height))

        # Masks
        r_mask = 256 - (1 << r_bits)
        g_mask = 256 - (1 << g_bits)
        b_mask = 256 - (1 << b_bits)

        frames = []
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()

        flat_frames = np.concatenate([f.reshape(-1, 3) for f in frames])
        total_pixels = len(flat_frames)

        seed = sum(ord(c) for c in stego_key)
        rng = np.random.default_rng(seed)
        positions = rng.permutation(total_pixels)

        for i in range(24):
            flat_frames[i, 0] = (flat_frames[i, 0] & 254) | config_bits[i]

        idx = 0
        header_pixel_start = 24

        i = header_pixel_start
        while idx < len(header_bits):
            chunk = header_bits[idx:idx+8]
            if len(chunk) < 8:
                chunk += [0]*(8-len(chunk))

            r_chunk = chunk[0:r_bits]
            g_chunk = chunk[r_bits:r_bits+g_bits]
            b_chunk = chunk[r_bits+g_bits:8]

            r_val = int("".join(map(str, r_chunk)), 2) if r_bits > 0 else 0
            g_val = int("".join(map(str, g_chunk)), 2) if g_bits > 0 else 0
            b_val = int("".join(map(str, b_chunk)), 2) if b_bits > 0 else 0

            flat_frames[i, 2] = (flat_frames[i, 2] & r_mask) | r_val
            flat_frames[i, 1] = (flat_frames[i, 1] & g_mask) | g_val
            flat_frames[i, 0] = (flat_frames[i, 0] & b_mask) | b_val

            idx += 8
            i += 1

        header_pixel_end = i  
        positions = positions[positions >= header_pixel_end]

        idx = 0
        pos_idx = 0

        while idx < len(message_bits) and pos_idx < len(positions):
            i = positions[pos_idx]
            pos_idx += 1

            chunk = message_bits[idx:idx+8]
            if len(chunk) < 8:
                chunk += [0]*(8-len(chunk))

            r_chunk = chunk[0:r_bits]
            g_chunk = chunk[r_bits:r_bits+g_bits]
            b_chunk = chunk[r_bits+g_bits:8]

            r_val = int("".join(map(str, r_chunk)), 2) if r_bits > 0 else 0
            g_val = int("".join(map(str, g_chunk)), 2) if g_bits > 0 else 0
            b_val = int("".join(map(str, b_chunk)), 2) if b_bits > 0 else 0

            flat_frames[i, 2] = (flat_frames[i, 2] & r_mask) | r_val
            flat_frames[i, 1] = (flat_frames[i, 1] & g_mask) | g_val
            flat_frames[i, 0] = (flat_frames[i, 0] & b_mask) | b_val

            idx += 8

        new_frames = []
        start = 0
        for frame in frames:
            size = frame.shape[0] * frame.shape[1]
            reshaped = flat_frames[start:start+size].reshape(frame.shape)
            new_frames.append(reshaped.astype(np.uint8))
            start += size

        # Write video
        for frame in new_frames:
            out.write(frame)
        out.release()

        # Restore audio
        self.restore_audio(video_in, video_temp, video_out)
        if os.path.exists(video_temp):
            os.remove(video_temp)

        return True

    # Mengekstrak header
    def extract_header_info(self, video_in, a51_key=""):
        cap = cv2.VideoCapture(video_in)
        header_bits = []
        config_bits = []
        target_bits = self.HEADER_SIZE * 8
        ret, frame = cap.read()
        r_bits = g_bits = b_bits = 0

        if ret:
            flat_frame = frame.reshape(-1, 3)
            for i in range(len(flat_frame)):
                # Baca 24 piksel pertama (prefix) 
                if len(config_bits) < 24:
                    config_bits.append(flat_frame[i, 0] & 1)
                    if len(config_bits) == 24:
                        config_bytes = np.packbits(config_bits).tolist()
                        r_bits, g_bits, b_bits = config_bytes[0], config_bytes[1], config_bytes[2]
                    continue

                if len(header_bits) >= target_bits: 
                    break
                
                # Mengekstrak bit RGB yang dipakai dalam konfigurasi LSB
                b, g, r = int(flat_frame[i, 0]), int(flat_frame[i, 1]), int(flat_frame[i, 2])
                if r_bits > 0: 
                    header_bits.extend([(r >> j) & 1 for j in range(r_bits - 1, -1, -1)])
                if g_bits > 0: 
                    header_bits.extend([(g >> j) & 1 for j in range(g_bits - 1, -1, -1)])
                if b_bits > 0: 
                    header_bits.extend([(b >> j) & 1 for j in range(b_bits - 1, -1, -1)])

        cap.release() 
        if len(header_bits) >= target_bits:
            header_bytes = np.packbits(header_bits[:target_bits]).tobytes()
            if a51_key != "":
                header_bytes = self.decrypt_a51(header_bytes, a51_key)
            header_info = self.parse_header(header_bytes)
            # Sisipkan info LSB RGB pada header_info agar ekstraksi pesan bisa menyesuaikan konfigurasi LSB secara ototmatis
            if header_info is not None:
                header_info['r_bits'] = r_bits
                header_info['g_bits'] = g_bits
                header_info['b_bits'] = b_bits
            return header_info
        return None

    # Mengekstrak pesan
    def extract_message(self, video_in, header_info, a51_key="", stego_key=""):
        cap = cv2.VideoCapture(video_in)
        extracted_bits = []     
        config_bits = []
        expected_total_bits = (self.HEADER_SIZE + header_info['size']) * 8
        
        # Ambil konfigurasi LSB yang sudah didapatkan oleh extract_header_info
        r_bits = header_info.get('r_bits', 3)
        g_bits = header_info.get('g_bits', 3)
        b_bits = header_info.get('b_bits', 2)

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: 
                break
            flat_frame = frame.reshape(-1, 3)
            if header_info['mode'] == 'R':
                message, header = self.extract_random(video_in, stego_key, a51_key)
                return message
            elif header_info['mode'] == 'S':
                for i in range(len(flat_frame)):
                    # Skip 24 piksel pertama (prefix)
                    if len(config_bits) < 24:
                        config_bits.append(flat_frame[i, 0] & 1)
                        continue

                    # Ekstraksi pesan sesuai konfigurasi LSB
                    if len(extracted_bits) >= expected_total_bits: 
                        break
                    b, g, r = int(flat_frame[i, 0]), int(flat_frame[i, 1]), int(flat_frame[i, 2]) 
                    if r_bits > 0: 
                        extracted_bits.extend([(r >> j) & 1 for j in range(r_bits - 1, -1, -1)])
                    if g_bits > 0: 
                        extracted_bits.extend([(g >> j) & 1 for j in range(g_bits - 1, -1, -1)])
                    if b_bits > 0: 
                        extracted_bits.extend([(b >> j) & 1 for j in range(b_bits - 1, -1, -1)])
                
            if len(extracted_bits) >= expected_total_bits:
                break
                
        cap.release()
        full_bytes = np.packbits(extracted_bits).tobytes()        
        if header_info['is_enc'] and a51_key != "":
            full_bytes = self.decrypt_a51(full_bytes, a51_key)            
        message_bytes = full_bytes[self.HEADER_SIZE:]            
        return message_bytes
    
    # Enkripsi pesan dengan A5/1
    def encrypt_a51(self, data_bytes: bytes, key_str: str) -> bytes:
        key_int = int.from_bytes(key_str.encode('utf-8').ljust(8, b'\0'), 'big')
        plain_bits = [(b >> i) & 1 for b in data_bytes for i in range(7, -1, -1)]
        cipher_bits = A51().encrypt(plain_bits, key_int, base_frame=0)        
        return bytes(int(''.join(map(str, cipher_bits[i:i+8])), 2) for i in range(0, len(cipher_bits), 8))
    
    # Enkripsi pesan dengan A5/1
    def decrypt_a51(self, cipher_bytes: bytes, key_str: str) -> bytes:
        key_int = int.from_bytes(key_str.encode('utf-8').ljust(8, b'\0'), 'big')
        cipher_bits = [(b >> i) & 1 for b in cipher_bytes for i in range(7, -1, -1)]
        plain_bits = A51().decrypt(cipher_bits, key_int, base_frame=0)        
        return bytes(int(''.join(map(str, plain_bits[i:i+8])), 2) for i in range(0, len(plain_bits), 8))

    # Mengekstrak pesan dengan metode penyisipan acak
    def extract_random(self, video_in, stego_key, a51_key=""):
        seed = sum(ord(c) for c in stego_key)
        rng = np.random.default_rng(seed)

        cap = cv2.VideoCapture(video_in)
        frames = []

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()

        flat_frames = np.concatenate([f.reshape(-1, 3) for f in frames])
        total_pixels = len(flat_frames)

        config_bits = [(flat_frames[i, 0] & 1) for i in range(24)]
        config_bytes = np.packbits(config_bits)
        r_bits, g_bits, b_bits = config_bytes.tolist()

        r_mask = (1 << r_bits) - 1
        g_mask = (1 << g_bits) - 1
        b_mask = (1 << b_bits) - 1

        header_bits_needed = self.HEADER_SIZE * 8
        header_pixels_needed = math.ceil(header_bits_needed / 8)

        header_bits = []
        idx = 24

        for i in range(idx, idx + header_pixels_needed):
            pixel = flat_frames[i]

            r_val = pixel[2] & r_mask
            g_val = pixel[1] & g_mask
            b_val = pixel[0] & b_mask

            r_bin = format(r_val, f'0{r_bits}b') if r_bits > 0 else ""
            g_bin = format(g_val, f'0{g_bits}b') if g_bits > 0 else ""
            b_bin = format(b_val, f'0{b_bits}b') if b_bits > 0 else ""

            chunk = r_bin + g_bin + b_bin
            header_bits.extend([int(x) for x in chunk])

        header_bits = header_bits[:header_bits_needed]

        header_bytes = []
        for i in range(0, len(header_bits), 8):
            byte = header_bits[i:i+8]
            header_bytes.append(int("".join(map(str, byte)), 2))

        header_data = bytes(header_bytes)
        if a51_key != "":
            # Aman karena header ada di posisi bit ke-0, keystream A5/1 sejajar.
            header_data = self.decrypt_a51(header_data, a51_key)
        result = self.parse_header(header_data)
        if result is None:
            return None, None

        header = result
        message_size = header["size"]

        positions = rng.permutation(total_pixels)

        start_idx = 24 + header_pixels_needed
        positions = positions[positions >= start_idx]

        needed_bits = message_size * 8
        bits = []

        for pos in positions:
            if len(bits) >= needed_bits:
                break

            pixel = flat_frames[pos]

            r_val = pixel[2] & r_mask
            g_val = pixel[1] & g_mask
            b_val = pixel[0] & b_mask

            r_bin = format(r_val, f'0{r_bits}b') if r_bits > 0 else ""
            g_bin = format(g_val, f'0{g_bits}b') if g_bits > 0 else ""
            b_bin = format(b_val, f'0{b_bits}b') if b_bits > 0 else ""

            chunk = r_bin + g_bin + b_bin
            bits.extend([int(x) for x in chunk])

        byte_array = []
        for i in range(0, len(bits), 8):
            byte = bits[i:i+8]
            if len(byte) < 8:
                break
            byte_array.append(int("".join(map(str, byte)), 2))

        message_bytes = bytes(byte_array[:message_size])
        if header["is_enc"] and a51_key != "":
            full_ciphered = header_data + message_bytes            
            full_decrypted = self.decrypt_a51(full_ciphered, a51_key)
            final_message_bytes = full_decrypted[len(header_data):]
        else:
            final_message_bytes = message_bytes

        return final_message_bytes, header

    def calculate_metrics(self, original_video, stego_video):
        cap1 = cv2.VideoCapture(original_video)
        cap2 = cv2.VideoCapture(stego_video)

        mse_total = 0
        frame_count = 0

        while True:
            ret1, frame1 = cap1.read()
            ret2, frame2 = cap2.read()

            if not ret1 or not ret2:
                break

            diff = frame1.astype(np.float64) - frame2.astype(np.float64)
            mse = np.mean(diff ** 2)

            mse_total += mse
            frame_count += 1

        cap1.release()
        cap2.release()

        if frame_count == 0:
            return 0, 0

        mse_avg = mse_total / frame_count

        if mse_avg == 0:
            return float('inf')

        psnr = 10 * np.log10((255 ** 2) / mse_avg)
        return mse_avg, psnr

    def plot_histogram(self, cover_video, stego_video):
        cap1 = cv2.VideoCapture(cover_video)
        cap2 = cv2.VideoCapture(stego_video)
        ret1, frame1 = cap1.read()
        ret2, frame2 = cap2.read()
        cap1.release()
        cap2.release()
        fig = Figure(figsize=(10, 4))
        axes = fig.subplots(1, 2)
        colors = ('b', 'g', 'r')
        if ret1 and ret2:
            axes[0].set_title("Histogram Video Cover Asli")
            axes[0].set_xlabel("Intensitas Piksel (0-255)")
            axes[0].set_ylabel("Jumlah Piksel")
            axes[1].set_title("Histogram Stego-Video")
            axes[1].set_xlabel("Intensitas Piksel (0-255)")
            axes[1].set_ylabel("Jumlah Piksel")
            for i, col in enumerate(colors):
                hist1 = cv2.calcHist([frame1], [i], None, [256], [0, 256])
                axes[0].plot(hist1, color=col)
                hist2 = cv2.calcHist([frame2], [i], None, [256], [0, 256])
                axes[1].plot(hist2, color=col)
        return fig