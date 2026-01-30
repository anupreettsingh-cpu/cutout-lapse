// Simple Cutout Lapse demo
(() => {
  const filesEl = document.getElementById('files');
  const durationEl = document.getElementById('duration');
  const prevBtn = document.getElementById('prev');
  const nextBtn = document.getElementById('next');
  const startBtn = document.getElementById('start');
  const clearBtn = document.getElementById('clear');

  const drawBtn = document.getElementById('draw');
  const finishBtn = document.getElementById('finish');
  const undoBtn = document.getElementById('undo');

  const thumbs = document.getElementById('thumbs');

  const canvasA = document.getElementById('canvasA');
  const canvasB = document.getElementById('canvasB');
  const blackScreen = document.getElementById('blackScreen');
  const ctxA = canvasA.getContext('2d');
  const ctxB = canvasB.getContext('2d');

  let images = [];
  let index = 0;
  let drawing = false;
  let currentPoints = [];
  let playing = false;

  function reset() {
    images = [];
    index = 0;
    thumbs.innerHTML = '';
    clearCanvas(ctxA);
    clearCanvas(ctxB);
    blackScreen.style.opacity = 0;
  }

  function clearCanvas(ctx) { ctx.clearRect(0,0,ctx.canvas.width,ctx.canvas.height); }

  function addThumb(img) {
    const t = document.createElement('img'); t.src = img.src; thumbs.appendChild(t);
  }

  filesEl.addEventListener('change', e => {
    const list = Array.from(e.target.files);
    if (!list.length) return;
    reset();
    let loaded = 0;
    list.forEach(file => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => { images.push({img, polygon: null}); addThumb(img); loaded++; if (loaded === list.length) drawImageAt(0); };
      img.src = url;
    });
  });

  function drawImageAt(i) {
    index = Math.max(0, Math.min(i, images.length-1));
    const item = images[index];
    if (!item) { clearCanvas(ctxA); clearCanvas(ctxB); return; }
    clearCanvas(ctxA);
    ctxA.drawImage(item.img, 0,0,ctxA.canvas.width,ctxA.canvas.height);
    if (item.polygon) {
      ctxA.save(); ctxA.strokeStyle = 'rgba(255,0,0,0.8)'; ctxA.lineWidth = 2;
      ctxA.beginPath(); item.polygon.forEach((p, idx) => idx===0?ctxA.moveTo(p.x,p.y):ctxA.lineTo(p.x,p.y));
      ctxA.closePath(); ctxA.stroke(); ctxA.restore();
    }
  }

  prevBtn.addEventListener('click', () => drawImageAt(index-1));
  nextBtn.addEventListener('click', () => drawImageAt(index+1));

  drawBtn.addEventListener('click', () => { if (!images.length) return alert('Load images first'); drawing = true; currentPoints = []; });
  undoBtn.addEventListener('click', () => { currentPoints.pop(); renderDrawing(); });
  finishBtn.addEventListener('click', () => { if (!drawing) return; drawing = false; if (currentPoints.length >= 3) images[index].polygon = currentPoints.slice(); currentPoints = []; drawImageAt(index); });

  canvasA.addEventListener('click', e => {
    if (!drawing) return;
    const r = canvasA.getBoundingClientRect();
    const x = (e.clientX - r.left) * (canvasA.width / r.width);
    const y = (e.clientY - r.top) * (canvasA.height / r.height);
    currentPoints.push({x,y}); renderDrawing();
  });

  function renderDrawing() {
    drawImageAt(index);
    if (!currentPoints.length) return;
    ctxA.save(); ctxA.strokeStyle = 'lime'; ctxA.fillStyle='rgba(0,255,0,0.15)'; ctxA.lineWidth=2;
    ctxA.beginPath(); currentPoints.forEach((p,i)=> i===0?ctxA.moveTo(p.x,p.y):ctxA.lineTo(p.x,p.y));
    ctxA.closePath(); ctxA.fill(); ctxA.stroke(); ctxA.restore();
  }

  function playSequence() {
    if (!images.length) return;
    playing = true; blackScreen.style.opacity = 0; let i = 0;
    const per = Math.max(0.05, parseFloat(durationEl.value) || 0.4) * 1000;
    const transition = Math.min(500, per/2);
    const showItem = (item, topCanvas, bottomCanvas) => {
      const tctx = topCanvas.getContext('2d'); const bctx = bottomCanvas.getContext('2d');
      tctx.clearRect(0,0,topCanvas.width,topCanvas.height); bctx.clearRect(0,0,bottomCanvas.width,bottomCanvas.height);
      if (item.polygon) { bctx.drawImage(item.img,0,0,bottomCanvas.width,bottomCanvas.height); tctx.save(); tctx.beginPath(); item.polygon.forEach((p,idx)=> idx===0?tctx.moveTo(p.x,p.y):tctx.lineTo(p.x,p.y)); tctx.closePath(); tctx.clip(); tctx.drawImage(item.img,0,0,topCanvas.width,topCanvas.height); tctx.restore(); } else { tctx.drawImage(item.img,0,0,topCanvas.width,topCanvas.height); }
      topCanvas.style.transition = `opacity ${transition}ms linear`; bottomCanvas.style.transition = `opacity ${transition}ms linear`; topCanvas.style.opacity = 1; bottomCanvas.style.opacity = 0;
    };
    const runNext = () => {
      if (!playing) return;
      if (i >= images.length) { canvasA.style.opacity = 0; canvasB.style.opacity = 0; blackScreen.style.opacity = 1; playing = false; return; }
      const item = images[i]; const top = (i%2===0)?canvasB:canvasA; const bottom = (i%2===0)?canvasA:canvasB;
      showItem(item, top, bottom); setTimeout(() => { i++; runNext(); }, per);
    };
    canvasA.style.opacity = 0; canvasB.style.opacity = 0; runNext();
  }

  startBtn.addEventListener('click', () => { if (playing) { playing=false; startBtn.textContent='Play'; } else { playSequence(); startBtn.textContent='Stop'; }});
  clearBtn.addEventListener('click', () => { reset(); });
  window.addEventListener('resize', () => {});
  clearCanvas(ctxA); clearCanvas(ctxB);
})();
