Backend CLI:
1) Install deps: python3 -m pip install -r requirements.txt
2) Run: python3 cutout_lapse.py --input /path/to/images --output ../output --video lapse.mp4 --fps 30 --feather 1.0 --workers 4 --normalize [Do not use this one, you just want 1 worker]
Use this command instead: python3 cutout_lapse.py --input /replace with your path --output ./output --video lapse.mp4 --duration 10 --feather 1.0 --workers 1 --normalize