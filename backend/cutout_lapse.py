#!/usr/bin/env python3
"""
cutout_lapse.py
Minimal CLI pipeline (local) to:
- Load a folder of images (sorted)
- Run background removal using rembg
- Save transparent PNGs to output/cutouts/frame_0001.png
- Optionally apply simple feathering to alpha
- Assemble an MP4 via ffmpeg
"""
import argparse, sys, shutil
from pathlib import Path
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image, ImageFilter, ImageOps
from tqdm import tqdm

try:
    from rembg import remove
except Exception:
    remove = None

def list_images(input_dir):
    p = Path(input_dir)
    exts = ('.jpg', '.jpeg', '.png')
    return [x for x in sorted(p.iterdir()) if x.suffix.lower() in exts and x.is_file()]

def validate_images(files):
    valid = []
    for f in files:
        try:
            with Image.open(f) as im:
                im.verify()
            valid.append(f)
        except Exception as e:
            print(f"Warning: cannot read {f}: {e}")
    return valid

# ...existing code...
def process_one(path: Path, out_path: Path, normalize_size=None, feather=0, prev_image=None):
    """
    Remove background and return (cutout_rgba, original_full_rgba).
    The original full image (rotated/resized) is returned so it can be used
    as the background for the next image's cutout.
    """
    try:
        with Image.open(path) as im:
        # Apply EXIF orientation correctly (handles all tags including 5,7)
            try:
                im = ImageOps.exif_transpose(im)
            except Exception:
                pass
        
            # keep a resized/rotated copy as the "full" image
            orig = im.convert('RGBA')
            if normalize_size is not None:
                orig = orig.resize(normalize_size, Image.LANCZOS)

            # prepare bytes for rembg
            buf = BytesIO()
            orig.save(buf, format='PNG')
            input_bytes = buf.getvalue()

        if remove is None:
            raise RuntimeError('rembg not available; install requirements')

        out_bytes = remove(input_bytes)
        cutout = Image.open(BytesIO(out_bytes)).convert('RGBA')
        cutout.load()

        if feather and feather > 0:
            r, g, b, a = cutout.split()
            a = a.filter(ImageFilter.GaussianBlur(radius=feather))
            cutout = Image.merge('RGBA', (r, g, b, a))

        return cutout, orig  # cutout (RGBA), original full image (RGBA)
    except Exception as e:
        print(f"Error processing {path.name}: {type(e).__name__}: {str(e)}")
        raise

def assemble_video(cutouts_dir: Path, output_video: Path, fps: int = 30, resolution=None):
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('ffmpeg not found in PATH; please install ffmpeg')
    input_pattern = str(cutouts_dir / 'frame_%04d.png')
    cmd = [ffmpeg, '-y', '-framerate', str(fps), '-i', input_pattern, '-c:v', 'libx264', '-pix_fmt', 'yuv420p']
    if resolution:
        w,h = resolution; cmd += ['-vf', f'scale={w}:{h}']
    else:
        # Ensure dimensions are even for h.264 codec
        cmd += ['-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2']
    cmd += [str(output_video)]
    import subprocess
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise RuntimeError(f'ffmpeg failed: {r.stderr.decode()[:200]}')

def parse_resolution(res_str):
    if not res_str or res_str.lower() in ('same','orig','original'): return None
    if 'x' in res_str: p=res_str.lower().split('x'); return (int(p[0]), int(p[1]))
    return None

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--input','-i', required=True)
    p.add_argument('--output','-o', default='../output')
    p.add_argument('--fps', type=int, default=2, help='frames per second (duration = num_frames / fps)')
    p.add_argument('--resolution', type=str, default='same')
    p.add_argument('--video', default='video.mp4')
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--feather', type=float, default=0.0)
    p.add_argument('--normalize', action='store_true')
    p.add_argument('--duration', type=float, help='override video duration in seconds (sets fps automatically)')
    args = p.parse_args(argv)
    
    input_dir = Path(args.input); out_base = Path(args.output); cutouts_dir = out_base / 'cutouts'; cutouts_dir.mkdir(parents=True, exist_ok=True)
    files = list_images(input_dir)
    if not files: print('No images found'); sys.exit(1)
    files = validate_images(files)
    if not files: print('No valid images after validation'); sys.exit(1)
    
    normalize_size = None
    if args.normalize:
        # Get the size from the FIRST image AFTER rotation is applied
        with Image.open(files[0]) as im0:
            try:
                from PIL import ExifTags
                orientation_key = None
                for key, val in ExifTags.TAGS.items():
                    if val == 'Orientation':
                        orientation_key = key
                        break
                if orientation_key:
                    exif = im0.getexif()
                    orientation = exif.get(orientation_key, 1)
                    if orientation == 3: 
                        im0 = im0.rotate(180, expand=True)
                    elif orientation == 6: 
                        im0 = im0.rotate(270, expand=True)
                    elif orientation == 8: 
                        im0 = im0.rotate(90, expand=True)
            except:
                pass
            normalize_size = im0.convert('RGBA').size
    
    # Auto-calculate fps from duration if provided
    fps = args.fps
    if args.duration:
        fps = max(1, len(files) / args.duration)
        print(f'Duration {args.duration}s with {len(files)} frames => fps={fps:.1f}')
    
    video_res = parse_resolution(args.resolution)
    total = len(files)
    print(f'Processing {total} images with {args.workers} workers...')
    
    errors = []
    prev_full = None                  # previous full original image (RGBA)
    frame_num = 1
    with tqdm(total=total) as pbar:
        for i, f in enumerate(files):
            try:
                cutout, orig_full = process_one(f, None, normalize_size, args.feather, None)

                # 1) CUTOUT frame: composite cutout over previous full original (or white) and save
                if prev_full is not None:
                    display_cut = prev_full.copy()
                else:
                    display_cut = Image.new('RGBA', orig_full.size, (255, 255, 255, 255))
                display_cut.paste(cutout, (0, 0), mask=cutout.split()[3])
                out_path = cutouts_dir / f'frame_{frame_num:04d}.png'
                display_cut.convert('RGB').save(out_path, format='PNG')
                frame_num += 1

                # 2) FULL ORIGINAL frame: save the original full image (not a composite)
                out_path = cutouts_dir / f'frame_{frame_num:04d}.png'
                orig_full.convert('RGB').save(out_path, format='PNG')
                frame_num += 1

                # For next iteration, the previous full background is the ORIGINAL full image
                prev_full = orig_full
                pbar.update(1)
            except Exception as e:
                errors.append(str(e))
                pbar.update(1)
    
    if errors: print('Completed with errors:'); [print('-', e) for e in errors[:10]]
    else: print('Cutouts created in', cutouts_dir)
    
    output_video = out_base / args.video
    try: assemble_video(cutouts_dir, output_video, fps=int(fps), resolution=video_res); print(f'Video written to {output_video} (duration: {total*2/fps:.1f}s)')
    except Exception as e: print('Video assembly failed:', e)

if __name__ == '__main__': main()