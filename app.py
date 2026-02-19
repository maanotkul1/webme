import os
import re

# Fix WinError 1314 di Windows: cache default ~/.cache/huggingface memakai symlink
# yang butuh privilege khusus. Gunakan cache lokal di folder project.
_cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hf_cache")
os.makedirs(_cache_dir, exist_ok=True)
os.environ["HF_HOME"] = _cache_dir
os.environ["HUGGINGFACE_HUB_CACHE"] = _cache_dir
# Nonaktifkan symlink (copy file instead) untuk menghindari WinError 1314
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
from faster_whisper import WhisperModel

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'mp3', 'wav', 'm4a', 'ogg', 'flac'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Buat folder uploads jika belum ada
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def normalize_text(text):
    """Normalize text untuk matching: lowercase, hapus punctuation ekstra"""
    text = text.lower().strip()
    text = re.sub(r'[^\w\s]', '', text)
    return ' '.join(text.split())


def get_word_timestamps(audio_path):
    """
    Transcribe audio dan return list of (word, start_time, end_time)
    """
    model = WhisperModel(
        "base",
        device="cpu",
        compute_type="int8",
        download_root=_cache_dir,
    )
    segments, info = model.transcribe(audio_path, word_timestamps=True)
    
    words = []
    for segment in segments:
        if segment.words:
            for word in segment.words:
                if word.word:
                    words.append({
                        'word': word.word.strip(),
                        'start': word.start,
                        'end': word.end
                    })
    
    return words


def match_lyrics_to_timestamps(lyrics_lines, words):
    """
    Map setiap baris lirik ke timestamp kata pertama.
    Return: list of (lyric_line, timestamp) atau None jika gagal
    """
    if not words:
        return None
    
    # Normalize words untuk matching
    norm_words = [normalize_text(w['word']) for w in words]
    timestamps = [w['start'] for w in words]
    
    result = []
    word_idx = 0
    
    for line in lyrics_lines:
        line = line.strip()
        if not line:
            continue
            
        line_words = normalize_text(line).split()
        if not line_words:
            result.append((line, 0.0))
            continue
        
        # Cari sequence kata yang match
        found = False
        for start_idx in range(word_idx, len(norm_words) - len(line_words) + 1):
            match = True
            for i, lw in enumerate(line_words):
                if start_idx + i >= len(norm_words):
                    match = False
                    break
                # Partial match - kata lirik bisa substring dari kata transkripsi atau sebaliknya
                tw = norm_words[start_idx + i]
                if lw not in tw and tw not in lw and lw != tw:
                    match = False
                    break
            
            if match:
                result.append((line, timestamps[start_idx]))
                word_idx = start_idx + len(line_words)
                found = True
                break
        
        if not found:
            # Fallback: gunakan timestamp kata terakhir yang dipakai atau estimasi
            if result:
                last_ts = result[-1][1]
                result.append((line, last_ts + 2.0))  # estimasi 2 detik
            else:
                result.append((line, 0.0))
    
    return result


def generate_python_code(lyrics_with_timestamps):
    """
    Generate kode Python animasi dari lyrics dan timestamps.
    """
    if not lyrics_with_timestamps:
        return ""
    
    # Hitung delays (cumulative untuk threading - kapan setiap baris mulai)
    timestamps = [item[1] for item in lyrics_with_timestamps]
    lyrics_text = [item[0] for item in lyrics_with_timestamps]
    
    # delay[i] = timestamp[i] - timestamp[i-1] untuk incremental
    # Tapi untuk threading concurrent, kita butuh cumulative: kapan mulai dari t=0
    base_time = timestamps[0]
    delays = [t - base_time for t in timestamps]
    
    # Hitung speed = durasi_baris / jumlah_karakter
    speeds = []
    for i in range(len(lyrics_text)):
        if i < len(timestamps) - 1:
            line_duration = timestamps[i + 1] - timestamps[i]
        else:
            # Baris terakhir: estimasi 3 detik
            line_duration = 3.0
        char_count = max(len(lyrics_text[i]), 1)
        speed = line_duration / char_count
        speeds.append(round(speed, 4))
    
    # Format lyrics untuk output
    lyrics_str = ",\n    ".join(
        f'("{line.replace(chr(34), chr(92)+chr(34))}", {speed})'
        for line, speed in zip(lyrics_text, speeds)
    )
    
    delays_str = ", ".join(str(round(d, 4)) for d in delays)
    
    code = f'''import time
from threading import Thread, Lock
import sys

lock = Lock()

def animate_text(text, speed):
    """Animate text character by character dengan kecepatan sesuai speed."""
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(speed)
    print()

def sing_lyric(lyric, delay, speed):
    """Tunggu delay lalu animate lyric dengan speed tertentu."""
    time.sleep(delay)
    with lock:
        animate_text(lyric, speed)

def sing_song():
    lyrics = [
    {lyrics_str}
    ]
    delays = [{delays_str}]

    threads = []
    for i in range(len(lyrics)):
        lyric, speed = lyrics[i]
        t = Thread(target=sing_lyric, args=(lyric, delays[i], speed))
        threads.append(t)
        t.start()

    for thread in threads:
        thread.join()


if __name__ == "__main__":
    sing_song()
'''
    return code


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/generate', methods=['POST'])
def generate():
    # Validasi: file tidak diupload
    if 'audio' not in request.files:
        return jsonify({'success': False, 'error': 'File audio tidak diupload'}), 400
    
    file = request.files['audio']
    lyrics_text = request.form.get('lyrics', '').strip()
    
    # Validasi: lirik kosong
    if not lyrics_text:
        return jsonify({'success': False, 'error': 'Lirik tidak boleh kosong'}), 400
    
    # Validasi: file kosong
    if file.filename == '':
        return jsonify({'success': False, 'error': 'File audio tidak dipilih'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Format file tidak didukung. Gunakan: mp3, wav, m4a, ogg, flac'}), 400
    
    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Transcribe audio
        words = get_word_timestamps(filepath)
        
        # Hapus file setelah selesai
        try:
            os.remove(filepath)
        except OSError:
            pass
        
        # Validasi: transkripsi gagal
        if not words:
            return jsonify({'success': False, 'error': 'Transkripsi gagal. Audio mungkin terlalu pendek atau tidak terbaca.'}), 400
        
        # Parse lirik per baris
        lyrics_lines = [line.strip() for line in lyrics_text.split('\n') if line.strip()]
        
        # Map lirik ke timestamps
        lyrics_with_ts = match_lyrics_to_timestamps(lyrics_lines, words)
        
        if not lyrics_with_ts:
            return jsonify({'success': False, 'error': 'Gagal memetakan lirik ke timestamps audio'}), 400
        
        # Generate kode Python
        python_code = generate_python_code(lyrics_with_ts)
        
        return jsonify({
            'success': True,
            'code': python_code
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Terjadi kesalahan: {str(e)}'
        }), 500


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
