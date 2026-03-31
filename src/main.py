import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import os
from LSBSteg import LSBSteganogrphy
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading

class StegoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Steganografi Video (AVI)")
        self.root.geometry("520x750") 
        self.engine = LSBSteganogrphy()
        self.video_path = ""
        self.secret_filepath = ""
        self.extract_video_path = ""
        self._build_ui()

    def _build_ui(self):
        # Tab
        notebook = ttk.Notebook(self.root)
        notebook.pack(pady=10, expand=True, fill='both')
        frame_embed = tk.Frame(notebook)
        frame_extract = tk.Frame(notebook)
        notebook.add(frame_embed, text="Sisipkan (Embed)")
        notebook.add(frame_extract, text="Bongkar (Extract)")

        # Input video cover
        tk.Button(frame_embed, text="Pilih Video Cover (AVI)", command=self.load_video_embed).pack(pady=5)
        self.lbl_vid_embed = tk.Label(frame_embed, text="-")
        self.lbl_vid_embed.pack()

        # Input teks atau file
        # Teks
        self.message_type = tk.StringVar(value="T")
        tk.Radiobutton(frame_embed, text="Sisipkan Teks", variable=self.message_type, value="T", command=self.toggle_message_type).pack()
        self.txt_input = tk.Text(frame_embed, height=4, width=45)
        self.txt_input.pack()
        # File
        tk.Radiobutton(frame_embed, text="Sisipkan File", variable=self.message_type, value="F", command=self.toggle_message_type).pack()
        self.btn_browse_file = tk.Button(frame_embed, text="Browse File", command=self.load_file, state=tk.DISABLED)
        self.btn_browse_file.pack()
        self.lbl_file = tk.Label(frame_embed, text="-")
        self.lbl_file.pack()

        # Konfigurasi bit LSB
        frame_lsb = tk.LabelFrame(frame_embed, text="Konfigurasi Bit LSB (Total RGB harus = 8)")
        frame_lsb.pack(pady=5, padx=10, fill="x")
        tk.Label(frame_lsb, text="Red:").grid(row=0, column=0, padx=5, pady=5)
        self.spin_r = tk.Spinbox(frame_lsb, from_=0, to=4, width=5) 
        self.spin_r.delete(0, tk.END)
        self.spin_r.insert(0, 3)
        self.spin_r.config(state="readonly")
        self.spin_r.grid(row=0, column=1, padx=5, pady=5)
        tk.Label(frame_lsb, text="Green:").grid(row=0, column=2, padx=5, pady=5)
        self.spin_g = tk.Spinbox(frame_lsb, from_=0, to=4, width=5)
        self.spin_g.delete(0, tk.END)
        self.spin_g.insert(0, 3)
        self.spin_g.config(state="readonly")
        self.spin_g.grid(row=0, column=3, padx=5, pady=5)
        tk.Label(frame_lsb, text="Blue:").grid(row=0, column=4, padx=5, pady=5)
        self.spin_b = tk.Spinbox(frame_lsb, from_=0, to=4, width=5)
        self.spin_b.delete(0, tk.END)
        self.spin_b.insert(0, 2)
        self.spin_b.config(state="readonly")
        self.spin_b.grid(row=0, column=5, padx=5, pady=5)

        # Toggle mode lanjut (penggunaan bit 5-8)
        self.var_adv_lsb = tk.BooleanVar()
        tk.Checkbutton(frame_lsb, text="Gunakan Bit 5-8 (Berisiko!)", variable=self.var_adv_lsb, command=self.toggle_advanced_lsb).grid(row=1, column=0, columnspan=6, pady=5, sticky="w")

        # Opsi enkripsi dan mode penyisipan
        frame_opsi = tk.LabelFrame(frame_embed, text="Enkripsi & Mode Penyisipan")
        frame_opsi.pack(pady=5, padx=10, fill="x")
        
        # Enkripsi A5/1
        validkl = (self.root.register(self.validate_key_length), "%P")
        self.var_enc = tk.BooleanVar()
        tk.Checkbutton(frame_opsi, text="Enkripsi A5/1", variable=self.var_enc, command=self.toggle_a51_key).pack(anchor="w")
        self.entry_a51 = tk.Entry(frame_opsi, state=tk.DISABLED, validate="key", validatecommand=validkl) 
        self.entry_a51.pack(anchor="w", padx=20, pady=(0, 5))
        self.var_show_a51 = tk.BooleanVar()

        # Mode penyisipan
        self.var_mode = tk.StringVar(value="S")
        tk.Radiobutton(frame_opsi, text="Sekuensial (Urut)", variable=self.var_mode, value="S", command=self.toggle_stego_key).pack(anchor="w")
        tk.Radiobutton(frame_opsi, text="Acak (PRNG)", variable=self.var_mode, value="R", command=self.toggle_stego_key).pack(anchor="w")
        self.lbl_stego_key = tk.Label(frame_opsi, text="Stego Key (Sebaran PRNG):", fg="gray")
        self.lbl_stego_key.pack(anchor="w", padx=20)
        self.entry_stego_key = tk.Entry(frame_opsi, state=tk.DISABLED)
        self.entry_stego_key.pack(anchor="w", padx=20, pady=(0, 5))

        # Penyisipan
        tk.Button(frame_embed, text="Sisipkan Pesan!", bg="lightblue", font=("Arial", 10, "bold"), command=self.do_embed).pack(pady=10)


        # Input video stego
        tk.Label(frame_extract, text="Pilih Video Stego untuk Ekstraksi:").pack(pady=(15, 5))
        tk.Button(frame_extract, text="Pilih Video Stego (AVI)", command=self.load_video_extract).pack(pady=5)
        self.lbl_vid_extract = tk.Label(frame_extract, text="-")
        self.lbl_vid_extract.pack(pady=5)

        # Dekripsi A5/1
        self.var_dec = tk.BooleanVar()
        tk.Checkbutton(frame_extract, text="Dekripsi A5/1", variable=self.var_dec, command=self.toggle_ext_a51_key).pack(anchor="w")
        self.entry_ext_a51 = tk.Entry(frame_extract, state=tk.DISABLED, validate="key", validatecommand=validkl)
        self.entry_ext_a51.pack(anchor="w", padx=20, pady=(0, 5))

        # Ekstraksi
        tk.Button(frame_extract, text="Ekstrak Pesan!", bg="lightgreen", font=("Arial", 10, "bold"), command=self.do_extract).pack(pady=15)

    # Toggle untuk mode lanjut LSB (penggunaan bit 5-8)
    def toggle_advanced_lsb(self):
        if self.var_adv_lsb.get():
            peringatan = ("PERINGATAN!\n\nMenggunakan lebih dari 4 bit pada satu channel warna "
                          "berpotensi merusak visual video cover secara drastis.\n\n"
                          "Apakah Anda tetap ingin melanjutkan?")
            lanjut = messagebox.askyesno("Peringatan", peringatan)
            if lanjut:
                self.spin_r.config(to=8); self.spin_g.config(to=8); self.spin_b.config(to=8)
            else:
                self.var_adv_lsb.set(False)
        else:
            self.spin_r.config(to=4); self.spin_g.config(to=4); self.spin_b.config(to=4)
            try:
                if int(self.spin_r.get()) > 4 or int(self.spin_g.get()) > 4 or int(self.spin_b.get()) > 4:
                    self.spin_r.delete(0, tk.END); self.spin_r.insert(0, 3)
                    self.spin_g.delete(0, tk.END); self.spin_g.insert(0, 3)
                    self.spin_b.delete(0, tk.END); self.spin_b.insert(0, 2)
            except ValueError:
                pass

    # Toggle tipe pesan
    def toggle_message_type(self):
        if self.message_type.get() == "T":
            self.txt_input.config(state=tk.NORMAL)
            self.btn_browse_file.config(state=tk.DISABLED)
            self.secret_filepath = ""
            self.lbl_file.config(text="-")
        else:
            self.btn_browse_file.config(state=tk.NORMAL)
            self.txt_input.config(state=tk.NORMAL)
            self.txt_input.delete("1.0", tk.END)
            self.txt_input.config(state=tk.DISABLED) 

    # Reset input setelah penyisipan berhasil
    def reset_embed_inputs(self):
        self.video_path = ""
        self.lbl_vid_embed.config(text="-", fg="black")
        self.txt_input.config(state=tk.NORMAL)
        self.txt_input.delete("1.0", tk.END)
        if self.message_type.get() == "F":
            self.txt_input.config(state=tk.DISABLED)
        if self.var_mode.get() == "R":
            self.entry_stego_key.delete(0, tk.END)
        if self.var_enc.get() == 1:
            self.entry_a51.delete(0, tk.END)
        self.secret_filepath = ""
        self.lbl_file.config(text="-")

    # Reset input setelah ekstraksi berhasil
    def reset_extract_inputs(self):
        self.extract_video_path = ""
        if hasattr(self, 'lbl_vid_extract'):
            self.lbl_vid_extract.config(text="-", fg="black")
        if self.var_dec.get() == 1:
            self.entry_ext_a51.delete(0, tk.END)

    # Membatasi input key maksimal 8 karakter
    def validate_key_length(self, key):
        if len(key) <= 8:
            return True
        return False
    
    # Toggle enkripsi A5/1
    def toggle_a51_key(self):
        if self.var_enc.get() == 1:
            self.entry_a51.config(state=tk.NORMAL)
        else:
            self.entry_a51.delete(0, tk.END); self.entry_a51.config(state=tk.DISABLED)

    # Toggle dekripsi A5/1
    def toggle_ext_a51_key(self):
        if self.var_dec.get() == 1:
            self.entry_ext_a51.config(state=tk.NORMAL)
        else:
            self.entry_ext_a51.delete(0, tk.END); self.entry_ext_a51.config(state=tk.DISABLED) 

    # Toggle stego key
    def toggle_stego_key(self):
        if self.var_mode.get() == "R":
            self.lbl_stego_key.config(fg="black")
            self.entry_stego_key.config(state=tk.NORMAL)
        else:
            self.lbl_stego_key.config(fg="gray")
            self.entry_stego_key.delete(0, tk.END); self.entry_stego_key.config(state=tk.DISABLED)

    # Membuka dan memasukkan video cover
    def load_video_embed(self):
        self.video_path = filedialog.askopenfilename(filetypes=[("AVI Video", "*.avi")])
        if self.video_path:
            self.max_capacity = self.engine.get_capacity(self.video_path)
            cap_mb = self.max_capacity / (1024 * 1024)
            self.lbl_vid_embed.config(text=f"{os.path.basename(self.video_path)} (Max: {cap_mb:.2f} MB)", fg="blue")
    
    # Membuka dan memasukkan file rahasia
    def load_file(self):
        self.secret_filepath = filedialog.askopenfilename()
        if self.secret_filepath:
            self.lbl_file.config(text=os.path.basename(self.secret_filepath))
            self.message_type.set("F")
            self.toggle_message_type() 

    # Membuka dan memasukkan video stego
    def load_video_extract(self):
        self.extract_video_path = filedialog.askopenfilename(filetypes=[("AVI Video", "*.avi")])
        if self.extract_video_path:
            self.lbl_vid_extract.config(text=os.path.basename(self.extract_video_path), fg="blue")
        else:
            self.lbl_vid_extract.config(text="-", fg="black")

    # Progress window
    def show_progress_window(self, title="Sedang Memproses", message="Menjalankan penyisipan/ekstraksi pesan..."):
        loading_win = tk.Toplevel(self.root)
        loading_win.title(title)
        loading_win.transient(self.root)
        loading_win.grab_set()
        window_width = 300
        window_height = 80
        screen_width = loading_win.winfo_screenwidth()
        screen_height = loading_win.winfo_screenheight()
        x = int((screen_width/2) - (window_width/2))
        y = int((screen_height/2) - (window_height/2))
        loading_win.geometry(f"{window_width}x{window_height}+{x}+{y}")
        lbl = tk.Label(loading_win, text=message)
        lbl.pack(pady=10)
        pb = ttk.Progressbar(loading_win, orient="horizontal", length=250, mode="indeterminate")
        pb.pack(pady=5)
        pb.start(15) 

        return loading_win

    # Menampilkan MSE, PSNR, dan visualisasi histogram warna
    def show_metrics_window(self, cover_video, stego_video):
        mse_val, psnr_val = self.engine.calculate_metrics(cover_video, stego_video)
        fig = self.engine.plot_histogram(cover_video, stego_video)
        met_win = tk.Toplevel(self.root)
        met_win.title("Metrik Kualitas Visual (MSE dan PSNR) dan Histogram Warna")
        met_win.geometry("800x600")
        metrics_frame = tk.Frame(met_win, pady=20)
        metrics_frame.pack()
        lbl_mse = tk.Label(metrics_frame, text=f"Rata-rata MSE: {mse_val:.4f}", font=("Arial", 14, "bold"))
        lbl_mse.pack()
        if psnr_val == float('inf'):
            psnr_text = "Video Identik"
        else:
            psnr_text = f"{psnr_val:.2f} dB"
        lbl_psnr = tk.Label(metrics_frame, text=f"Nilai PSNR: {psnr_text}", font=("Arial", 14, "bold"), fg="blue")
        lbl_psnr.pack()
        canvas = FigureCanvasTkAgg(fig, master=met_win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    # Menyisipkan pesan
    def do_embed(self):
        # Validasi masukkan video cover
        if not self.video_path: 
            return messagebox.showwarning("Error", "Mohon pilih video cover!")
        # Mengambil dan validasi konfigurasi LSB
        r_bit = int(self.spin_r.get())
        g_bit = int(self.spin_g.get())
        b_bit = int(self.spin_b.get())
        if r_bit + g_bit + b_bit != 8:
            return messagebox.showerror("Konfigurasi LSB Salah", f"Total bit harus = 8\n(Anda menggunakan: {r_bit} bit Red + {g_bit} bit Green + {b_bit} bit Blue = {r_bit+g_bit+b_bit} bit)")

        # Mengambil dan validasi konfigurasi lainnya
        p_type = self.message_type.get()
        is_enc = self.var_enc.get()
        mode = self.var_mode.get()
        a51_key = self.entry_a51.get()
        stego_key = self.entry_stego_key.get()
        if is_enc and not a51_key:
            return messagebox.showwarning("Peringatan", "Mohon masukkan kunci A5/1!")
        if mode == "R" and not stego_key:
            return messagebox.showwarning("Peringatan", "Mohon masukkan Stego Key!")
        ext, fname = "", ""
        if p_type == 'T':
            text_data = self.txt_input.get("1.0", tk.END).strip()
            if not text_data: 
                return messagebox.showwarning("Error", "Mohon masukkan teks yang akan disisipkan!")
            message_bytes = text_data.encode('utf-8')
        else:
            if not self.secret_filepath: 
                return messagebox.showwarning("Error", "Mohon pilih file yang akan disisipkan!")
            with open(self.secret_filepath, 'rb') as f: message_bytes = f.read()
            fname_full = os.path.basename(self.secret_filepath)
            fname, ext = os.path.splitext(fname_full)

        # Menangani penyisipan yang melebihi kapasitas video cover
        if len(message_bytes) > getattr(self, 'max_capacity', 0):
            messagebox.showerror("Kapasitas Tidak Cukup!", f"Ukuran pesan rahasia ({len(message_bytes)} Byte) melebihi kapasitas video cover ({self.max_capacity} Byte)!")
            return

        # Proses penyisipan  
        save_path = filedialog.asksaveasfilename(defaultextension=".avi", filetypes=[("AVI Video", "*.avi")])
        if save_path:
            loading_win = self.show_progress_window("Menyisipkan Pesan", "Menjalankan proses penyisipan...")
        # Membuat proses penyisipan sebagai background task untuk threading
            def background_task():
                try:
                    if mode == "S":
                        self.engine.embed_sequential(self.video_path, save_path, message_bytes, p_type, is_enc, mode, ext, fname, a51_key, r_bits=r_bit, g_bits=g_bit, b_bits=b_bit)
                    elif mode == "R":
                        self.engine.embed_random(self.video_path, save_path, message_bytes, p_type, is_enc, mode, ext, fname, a51_key, stego_key, r_bits=r_bit, g_bits=g_bit, b_bits=b_bit)                    
                    def on_success():
                        messagebox.showinfo("Berhasil", f"Pesan berhasil disisipkan dengan LSB {r_bit}-{g_bit}-{b_bit}.")
                        self.show_metrics_window(self.video_path, save_path)
                        self.reset_embed_inputs() 
                        loading_win.destroy() 
                    self.root.after(0, on_success)
                except Exception as e:
                    def on_error():
                        messagebox.showerror("Error saat Penyisipan", str(e))
                        loading_win.destroy() 
                    self.root.after(0, on_error)
            threading.Thread(target=background_task, daemon=True).start() # menjalankan threading

    # Mengekstrak pesan
    def do_extract(self):
        # Validasi masukkan video stego
        if not hasattr(self, 'extract_video_path') or not self.extract_video_path:
            return messagebox.showwarning("Error", "Mohon pilih video stego!")  
        vid_in = self.extract_video_path
        a51_key_input = self.entry_ext_a51.get()
        # Ekstrak header dengan parameter LSB
        info = self.engine.extract_header_info(vid_in, a51_key_input)
        if not info:
            return messagebox.showerror("Gagal", "Bukan video stego yang valid atau kunci A5/1 salah!")
            
        # Meminta stego key jika digunakan
        stego_key = ""    
        if info['mode'] == 'R':
            stego_key = simpledialog.askstring("Masukkan Kunci", "Masukkan Stego Key:")
            if stego_key is None: 
                return
            elif stego_key.strip() == "":
                messagebox.showwarning("Peringatan", "Mohon masukkan Stego Key!")
                return

        # Menanyakan nama dan lokasi penyimpanan file
        save_path = None
        if info['type'] == 'F':
            ext_clean = info['ext'].strip() 
            default_name = f"{info['fname']}{ext_clean}"
            save_path = filedialog.asksaveasfilename(
                initialfile=default_name,
                defaultextension=ext_clean,
                filetypes=[(f"{ext_clean.upper()} File", f"*{ext_clean}"), ("All Files", "*.*")]
            )
            if not save_path:
                return 

        loading_win = self.show_progress_window("Mengekstrak Pesan", "Menjalankan proses ekstraksi...")
        # Membuat proses ekstraksi sebagai background task untuk threading
        def background_task():
            try:
                message_bytes = self.engine.extract_message(vid_in, info, a51_key_input, stego_key)
                def on_success():
                    if info['type'] == 'T':
                        top = tk.Toplevel(self.root)
                        top.title("Pesan Rahasia")
                        txt = tk.Text(top)
                        txt.pack(expand=True, fill='both')
                        txt.insert(tk.END, message_bytes.decode('utf-8', errors='ignore'))
                        self.reset_extract_inputs()
                    elif info['type'] == 'F':
                        with open(save_path, 'wb') as f: f.write(message_bytes)
                        messagebox.showinfo("Berhasil", "File berhasil diekstrak!")
                        self.reset_extract_inputs()
                    loading_win.destroy() 
                self.root.after(0, on_success)
            except Exception as e:
                def on_error():
                    messagebox.showerror("Ekstraksi Error", str(e))
                    loading_win.destroy()
                self.root.after(0, on_error)
        threading.Thread(target=background_task, daemon=True).start() # menjalankan threading

if __name__ == "__main__":
    root = tk.Tk()
    app = StegoApp(root)
    root.mainloop()